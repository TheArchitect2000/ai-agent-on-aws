# call_bedrock.py: call an LLM on Amazon Bedrock with the Converse API.
# No API key: IAM signs the request.
# Run: python3 call_bedrock.py
import boto3
bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")

reply = bedrock.converse(
    modelId="amazon.nova-micro-v1:0",
    messages=[{"role": "user", "content": [{"text": "Hi, I am John."}]}],
    inferenceConfig={"maxTokens": 500},
)
print(reply["output"]["message"]["content"][0]["text"])
print(reply["usage"]["totalTokens"])     # what you pay for
