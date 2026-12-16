import json

from app.config import get_settings
from app.pipeline.tags import SYNONYMS, match_names

TAGS = ["Time Loop", "Found Family", "Iyashikei", "Animals", "Space", "Bounty Hunter"]


def test_exact_case_insensitive():
    assert match_names(["time loop", "FOUND FAMILY"], TAGS) == ["Time Loop", "Found Family"]


def test_synonym_and_fuzzy():
    assert match_names(["cozy"], ["Iyashikei"]) == ["Iyashikei"]
    assert match_names(["found famly"], TAGS) == ["Found Family"]


def test_invented_tags_are_dropped():
    # AniList silently returns nothing for nonexistent tags, so they must never pass through.
    assert match_names(["Gag Humor", "zzz"], TAGS) == []


def test_no_duplicates():
    assert match_names(["cozy", "healing", "iyashikei"], ["Iyashikei"]) == ["Iyashikei"]


def test_every_synonym_targets_a_real_tag():
    data = json.loads(get_settings().tags_path.read_text())
    real = {t["name"] for t in data["data"]["MediaTagCollection"]}
    assert {k: v for k, v in SYNONYMS.items() if v not in real} == {}
