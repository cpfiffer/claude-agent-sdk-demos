# Multi-Agent Research System

A multi-agent research system that coordinates specialized subagents to research any topic and generate comprehensive reports.

## Quick Start

```bash
# Install dependencies
uv sync

# Set your API key
export ANTHROPIC_API_KEY="your-api-key"

# Run the agent
uv run research_agent/agent.py
```

Then ask: "Research quantum computing developments in 2025"

## How It Works

1. **Lead agent** breaks your request into 2-4 subtopics
2. Spawns **researcher subagents in parallel** to search the web
3. Each researcher saves findings to `files/research_notes/`
4. Spawns **report-writer** to create final report in `files/reports/`

## Example Queries

**Basic Research:**
- "Research quantum computing developments"
- "What are current trends in renewable energy?"
- "Research the Detroit Lions 2025 season"

**With Memory Enabled:**
- "What have I researched before?"
- "Update my quantum computing research with the latest news"
- "Compare this to the renewable energy research we did last week"

## Agents

**Lead Agent** - Coordinates everything, only uses `Task` tool
**Researcher Agents** - Use `WebSearch` and `Write` to gather information
**Report-Writer Agent** - Uses `Read`, `Glob`, `Write` to synthesize findings

## 💾 Persistent Memory (Optional)

The research agent now supports **persistent memory** across sessions using the [Agentic Learning SDK](https://github.com/letta-ai/agentic-learning-sdk). When enabled, the agent remembers:

- Past research topics and findings
- Previous conversation context
- Patterns in your research requests

### Memory Features

**Cross-Session Context:**
```
Session 1: "Research quantum computing in 2025"
Session 2 (days later): "Update my quantum computing research with latest developments"
→ Agent remembers the previous research context
```

**Automatic Memory Search:**
When you start a new research task, the agent automatically searches past sessions for related research and can reference previous findings.

### Setup

1. Get a Letta API key from [letta.com](https://www.letta.com/)
2. Set the environment variable:
   ```bash
   export LETTA_API_KEY="your-letta-key"
   ```
3. Memory features activate automatically when the key is detected

**Note:** The agent works perfectly fine without memory - it's an optional enhancement!

## Subagent Tracking with Hooks

The system includes comprehensive tracking of all tool calls using **SDK hooks**. Every time any agent uses a tool, it's automatically logged.

### What Gets Tracked

- **Who**: Which agent (RESEARCHER-1, RESEARCHER-2, etc.)
- **What**: Tool name (WebSearch, Write, Read, etc.)
- **When**: Timestamp of call
- **Input**: Parameters passed to the tool
- **Output**: Success/failure and result size

### How It Works

**Hooks** intercept every tool call before and after execution:

```python
hooks = {
    'PreToolUse': [HookMatcher(hooks=[tracker.pre_tool_use_hook])],
    'PostToolUse': [HookMatcher(hooks=[tracker.post_tool_use_hook])]
}
```

**parent_tool_use_id** links tool calls to their subagent:
- When lead agent spawns a researcher via `Task` tool → gets ID "task_123"
- All messages from that researcher include `parent_tool_use_id = "task_123"`
- Hooks use this ID to look up which subagent made the call

### Output Logs

Each session creates timestamped logs in `logs/session_YYYYMMDD_HHMMSS/`:

**transcript.txt** - Human-readable conversation with tool details:
```
[RESEARCHER-1] → WebSearch
    Input: query='quantum computing 2025'
[RESEARCHER-1] → Write
    Input: file='quantum_hardware.md' (1234 chars)
```

**tool_calls.jsonl** - Structured JSON for analysis:
```json
{"event":"tool_call_start","agent_id":"RESEARCHER-1","tool_name":"WebSearch",...}
{"event":"tool_call_complete","success":true,"output_size":15234}
```

### Key Files

- `agent.py` - Main entry point, registers hooks
- `utils/subagent_tracker.py` - Hook implementation
- `utils/message_handler.py` - Extracts parent_tool_use_id
- `prompts/` - Agent instructions

