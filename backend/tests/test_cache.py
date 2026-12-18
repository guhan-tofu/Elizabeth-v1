import asyncio
import time

import httpx

from app.services.anilist import AniListClient
from app.services.cache import ResponseCache


def make(tmp_path, handler, ttl=3600):
    cache = ResponseCache(tmp_path / "c.db", ttl_seconds=ttl)
    asyncio.run(cache.init())
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return AniListClient(http, "https://anilist.test", cache=cache), cache


def counting(body, delay=0.0):
    calls = []

    async def handler(request):
        calls.append(request)
        await asyncio.sleep(delay)
        return httpx.Response(200, json=body)
    return handler, calls


def test_repeat_query_is_served_from_cache(tmp_path):
    handler, calls = counting({"data": {"x": 1}})
    client, cache = make(tmp_path, handler)

    async def go():
        return await client.query("q"), await client.query("q"), await client.query("other")
    assert asyncio.run(go()) == ({"x": 1}, {"x": 1}, {"x": 1})
    assert len(calls) == 2 and cache.hits == 1


def test_identical_queries_in_flight_share_one_request(tmp_path):
    handler, calls = counting({"data": {"x": 1}}, delay=0.05)
    client, _ = make(tmp_path, handler)

    async def go():
        return await asyncio.gather(*(client.query("same") for _ in range(5)))
    assert asyncio.run(go()) == [{"x": 1}] * 5
    assert len(calls) == 1


def test_partial_answers_and_expired_entries_are_not_reused(tmp_path):
    handler, calls = counting({"data": {"x": 1}, "errors": [{"message": "one alias failed"}]})
    client, _ = make(tmp_path, handler)

    async def go():
        await client.query("q")
        await client.query("q")
    asyncio.run(go())
    assert len(calls) == 2

    handler, calls = counting({"data": {"x": 1}})
    client, cache = make(tmp_path / "b", handler, ttl=0.01)
    asyncio.run(client.query("q"))
    time.sleep(0.02)
    asyncio.run(client.query("q"))
    assert len(calls) == 2
    time.sleep(0.02)
    assert asyncio.run(cache.purge_expired()) == 1


def test_cache_can_be_bypassed(tmp_path):
    handler, calls = counting({"data": {"x": 1}})
    client, _ = make(tmp_path, handler)

    async def go():
        await client.query("q", use_cache=False)
        await client.query("q", use_cache=False)
    asyncio.run(go())
    assert len(calls) == 2


def test_titles_are_cached_one_by_one_so_overlapping_batches_reuse_them(tmp_path):
    import json
    import re

    from tests.test_anilist import media
    asked = []

    def handler(request):
        q = json.loads(request.content)["query"]
        titles = re.findall(r'search: "([^"]+)"', q)
        asked.append(titles)
        data = {f"t{m.group(1)}": {"media": [media(len(m.group(2)), m.group(2))]}
                for m in re.finditer(r't(\d+): Page\(perPage: 1\) \{ media\(search: "([^"]+)"', q)}
        return httpx.Response(200, json={"data": data})
    client, _ = make(tmp_path, handler)

    async def go():
        first = await client.resolve_titles(["Cowboy Bebop", "Trigun"], "suggested")
        second = await client.resolve_titles(["Trigun", "cowboy bebop", "Outlaw Star"], "suggested")
        return first, second
    first, second = asyncio.run(go())
    assert asked == [["Cowboy Bebop", "Trigun"], ["Outlaw Star"]]   # only the new title went to AniList
    assert [c.title for c in second] == ["Trigun", "Cowboy Bebop", "Outlaw Star"]
