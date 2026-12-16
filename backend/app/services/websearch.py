"""Linkup web search, returning compact text for title extraction."""
from linkup import LinkupClient


class WebSearch:
    def __init__(self, api_key: str, depth: str = "fast", timeout: float = 20.0):
        self.client = LinkupClient(api_key=api_key)
        self.depth = depth
        self.timeout = timeout

    async def search(self, query: str, max_results: int = 6) -> str:
        resp = await self.client.async_search(
            query=query,
            depth=self.depth,
            output_type="searchResults",
            max_results=max_results,
            timeout=self.timeout,
        )
        chunks = []
        for r in resp.results[:max_results]:
            content = (getattr(r, "content", "") or "")[:1200]
            chunks.append(f"### {r.name}\n{r.url}\n{content}")
        return "\n\n".join(chunks)
