# How to build an AI Agent on Amazon AWS

Code and slides for CS446 Cloud Computing (CSU San Marcos), December 2, 2026.

One small agent answers "What time is it in Tokyo and Paris?", built two ways:

| Part | 1. Self-built | 2. AgentCore |
|---|---|---|
| LLM Model | Amazon Bedrock | Amazon Bedrock |
| Memory | DynamoDB table | AgentCore Memory |
| Tool | Lambda, called by our code | Lambda, behind AgentCore Gateway |
| Loop | `time_agent.py` on a laptop | `main_AgentCore.py` on AgentCore Runtime |

## Files

| File | What it is |
|---|---|
| `CS446_AI_Agent_On_AWS.pdf` | The slides |
| `call_bedrock.py` | Part 1: one call to an LLM on Bedrock (Converse API) |
| `dynamo_chat.py` | Part 2: a chat with memory in DynamoDB |
| `time_lambda_tool.py` | The tool: a Lambda function that returns the time in a time zone |
| `time_agent.py` | Method 1: the whole self-built agent (Bedrock + DynamoDB + Lambda) |
| `time_tool_schema.json` | The tool schema for the AgentCore Gateway target |
| `main_AgentCore.py` | Method 2: the same agent on AgentCore (Memory + Gateway + Runtime) |
| `requirements_AgentCore.txt` | Packages for the AgentCore zip |
| `call_runtime.py` | Calls the deployed runtime from an app with the InvokeAgentRuntime API |
| `runtime_policy.json` | Inline IAM policy for the runtime role (put in your own IDs) |

## Set up your laptop

The scripts need `boto3` and AWS credentials (`aws configure`). Use a virtual environment:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install boto3
python3 call_bedrock.py
```

## Build the Lambda zip

```bash
python3 -m pip install tzdata -t .
zip -r lambda_tool.zip time_lambda_tool.py tzdata tzdata-*.dist-info
```

Handler: `time_lambda_tool.lambda_handler`, runtime Python 3.12.

## Run method 1

Needs AWS credentials (CloudShell has them), the DynamoDB table `agent-memory` (partition key `session`, String) and the Lambda function `agent-get-time`.

```bash
python3 time_agent.py
```

## Build the AgentCore zip

AgentCore Runtime runs Python 3.13 on ARM64.

```bash
python3 -m pip install --target agent_pkg --no-compile \
    --platform manylinux2014_aarch64 --python-version 3.13 --only-binary=:all: \
    bedrock-agentcore "mcp<2" httpx boto3
cp main_AgentCore.py agent_pkg/main.py
cd agent_pkg && zip -qr ../agent.zip . && cd ..
rm -rf agent_pkg
```

Upload `agent.zip` in the console (Agents → Deploy your code), entry point `main.py`, and set the environment variables `MEMORY_ID` and `GATEWAY_URL`.

Then call it from code, as an app would:

```bash
python3 call_runtime.py
```

## Clean up

AgentCore Runtime, Memory and Gateway are billed by use. Delete them, the Lambda function and the DynamoDB table when you are done.
