# Tool-Using AI Agent from Scratch

A minimal (~100 lines) agent that demonstrates the core pattern behind every AI agent: **an LLM in a loop that can call tools**.

## The Core Concept

```
User message
     ↓
┌─→ LLM decides ──→ Text response? → Done, return to user
│    ↓
│   Tool call(s)
│    ↓
│   Execute tool(s), get results
│    ↓
└── Feed results back to LLM
```

The LLM keeps looping as long as it wants to call tools. Once it responds with plain text, the loop ends.

## Key Pieces

| Piece | What it does |
|-------|-------------|
| **Tool functions** | Plain Python functions (`get_weather`, `calculate`, `read_file`) |
| **Tool schemas** | JSON descriptions so the LLM knows what tools exist and their parameters |
| **Agent loop** | Sends messages to the LLM, checks if it wants to call tools, executes them, feeds results back |
| **Message history** | The full conversation (user, assistant, tool results) passed to the LLM each turn |

## Setup

```bash
pip install boto3
```

Make sure you have AWS credentials configured (e.g. via `ada credentials update` or `~/.aws/credentials`).

## Run

```bash
python agent/agent.py
```

Then try:
- `What's the weather in Tokyo?` — triggers `get_weather`
- `What is 123 * 456?` — triggers `calculate`
- `Read the file agent/agent.py` — triggers `read_file`
- `What's the weather in NYC and calculate 2^10` — triggers **multiple tools** in one turn

## How to Extend

1. **Add a new tool**: write a Python function, add it to `TOOL_FUNCTIONS`, and add a schema to `TOOLS`
2. **Use real APIs**: replace `get_weather` with a real weather API call
3. **Add memory**: the `messages` list already persists across turns — that's your conversation memory
4. **Add guardrails**: validate tool arguments before executing, add error handling
5. **Swap models**: change `gpt-4o-mini` to any OpenAI model, or adapt for Anthropic/Bedrock
