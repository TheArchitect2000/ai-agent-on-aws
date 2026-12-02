# time_agent.py: an AI agent on AWS.
# Bedrock = the model, DynamoDB = the memory, Lambda = the tool, this file = the loop.
# Run: python3 time_agent.py
import json
import re
import boto3

# ---- 1. setup
REGION = "us-east-1"
MODEL = "amazon.nova-lite-v1:0"
bedrock = boto3.client("bedrock-runtime", region_name=REGION)
lam = boto3.client("lambda", region_name=REGION)
table = boto3.resource("dynamodb", region_name=REGION).Table("agent-memory")


def load(session):                                  # memory: read from DynamoDB
    item = table.get_item(Key={"session": session}).get("Item")
    return json.loads(item["messages"]) if item else []


def save(session, memory):                          # memory: write to DynamoDB
    table.put_item(Item={"session": session, "messages": json.dumps(memory)})


def clean(text):                                    # Nova may add <thinking> or <response> tags
    text = re.sub(r"<thinking>.*?</thinking>", "", text, flags=re.S)
    return re.sub(r"</?response>", "", text).strip()


# ---- 2. the tool
TIME_SPEC = {"name": "get_time",
             "description": "Get the current time in a time zone, e.g. Asia/Tokyo.",
             "inputSchema": {"json": {
                 "type": "object",
                 "properties": {"timezone": {"type": "string"}},
                 "required": ["timezone"]}}}
TOOL_CONFIG = {"tools": [{"toolSpec": TIME_SPEC}]}


def run_tool(name, args):                           # call the Lambda function
    if name != "get_time":                          # allowlist
        return {"error": f"there is no tool called {name}"}
    out = lam.invoke(FunctionName="agent-get-time", Payload=json.dumps(args))
    payload = json.loads(out["Payload"].read())
    if out.get("FunctionError"):                    # the function crashed
        return {"error": f"the tool failed: {payload}"}
    return payload


# ---- 3. the loop
def agent(session, question, max_steps=5):
    memory = load(session)
    memory.append({"role": "user", "content": [{"text": question}]})
    for step in range(1, max_steps + 1):
        reply = bedrock.converse(modelId=MODEL, messages=memory,
                                 toolConfig=TOOL_CONFIG)
        message = reply["output"]["message"]
        memory.append(message)
        if reply["stopReason"] != "tool_use":       # no tool needed: done
            save(session, memory)
            return clean("".join(b.get("text", "") for b in message["content"]))
        results = []
        for block in message["content"]:            # the model asked for a tool
            if "toolUse" in block:
                use = block["toolUse"]
                output = run_tool(use["name"], use["input"])
                print(f"  step {step}: {use['name']}({use['input']}) -> {output}")
                results.append({"toolResult": {"toolUseId": use["toolUseId"],
                                               "content": [{"json": output}]}})
        memory.append({"role": "user", "content": results})
    return f"I stopped after {max_steps} steps."


# ---- 4. run it
if __name__ == "__main__":
    print(agent("class-demo", "What time is it in Tokyo and Paris?"))
