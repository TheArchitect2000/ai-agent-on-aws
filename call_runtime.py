# call_runtime.py: call the time_agent on AgentCore Runtime from an app.
# This is what a backend does in production instead of the console's Test button.
# Run: python3 call_runtime.py
import json
import uuid
import boto3

REGION = "us-east-1"

# find the runtime ARN by its name (it is also shown on the runtime page)
control = boto3.client("bedrock-agentcore-control", region_name=REGION)
runtimes = control.list_agent_runtimes()["agentRuntimes"]
RUNTIME_ARN = next(r["agentRuntimeArn"] for r in runtimes if r["agentRuntimeName"] == "time_agent")

client = boto3.client("bedrock-agentcore", region_name=REGION)
session = "user-42-" + uuid.uuid4().hex                # one id per conversation


def ask(question):
    resp = client.invoke_agent_runtime(
        agentRuntimeArn=RUNTIME_ARN,
        runtimeSessionId=session,
        payload=json.dumps({"prompt": question}).encode(),
    )
    return json.loads(resp["response"].read())


print(ask("What time is it in Tokyo?"))
print(ask("Which city did I just ask about?"))         # same session: memory works
