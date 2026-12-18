from app.models import Pick, RankResult
from app.pipeline.run import filter_candidates, history_text, resolve_exclusions, validate_picks
from app.sessions import Turn
from tests.factories import cand, constraints, intent


def ids(cands):
    return [c.id for c in cands]


def test_filter_excludes_references_shown_adult_sequels():
    cs = [cand(1), cand(2, is_adult=True), cand(3, is_sequel=True), cand(4), cand(5, format="MUSIC")]
    assert ids(filter_candidates(cs, intent(), exclude_ids={4}, excluded_genres=[], max_candidates=10)) == [1]


def test_filter_applies_constraints():
    it = intent(constraints=constraints(max_episodes=13, year_from=2010, year_to=2019))
    cs = [cand(1, episodes=12), cand(2, episodes=26), cand(3, episodes=None),
          cand(4, year=2005), cand(5, year=2021), cand(6, year=None)]
    assert ids(filter_candidates(cs, it, set(), [], 10)) == [1]


def test_episode_constraint_excludes_movies_unless_asked():
    short = intent(constraints=constraints(max_episodes=13))
    cs = [cand(1, episodes=12), cand(2, format="MOVIE", episodes=1)]
    assert ids(filter_candidates(cs, short, set(), [], 10)) == [1]
    movie = intent(constraints=constraints(max_episodes=13, formats=["MOVIE", "TV"]))
    assert ids(filter_candidates(cs, movie, set(), [], 10)) == [1, 2]


def test_filter_formats_and_excluded_genres():
    it = intent(constraints=constraints(formats=["MOVIE"]))
    cs = [cand(1, format="MOVIE"), cand(2, format="TV"), cand(3, format="MOVIE", genres=["Horror"])]
    assert ids(filter_candidates(cs, it, set(), ["Horror"], 10)) == [1]


def test_filter_merges_duplicate_sources_and_ranks_by_agreement():
    cs = [cand(1, popularity=10**6), cand(2, sources=["web"]), cand(2, sources=["search:genres"])]
    out = filter_candidates(cs, intent(), set(), [], 10)
    assert ids(out) == [2, 1]
    assert out[0].sources == ["web", "search:genres"]


def test_search_variants_count_as_one_source():
    generic = cand(1, popularity=10**6, sources=["search:strict", "search:genres", "search:tags"])
    agreed = cand(2, popularity=10, sources=["similar to Food Wars!"])
    agreed_too = cand(2, popularity=10, sources=["suggested"])
    out = filter_candidates([generic, agreed, agreed_too], intent(), set(), [], 10)
    assert ids(out) == [2, 1]  # two real sources beat one source queried three ways


def test_filter_caps_pool():
    assert len(filter_candidates([cand(i) for i in range(100)], intent(), set(), [], 40)) == 40


def test_validate_picks_drops_unknown_and_duplicates_and_clamps():
    r = RankResult(message="hi", picks=[
        Pick(anilist_id=1, score=15, reason="a"), Pick(anilist_id=99, score=8, reason="b"),
        Pick(anilist_id=1, score=7, reason="c"), Pick(anilist_id=2, score=0, reason="d"),
    ])
    cleaned, invalid = validate_picks(r, {1, 2, 3})
    assert [(p.anilist_id, p.score) for p in cleaned.picks] == [(1, 10), (2, 1)]
    assert invalid == [99]


def test_history_text_includes_recommended_titles():
    t = Turn("anime like Bebop", "Here you go", [{"id": 1, "title": "Trigun"}], None)
    assert history_text([t]) == "User: anime like Bebop\nElizabeth: Here you go [recommended: 1. Trigun]"


def test_a_wanted_genre_is_never_excluded():
    assert resolve_exclusions(["Sports"], ["Sports", "Romance"]) == ["Romance"]
