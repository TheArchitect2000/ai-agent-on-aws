# main_AgentCore.py: the same time agent, on AgentCore. Zip it as main.py (the runtime entry point).
# Bedrock = the model, AgentCore Memory = the memory, AgentCore Gateway -> Lambda = the tool,
# AgentCore Runtime runs this file.
import asyncio
import os
import re
from datetime import datetime, timezone

import boto3
import httpx
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.session import Session
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from bedrock_agentcore.runtime import BedrockAgentCoreApp

# ---- 1. setup
REGION = "us-east-1"
MODEL = "amazon.nova-lite-v1:0"
MEMORY_ID = os.environ["MEMORY_ID"]          # set in the runtime's environment variables
GATEWAY_URL = os.environ["GATEWAY_URL"]
bedrock = boto3.client("bedrock-runtime", region_name=REGION)
memory = boto3.client("bedrock-agentcore", region_name=REGION)
app = BedrockAgentCoreApp()


# ---- 2. memory: AgentCore Memory instead of DynamoDB
def load(user, session):                     # last turns, oldest first
    events = memory.list_events(memoryId=MEMORY_ID, actorId=user,
                                sessionId=session, maxResults=10)["events"]
    messages = []
    for event in sorted(events, key=lambda e: e["eventTimestamp"]):
        for part in event["payload"]:
            turn = part["conversational"]
            messages.append({"role": turn["role"].lower(),
                             "content": [{"text": turn["content"]["text"]}]})
    return messages


def save(user, session, question, answer):   # one event = one question and its answer
    memory.create_event(memoryId=MEMORY_ID, actorId=user, sessionId=session,
                        eventTimestamp=datetime.now(timezone.utc),
                        payload=[{"conversational": {"role": "USER", "content": {"text": question}}},
                                 {"conversational": {"role": "ASSISTANT", "content": {"text": answer}}}])


# ---- 3. the tool: AgentCore Gateway (MCP), which calls our Lambda
class GatewayAuth(httpx.Auth):                # signs each request with the runtime's IAM role
    requires_request_body = True

    def auth_flow(self, request):
        signed = AWSRequest(method=request.method, url=str(request.url), data=request.content,
                            headers={"host": request.url.host,
                                     "content-type": request.headers.get("content-type", "")})
        SigV4Auth(Session().get_credentials().get_frozen_credentials(),
                  "bedrock-agentcore", REGION).add_auth(signed)
        request.headers.update(dict(signed.headers))
        yield request


def clean(text):                              # Nova may add <thinking> or <response> tags
    answer = re.sub(r"<thinking>.*?</thinking>", "", text, flags=re.S)
    answer = re.sub(r"</?response>", "", answer).strip()
    # if everything was inside <thinking>, keep that text instead of an empty answer
    return answer or re.sub(r"</?\w+>", "", text).strip() or "Sorry, I have no answer."


# ---- 4. the loop
async def agent(user, session, question, max_steps=5):
    messages = load(user, session) + [{"role": "user", "content": [{"text": question}]}]
    async with streamablehttp_client(GATEWAY_URL, auth=GatewayAuth()) as (read, write, _):
        async with ClientSession(read, write) as gateway:
            await gateway.initialize()
            tools = (await gateway.list_tools()).tools        # tools come from the Gateway
            # Gateway names are "<target>___<tool>", e.g. time-tool___get_time; the model sees get_time
            names = {t.name.split("___")[-1]: t.name for t in tools}
            config = {"tools": [{"toolSpec": {"name": t.name.split("___")[-1],
                                              "description": t.description or t.name,
                                              "inputSchema": {"json": t.inputSchema}}} for t in tools]}
            for step in range(1, max_steps + 1):
                reply = bedrock.converse(modelId=MODEL, messages=messages, toolConfig=config)
                message = reply["output"]["message"]
                messages.append(message)
                if reply["stopReason"] != "tool_use":            # no tool needed: done
                    answer = clean("".join(b.get("text", "") for b in message["content"]))
                    save(user, session, question, answer)
                    return answer
                results = []
                for block in message["content"]:
                    if "toolUse" in block:
                        use = block["toolUse"]
                        if use["name"] not in names:             # allowlist: only Gateway tools
                            text = '{"error": "there is no tool called %s"}' % use["name"]
                        else:
                            out = await gateway.call_tool(names[use["name"]], use["input"])
                            text = out.content[0].text if out.content else "{}"
                        print(f"  step {step}: {use['name']}({use['input']}) -> {text}")
                        results.append({"toolResult": {"toolUseId": use["toolUseId"],
                                                       "content": [{"text": text}]}})
                messages.append({"role": "user", "content": results})
    return f"I stopped after {max_steps} steps."


# ---- 5. the entrypoint: AgentCore Runtime calls this for each request
@app.entrypoint
async def invoke(payload, context):
    user = payload.get("user", "student")
    session = getattr(context, "session_id", None) or payload.get("session", "class-demo")
    return {"answer": await agent(user, session, payload.get("prompt", ""))}


if __name__ == "__main__":
    app.run()                                 # serves POST /invocations on port 8080
