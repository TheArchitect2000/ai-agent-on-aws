# dynamo_chat.py: a chat with memory. Bedrock = the model, DynamoDB = the memory.
# Needs the DynamoDB table agent-memory (partition key: session, String).
# Run: python3 dynamo_chat.py
import json, boto3
bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")
table = boto3.resource("dynamodb", region_name="us-east-1").Table("agent-memory")

def dynamo_chat(session, text):
    item = table.get_item(Key={"session": session}).get("Item")     # 1. load
    memory = json.loads(item["messages"]) if item else []
    memory.append({"role": "user", "content": [{"text": text}]})
    reply = bedrock.converse(modelId="amazon.nova-lite-v1:0",         # 2. ask
                             messages=memory)
    memory.append(reply["output"]["message"])
    table.put_item(Item={"session": session,                         # 3. save
                         "messages": json.dumps(memory)})
    return reply["output"]["message"]["content"][0]["text"]

print(dynamo_chat("john", "Hi, I am John."))
print(dynamo_chat("john", "What is my name?"))
