# Agent Project — Progress & Context

## What this is
A tool-using AI agent built from scratch in Python using AWS Bedrock (Claude 3 Haiku).
The goal is to learn agent concepts by building one incrementally.

## Location
- Code: `agent/agent.py`
- Docs: `agent/README.md`
- AWS account: `975590565568` (personal account, us-east-1)
- Run with: `python3 agent.py` (from the `agent/` directory)
- Credentials: `ada credentials update --account=975590565568 --role=IibsAdminAccess-DO-NOT-DELETE --provider=conduit`

## What's been built

### Core agent loop
- LLM sits in a while loop: receives user message → calls tools (or not) → returns text response
- Uses AWS Bedrock Converse API with Claude 3 Haiku
- Interactive chat REPL in the terminal
- Multi-turn conversation (message history persists across turns)

### Tools (3)
1. **get_weather** — real weather via Open-Meteo API (free, no key). Geocodes location name → lat/lon → current temp & wind.
2. **calculate** — safe math evaluation using AST parsing (replaced dangerous `eval`)
3. **read_file** — reads local files, restricted to current directory only

### Safeguards added (in order)
1. **Max iterations (5)** — prevents infinite tool-call loops
2. **Error handling (try/except)** — tool failures return error to LLM instead of crashing; uses `status: "error"` in tool results
3. **Input validation on calculate** — AST-based allowlist (only numbers + basic math ops), blocks code injection like `__import__('os').system(...)`
4. **Path restriction on read_file** — `os.path.abspath` resolves traversal tricks, only allows files under current directory
5. **Human-in-the-loop** — `SENSITIVE_TOOLS` set; `read_file` requires user confirmation (`y/N` prompt) before executing
6. **Output guardrails** — `check_output()` scans LLM response for AWS keys, secrets, passwords via regex before displaying; blocks response if found

## Key concepts learned
- The agent loop pattern: User → LLM → (tool call → execute → feed back)* → text response
- The LLM doesn't call tools — YOUR CODE does. The LLM only outputs structured JSON requesting a call.
- Tools are just Python functions + JSON schemas. The LLM never sees your code, only the schemas.
- The LLM transforms arguments intelligently (e.g., "NYC" → "New York City") based on its training data.
- The LLM can choose NOT to call a tool (e.g., refused to look up weather on Mars).
- LLM judgment is not a reliable security layer — code-level validation is required.
- Defense in depth: LLM judgment + code validation + try/except together.
- Allowlist good input, don't blocklist bad input.
- Treat LLM tool arguments like untrusted user input.

## Suggested next steps (not yet done)
Pick from these when resuming:

### New capabilities
- **Add a new tool** (e.g., web search, write file) — practice the plug-in pattern
- **Conversation memory** — save/load chat history to file for persistence across sessions
- **Streaming responses** — show tokens as they arrive instead of waiting for full response
- **System prompt engineering** — give the agent a persona or specific instructions
- **Multi-step reasoning (ReAct)** — Thought → Action → Observation loop, agent plans before acting

### More advanced
- **Multi-agent systems** — multiple agents collaborating, agent-as-a-tool
- **Observability/logging** — log every LLM call, tool call, and result
- **Cost control** — token counting, caching
