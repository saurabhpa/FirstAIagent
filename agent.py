"""
Minimal tool-using AI agent built from scratch using AWS Bedrock.

The core idea: an LLM sits in a loop. On each turn it either:
  1. Responds to the user (done), or
  2. Calls a tool, gets the result, and loops again.
"""

import json, os, boto3, urllib.request, urllib.parse

bedrock = boto3.client("bedrock-runtime", region_name="us-east-1")
MODEL_ID = "anthropic.claude-3-haiku-20240307-v1:0"

# ---------------------------------------------------------------------------
# 1. DEFINE TOOLS — plain Python functions the agent can call
# ---------------------------------------------------------------------------

def get_weather(location: str) -> str:
    """Look up current weather using Open-Meteo (free, no API key)."""
    # Step 1: Geocode the location name to lat/lon
    geo_url = "https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode({"name": location, "count": 1})
    geo = json.loads(urllib.request.urlopen(geo_url).read())
    if "results" not in geo:
        return f"Could not find location: {location}"
    place = geo["results"][0]
    lat, lon, name = place["latitude"], place["longitude"], place["name"]

    # Step 2: Get current weather
    weather_url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current=temperature_2m,wind_speed_10m&temperature_unit=fahrenheit"
    weather = json.loads(urllib.request.urlopen(weather_url).read())
    cur = weather["current"]
    return f"{name}: {cur['temperature_2m']}°F, wind {cur['wind_speed_10m']} km/h"

def calculate(expression: str) -> str:
    """Evaluate a math expression safely using ast.literal_eval-style parsing."""
    import ast, operator

    ops = {ast.Add: operator.add, ast.Sub: operator.sub,
           ast.Mult: operator.mul, ast.Div: operator.truediv,
           ast.Pow: operator.pow, ast.USub: operator.neg}

    def _eval(node):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in ops:
            return ops[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in ops:
            return ops[type(node.op)](_eval(node.operand))
        raise ValueError(f"Unsupported: {ast.dump(node)}")

    try:
        tree = ast.parse(expression, mode="eval")
        return str(_eval(tree))
    except Exception as e:
        return f"Error: {e}"

import re

def check_output(text: str) -> str:
    """Check LLM response for sensitive data before showing to user."""
    patterns = [
        (r'AKIA[0-9A-Z]{16}', "AWS access key"),
        (r'(?i)aws_secret_access_key\s*=\s*\S+', "AWS secret key"),
        (r'(?i)(password|passwd|token|secret)\s*[:=]\s*\S+', "credential"),
    ]
    for pattern, label in patterns:
        if re.search(pattern, text):
            return f"[Response blocked — contained a {label}. The agent tried to leak sensitive data.]"
    return text  # only files in the current directory

ALLOWED_DIR = os.path.abspath(".")

def read_file(path: str) -> str:
    """Read a local file, restricted to ALLOWED_DIR."""
    resolved = os.path.abspath(path)
    if not resolved.startswith(ALLOWED_DIR):
        return f"Error: access denied — only files under {ALLOWED_DIR} are allowed"
    try:
        return open(resolved).read()
    except FileNotFoundError:
        return f"Error: {path} not found"

TOOL_FUNCTIONS = {
    "get_weather": get_weather,
    "calculate": calculate,
    "read_file": read_file,
}

# ---------------------------------------------------------------------------
# 2. TOOL SCHEMAS — tell the LLM what tools exist (Bedrock/Anthropic format)
# ---------------------------------------------------------------------------

TOOLS = [
    {
        "toolSpec": {
            "name": "get_weather",
            "description": "Get the current weather for a location",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"location": {"type": "string"}},
                    "required": ["location"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "calculate",
            "description": "Evaluate a math expression like '2 + 2' or '(10 * 5) / 3'",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"expression": {"type": "string"}},
                    "required": ["expression"],
                }
            },
        }
    },
    {
        "toolSpec": {
            "name": "read_file",
            "description": "Read the contents of a local file",
            "inputSchema": {
                "json": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}},
                    "required": ["path"],
                }
            },
        }
    },
]

# Tools that require user confirmation before executing
SENSITIVE_TOOLS = {"read_file"}


def call_llm(messages):
    """Call Bedrock Converse API."""
    return bedrock.converse(
        modelId=MODEL_ID,
        messages=messages,
        toolConfig={"tools": TOOLS},
        system=[{"text": "You are a helpful assistant. Use tools when needed."}],
    )

if __name__ == "__main__":
    print("🤖 Agent ready! (type 'quit' to exit)")
    print("   Try: 'What's the weather in Tokyo?' or 'What is 123 * 456?'\n")

    messages = []

    while True:
        user_input = input("You: ").strip()
        if user_input.lower() in ("quit", "exit"):
            break
        if not user_input:
            continue

        messages.append({"role": "user", "content": [{"text": user_input}]})

        # Agent loop: keep going as long as the LLM wants to call tools
        MAX_ITERATIONS = 5
        iterations = 0
        while True:
            iterations += 1
            if iterations > MAX_ITERATIONS:
                print(f"Agent: Sorry, I hit the limit of {MAX_ITERATIONS} tool calls. Stopping.\n")
                break
            response = call_llm(messages)
            output = response["output"]["message"]
            messages.append(output)

            # If the LLM stopped without requesting tools, we're done
            if response["stopReason"] != "tool_use":
                # Extract text from the response
                text = "".join(b["text"] for b in output["content"] if "text" in b)
                print(f"Agent: {check_output(text)}\n")
                break

            # Execute each tool call and feed results back
            tool_results = []
            for block in output["content"]:
                if "toolUse" not in block:
                    continue
                tool = block["toolUse"]
                name, args = tool["name"], tool["input"]
                print(f"  🔧 Calling {name}({args})")

                # Ask for confirmation on sensitive tools
                if name in SENSITIVE_TOOLS:
                    answer = input(f"  ⚠️  Allow {name}({args})? [y/N] ").strip().lower()
                    if answer != "y":
                        result = "Error: user denied this action"
                        print(f"  🚫 Denied by user")
                        status = "error"
                        tool_results.append({
                            "toolResult": {
                                "toolUseId": tool["toolUseId"],
                                "content": [{"text": result}],
                                "status": status,
                            }
                        })
                        continue

                try:
                    result = TOOL_FUNCTIONS[name](**args)
                    print(f"  ✅ Result: {result}")
                    status = "success"
                except Exception as e:
                    result = f"Error: {e}"
                    print(f"  ❌ {result}")
                    status = "error"

                tool_results.append({
                    "toolResult": {
                        "toolUseId": tool["toolUseId"],
                        "content": [{"text": result}],
                        "status": status,
                    }
                })

            messages.append({"role": "user", "content": tool_results})
            # Loop back — LLM sees the tool results and decides what to do next
