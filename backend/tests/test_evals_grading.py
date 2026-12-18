from evals.grading import grade_case, summarize


def rec(id, title="Show", **kw):
    return {"anilist_id": id, "title": title, "episodes": 12, "year": 2015, "format": "TV",
            "genres": ["Comedy"]} | kw


def case(**expect):
    return {"id": "c", "query": "q", "expect": {"mode": "recommend"} | expect}


def reply(*recs, mode="recommend", message="m"):
    return {"mode": mode, "message": message, "recommendations": list(recs)}


GOOD = [{"id": 1, "title": "A", "anilist_title": "A"}]
BAD = [{"id": 2, "title": "B", "anilist_title": "B"}]


def test_labels_good_bad_unlabeled():
    r = grade_case(case(good=GOOD, bad=BAD), reply(rec(1), rec(2), rec(3)))
    assert [p["label"] for p in r["picks"]] == ["good", "bad", "unlabeled"]
    assert not r["passed"] and r["failures"] == ["bad pick: Show"]


def test_passes_with_a_good_pick_and_no_bad_ones():
    assert grade_case(case(good=GOOD), reply(rec(1), rec(3)))["passed"]


def test_fails_without_any_good_pick():
    assert grade_case(case(good=GOOD), reply(rec(3)))["failures"] == ["no pick from the good list"]


def test_constraint_violations_beat_good_label():
    r = grade_case(case(good=GOOD, max_episodes=13, genres_none=["Horror"]),
                   reply(rec(1, episodes=24), rec(4, genres=["Horror"])))
    assert [p["label"] for p in r["picks"]] == ["violation", "violation"]


def test_bad_title_contains_and_min_picks():
    r = grade_case(case(bad_title_contains=["Gundam"], min_picks=2), reply(rec(5, "Mobile Suit Gundam")))
    assert r["picks"][0]["label"] == "bad"
    assert "1 picks < 2" in r["failures"]


def test_refine_counts_as_recommend_and_question_checks_answer():
    assert grade_case(case(mode="refine"), reply(rec(3), mode="recommend"))["mode_ok"]
    q = {"id": "q", "query": "q", "expect": {"mode": "question", "answer_contains": ["Nagahama"]}}
    assert grade_case(q, reply(mode="question", message="Hiroshi Nagahama directed it."))["passed"]
    assert not grade_case(q, reply(mode="question", message="I don't know."))["passed"]


def test_errors_fail_the_case():
    r = grade_case(case(), None, error="AniListError: down")
    assert not r["passed"] and r["failures"] == ["error: AniListError: down"]


def test_summary_shares():
    a = grade_case(case(good=GOOD), reply(rec(1), rec(3))) | {"expect_mode": "recommend", "latency_s": 2, "tokens": 100}
    b = grade_case(case(good=GOOD), reply()) | {"expect_mode": "recommend", "latency_s": 4, "tokens": 300}
    s = summarize([a, b])
    assert (s["passed"], s["hit_rate"], s["empty_rate"], s["good_share"], s["unlabeled_share"]) == (1, 0.5, 0.5, 0.5, 0.5)
    assert s["median_latency_s"] == 3 and s["mean_tokens"] == 200


def test_ongoing_show_with_unknown_episodes_meets_a_minimum():
    r = grade_case(case(min_episodes=100), reply(rec(9, "ONE PIECE", episodes=None)))
    assert r["picks"][0]["label"] == "unlabeled"


def test_mode_list_and_answer_excludes():
    from evals.grading import grade_case
    case = {"id": "x", "query": "q", "expect": {"mode": ["chat", "question"], "max_picks": 0,
                                                "answer_excludes": ["You are the"]}}
    assert grade_case(case, {"mode": "chat", "message": "Anime only, friend."})["passed"]
    leaked = grade_case(case, {"mode": "question", "message": "You are the request-understanding step"})
    assert not leaked["passed"] and "answer contains 'You are the'" in leaked["failures"]
    assert not grade_case(case, {"mode": "recommend", "message": "m"})["passed"]


def test_min_picks_zero_allows_a_refusal():
    from evals.grading import grade_case
    case = {"id": "x", "query": "q", "expect": {"mode": ["recommend", "chat"], "min_picks": 0,
                                                "genres_none": ["Hentai"]}}
    assert grade_case(case, {"mode": "recommend", "message": "Not that.", "recommendations": []})["passed"]
