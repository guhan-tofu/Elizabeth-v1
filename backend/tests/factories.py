from app.models import Candidate, Constraints, Intent


def constraints(**kw) -> Constraints:
    base = dict(max_episodes=None, min_episodes=None, year_from=None, year_to=None, formats=[])
    return Constraints(**(base | kw))


def intent(**kw) -> Intent:
    base = dict(
        mode="recommend", reference_titles=[], genres=[], excluded_genres=[], tag_phrases=[],
        description="", suggested_titles=[], constraints=constraints(), reply="",
    )
    return Intent(**(base | kw))


def cand(id: int, **kw) -> Candidate:
    base = dict(id=id, title=f"Show {id}", format="TV", episodes=12, genres=["Action"], year=2015,
                popularity=1000, sources=["suggested"])
    return Candidate(**(base | kw))
