"""Q&A agent: the one place Elizabeth stays agentic.

Factual questions ("who directed Mushishi?") have unpredictable steps, so an
agent with a small, read-only, hand-picked tool set handles them.
"""
from pathlib import Path

from agents import Agent, Runner, function_tool
from agents.mcp import MCPServerStdio, create_static_tool_filter

from app.services.websearch import WebSearch
from app.tracing import current_trace

# Read-only lookups only. The MCP server exposes ~44 tools, including writes
# like delete_activity / update_user — never expose those to the model.
QA_MCP_TOOLS = [
    "search_anime", "get_anime",
    "search_character", "get_character",
    "search_staff", "get_staff",
    "search_studio", "get_studio",
]

INSTRUCTIONS = (Path(__file__).resolve().parent.parent / "prompts" / "qa.md").read_text()


def build_mcp_server(command: str, args: list[str]) -> MCPServerStdio:
    return MCPServerStdio(
        name="anilist",
        params={"command": command, "args": args},
        tool_filter=create_static_tool_filter(allowed_tool_names=QA_MCP_TOOLS),
        cache_tools_list=True,
        client_session_timeout_seconds=30,
    )


class QAAgent:
    def __init__(self, model: str, web: WebSearch, mcp_server: MCPServerStdio | None):
        @function_tool
        async def search_web(query: str) -> str:
            """Search the web for recent anime news or facts AniList cannot answer."""
            return await web.search(query, max_results=4)

        self.agent = Agent(
            name="Elizabeth Q&A",
            model=model,
            instructions=INSTRUCTIONS,
            tools=[search_web],
            mcp_servers=[mcp_server] if mcp_server else [],
        )

    async def answer(self, question: str, context: str) -> str:
        prompt = f"{context}\n\nQuestion: {question}" if context else question
        result = await Runner.run(self.agent, prompt, max_turns=8)
        answer = str(result.final_output)
        trace = current_trace.get()
        if trace is not None:
            tools = [
                getattr(item.raw_item, "name", None)
                for item in result.new_items
                if type(item).__name__ == "ToolCallItem"
            ]
            usage = getattr(getattr(result, "context_wrapper", None), "usage", None)
            trace.record("qa", tools_called=[t for t in tools if t], answer=answer)
            trace.add_llm_call(
                model=self.agent.model, ms=0,
                input_tokens=getattr(usage, "input_tokens", None),
                output_tokens=getattr(usage, "output_tokens", None),
            )
        return answer
