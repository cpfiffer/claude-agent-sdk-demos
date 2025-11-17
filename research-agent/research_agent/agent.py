"""Entry point for research agent using AgentDefinition for subagents."""

import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv
from claude_agent_sdk import ClaudeSDKClient, ClaudeAgentOptions, AgentDefinition, HookMatcher

from research_agent.utils.subagent_tracker import SubagentTracker
from research_agent.utils.transcript import setup_session, TranscriptWriter
from research_agent.utils.message_handler import process_assistant_message

# Optional: Import Agentic Learning SDK for persistent memory
try:
    from agentic_learning import learning, AgenticLearning
    MEMORY_AVAILABLE = True
except ImportError:
    MEMORY_AVAILABLE = False

# Load environment variables
load_dotenv()

# Paths to prompt files
PROMPTS_DIR = Path(__file__).parent / "prompts"


def load_prompt(filename: str) -> str:
    """Load a prompt from the prompts directory."""
    prompt_path = PROMPTS_DIR / filename
    with open(prompt_path, "r", encoding="utf-8") as f:
        return f.read().strip()


async def chat():
    """Start interactive chat with the research agent."""

    # Check API key first, before creating any files
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("\nError: ANTHROPIC_API_KEY not found.")
        print("Set it in a .env file or export it in your shell.")
        print("Get your key at: https://console.anthropic.com/settings/keys\n")
        return

    # Setup session directory and transcript
    transcript_file, session_dir = setup_session()

    # Create transcript writer
    transcript = TranscriptWriter(transcript_file)

    # Load prompts
    lead_agent_prompt = load_prompt("lead_agent.txt")
    researcher_prompt = load_prompt("researcher.txt")
    report_writer_prompt = load_prompt("report_writer.txt")

    # Initialize subagent tracker with transcript writer and session directory
    tracker = SubagentTracker(transcript_writer=transcript, session_dir=session_dir)

    # Define specialized subagents
    agents = {
        "researcher": AgentDefinition(
            description=(
                "Use this agent when you need to gather research information on any topic. "
                "The researcher uses web search to find relevant information, articles, and sources "
                "from across the internet. Writes research findings to files/research_notes/ "
                "for later use by report writers. Ideal for complex research tasks "
                "that require deep searching and cross-referencing."
            ),
            tools=["WebSearch", "Write"],
            prompt=researcher_prompt,
            model="haiku"
        ),
        "report-writer": AgentDefinition(
            description=(
                "Use this agent when you need to create a formal research report document. "
                "The report-writer reads research findings from files/research_notes/ and synthesizes "
                "them into clear, concise, professionally formatted reports in files/reports/. "
                "Ideal for creating structured documents with proper citations and organization. "
                "Does NOT conduct web searches - only reads existing research notes and creates reports."
            ),
            tools=["Skill", "Write", "Glob", "Read"],
            prompt=report_writer_prompt,
            model="haiku"
        )
    }

    # Set up hooks for tracking
    hooks = {
        'PreToolUse': [
            HookMatcher(
                matcher=None,  # Match all tools
                hooks=[tracker.pre_tool_use_hook]
            )
        ],
        'PostToolUse': [
            HookMatcher(
                matcher=None,  # Match all tools
                hooks=[tracker.post_tool_use_hook]
            )
        ]
    }

    options = ClaudeAgentOptions(
        permission_mode="bypassPermissions",
        setting_sources=["project"],  # Load skills from project .claude directory
        system_prompt=lead_agent_prompt,
        allowed_tools=["Task"],
        agents=agents,
        hooks=hooks,
        model="haiku"
    )

    # Initialize memory if available
    learning_client = None
    if MEMORY_AVAILABLE:
        try:
            learning_client = AgenticLearning()
            print("\n✨ Memory enabled - Agent will remember past research across sessions")
        except Exception as e:
            print(f"\n⚠️  Memory unavailable: {e}")
            print("Continuing without memory...")
            learning_client = None
    
    print("\n=== Research Agent ===")
    print("Ask me to research any topic, gather information, or analyze documents.")
    print("I can delegate complex tasks to specialized researcher and report-writer agents.")
    print(f"\nRegistered subagents: {', '.join(agents.keys())}")
    print(f"Session logs: {session_dir}")
    if learning_client:
        print("\n💡 Memory features:")
        print("  - Remembers past research topics and findings")
        print("  - Can reference previous sessions")
        print("  - Try: 'What have I researched before?' or 'Update my [topic] research'")
    print("Type 'exit' or 'quit' to end.\n")

    try:
        # Use learning context if memory is available
        learning_context = learning(agent="research-lead", client=learning_client) if learning_client else None
        
        if learning_context:
            await learning_context.__aenter__()
        
        try:
            async with ClaudeSDKClient(options=options) as client:
                while True:
                    # Get input
                    try:
                        user_input = input("\nYou: ").strip()
                    except (EOFError, KeyboardInterrupt):
                        break

                    if not user_input or user_input.lower() in ["exit", "quit", "q"]:
                        break

                    # Optional: Search past research before starting
                    if learning_client and user_input and not user_input.startswith(('exit', 'quit')):
                        try:
                            past_research = learning_client.memory.search(
                                agent="research-lead",
                                query=user_input,
                                limit=3
                            )
                            if past_research:
                                transcript.write(f"\n📚 Found {len(past_research)} related past research sessions\n")
                                print(f"\n📚 Found {len(past_research)} related past research in memory")
                        except Exception as e:
                            # Silently continue if memory search fails
                            pass

                    # Write user input to transcript (file only, not console)
                    transcript.write_to_file(f"\nYou: {user_input}\n")

                    # Send to agent
                    await client.query(prompt=user_input)

                    transcript.write("\nAgent: ", end="")

                    # Stream and process response
                    async for msg in client.receive_response():
                        if type(msg).__name__ == 'AssistantMessage':
                            process_assistant_message(msg, tracker, transcript)

                    transcript.write("\n")
        finally:
            if learning_context:
                await learning_context.__aexit__(None, None, None)
    finally:
        transcript.write("\n\nGoodbye!\n")
        transcript.close()
        tracker.close()
        print(f"\nSession logs saved to: {session_dir}")
        print(f"  - Transcript: {transcript_file}")
        print(f"  - Tool calls: {session_dir / 'tool_calls.jsonl'}")


if __name__ == "__main__":
    asyncio.run(chat())
