import asyncio
import json

import httpx

from app.services.anilist import AniListClient, is_sequel, to_candidate
from app.text import strip_html


def media(id, title="X", **kw):
    m = {"id": id, "title": {"english": title, "romaji": None}, "format": "TV", "episodes": 12,
         "genres": ["Action"], "tags": [{"name": "Space", "rank": 90, "isMediaSpoiler": False},
                                        {"name": "Twist", "rank": 95, "isMediaSpoiler": True}],
         "averageScore": 80, "popularity": 1000, "startDate": {"year": 2015, "month": 4},
         "description": "Hello<br>world <i>&amp; more</i>", "coverImage": {"large": "img"},
         "siteUrl": "url", "isAdult": False, "relations": {"edges": []}}
    return m | kw


def run(coro):
    return asyncio.run(coro)


def client(handler):
    return AniListClient(httpx.AsyncClient(transport=httpx.MockTransport(handler)), "https://anilist.test")


def test_to_candidate_strips_html_and_spoiler_tags():
    c = to_candidate(media(1, "Bebop"), "web")
    assert c.title == "Bebop" and c.tags == ["Space"] and c.sources == ["web"]
    assert c.description == "Hello\nworld & more"


def test_is_sequel_only_when_prequel_aired_earlier():
    earlier = {"edges": [{"relationType": "PREQUEL", "node": {"type": "ANIME", "startDate": {"year": 2010, "month": 1}}}]}
    later = {"edges": [{"relationType": "PREQUEL", "node": {"type": "ANIME", "startDate": {"year": 2021, "month": 12}}}]}
    manga = {"edges": [{"relationType": "PREQUEL", "node": {"type": "MANGA", "startDate": {"year": 2000}}}]}
    assert is_sequel(media(1, relations=earlier))
    assert not is_sequel(media(1, relations=later))  # e.g. Jujutsu Kaisen and the later JJK 0 movie
    assert not is_sequel(media(1, relations=manga))


def test_is_sequel_same_month_prequel_and_parent():
    same_month = {"edges": [{"relationType": "PREQUEL", "node": {"type": "ANIME", "startDate": {"year": 2015, "month": 4}}}]}
    parent = {"edges": [{"relationType": "PARENT", "node": {"type": "ANIME", "startDate": {"year": 2020, "month": 1}}}]}
    assert is_sequel(media(1, relations=same_month))  # e.g. Gintama: THE VERY FINAL
    assert is_sequel(media(1, relations=parent))      # e.g. K-ON! The Movie


def test_resolve_titles_batches_into_one_request_and_escapes():
    calls = []

    def handler(req):
        body = json.loads(req.content)
        calls.append(body["query"])
        return httpx.Response(200, json={"data": {"t0": {"media": [media(1, "A")]}, "t1": {"media": []}}})

    out = run(client(handler).resolve_titles(['A', 'B "quoted"', "A"], "llm"))
    assert len(calls) == 1
    assert '"B \\"quoted\\""' in calls[0]  # user/LLM text is escaped, not interpolated raw
    assert [c.id for c in out] == [1]


def test_retries_on_429_then_succeeds():
    attempts = {"n": 0}

    def handler(req):
        attempts["n"] += 1
        if attempts["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "0"})
        return httpx.Response(200, json={"data": {"GenreCollection": ["Action"]}})

    assert run(client(handler).query("query { GenreCollection }")) == {"GenreCollection": ["Action"]}
    assert attempts["n"] == 2


def test_strip_html_truncates_on_word_boundary():
    assert strip_html("one two three four", max_len=10) == "one two…"
    assert strip_html(None) == ""


def test_search_runs_on_constraints_alone():
    from tests.factories import constraints
    calls = []

    def handler(req):
        calls.append(json.loads(req.content)["query"])
        return httpx.Response(200, json={"data": {"constraints": {"media": [media(1, "Movie", format="MOVIE")]}}})

    out = run(client(handler).search([], [], constraints(formats=["MOVIE"])))
    assert [c.id for c in out] == [1]
    assert "format_in: [MOVIE]" in calls[0] and "genre_in" not in calls[0]
    assert run(client(handler).search([], [], constraints())) == []  # nothing to search on
    assert len(calls) == 1


def test_series_is_not_a_sequel_of_a_tie_in_movie():
    tie_in = {"relationType": "PREQUEL", "node": {"type": "ANIME", "format": "MOVIE", "startDate": {"year": 2011, "month": 3}}}
    toriko = media(1, "Toriko", format="TV", startDate={"year": 2011, "month": 4}, relations={"edges": [tie_in]})
    assert not is_sequel(toriko)
    prev_season = {"relationType": "PREQUEL", "node": {"type": "ANIME", "format": "TV", "startDate": {"year": 2010, "month": 1}}}
    assert is_sequel(media(2, format="TV", relations={"edges": [prev_season]}))
    assert is_sequel(media(3, format="MOVIE", relations={"edges": [prev_season]}))


def test_throttle_paces_requests_and_pauses_everyone_after_a_429():
    from app.services.anilist import Throttle
    now, slept = [0.0], []

    async def fake_sleep(d):
        slept.append(d)
        now[0] += d

    t = Throttle(per_minute=2, clock=lambda: now[0], sleep=fake_sleep)

    async def go():
        await t.wait()
        await t.wait()
        await t.wait()          # third in a minute waits for the first to age out
        t.pause(30)             # AniList said Retry-After: 30
        await t.wait()
    asyncio.run(go())
    assert slept[0] == 60 and slept[-1] >= 30


def test_rate_limit_longer_than_max_wait_fails_fast():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(429, headers={"Retry-After": "30"})
    c = client(handler)
    try:
        run(c.query("q"))
        raise AssertionError("expected AniListError")
    except Exception as e:  # noqa: BLE001
        assert "rate limit" in str(e)
    assert len(calls) == 1 and c.throttle.blocked_until > 0
