"""Map free-text theme phrases ("cozy", "time loop") to real AniList tags/genres.

The LLM is never trusted to name tags directly: AniList silently returns zero
results for a tag that does not exist.
"""
import difflib
import re

# Common phrasings that fuzzy matching won't catch.
SYNONYMS = {
    "time loop": "Time Loop", "time travel": "Time Manipulation",
    "isekai": "Isekai", "cozy": "Iyashikei", "healing": "Iyashikei", "relaxing": "Iyashikei",
    "found family": "Found Family", "anti hero": "Anti-Hero", "antihero": "Anti-Hero",
    "space": "Space", "cyberpunk": "Cyberpunk",
    "post apocalyptic": "Post-Apocalyptic", "dystopia": "Dystopian", "dystopian": "Dystopian",
    "school": "School", "high school": "School", "cooking": "Food", "food": "Food",
    "frogs": "Animals", "animals": "Animals", "mecha": "Real Robot", "gore": "Gore",
    "revenge": "Revenge", "tragedy": "Tragedy", "detective": "Detective", "mystery": "Detective",
    "music band": "Band", "idol": "Idol", "magic school": "Magic",
    "female protagonist": "Female Protagonist", "male protagonist": "Male Protagonist",
}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", s.lower()).strip()


def match_names(phrases: list[str], vocabulary: list[str], cutoff: float = 0.82) -> list[str]:
    by_norm = {_norm(v): v for v in vocabulary}
    vocab_set = set(vocabulary)
    out: list[str] = []
    for phrase in phrases:
        n = _norm(phrase)
        if not n:
            continue
        hit = by_norm.get(n)
        if not hit and n in SYNONYMS and SYNONYMS[n] in vocab_set:
            hit = SYNONYMS[n]
        if not hit:
            close = difflib.get_close_matches(n, list(by_norm), n=1, cutoff=cutoff)
            hit = by_norm[close[0]] if close else None
        if hit and hit not in out:
            out.append(hit)
    return out
