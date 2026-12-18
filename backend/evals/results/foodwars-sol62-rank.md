# Eval: foodwars-sol62-rank

Models: understand `gpt-4o-mini`, rank `gpt-6.2-sol`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 9 cases, 27 picks, 0 errors.

| Metric | Value | foodwars-4o-rank | Change |
|---|---|---|---|
| Cases passed | 100% | 100% | +0% |
| Recommend cases with a good pick | 100% | 100% | +0% |
| Picks on the good list | 93% | 93% | +0% |
| Picks on the bad list | 0% | 0% | +0% |
| Picks breaking a constraint | 0% | 0% | +0% |
| Picks not yet labelled | 7% | 7% | +0% |
| Recommend cases with no picks | 0% | 0% | +0% |
| Mode correct | 100% | 100% | +0% |
| Median latency (s) | 10.36 | 8.29 | +2.07 |
| p90 latency (s) | 40.18 | 46.4 | -6.22 |
| Mean tokens per request | 6422 | 6425 | -3 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `like-food-wars` | 3/3 |
| `like-food-wars-any-others` | 3/3 |
| `food-wars-complaint` | 3/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars #1` | pass | Yakitate!! Japan (good), Iron Wok Jan! (good), Ben-To (good) |  |
| `like-food-wars-any-others #1` | pass | Fermat Kitchen (good), Ben-To (good), Campfire Cooking in Another World with my Absurd Skill (good) |  |
| `food-wars-complaint #1` | pass | Yumeiro Patissiere (unlabeled), Fermat Kitchen (good), Campfire Cooking in Another World with my Absurd Skill (good) |  |
| `like-food-wars #2` | pass | Yakitate!! Japan (good), Iron Wok Jan! (good), Ben-To (good) |  |
| `like-food-wars-any-others #2` | pass | Cooking Master Boy (good), Mister Ajikko (unlabeled), Fermat Kitchen (good) |  |
| `food-wars-complaint #2` | pass | Fermat Kitchen (good), Campfire Cooking in Another World with my Absurd Skill (good), Gourmet Girl Graffiti (good) |  |
| `like-food-wars #3` | pass | Yakitate!! Japan (good), Iron Wok Jan! (good), Ben-To (good) |  |
| `like-food-wars-any-others #3` | pass | Fermat Kitchen (good), Toriko (good), Delicious in Dungeon (good) |  |
| `food-wars-complaint #3` | pass | Fermat Kitchen (good), Campfire Cooking in Another World with my Absurd Skill (good), Gourmet Girl Graffiti (good) |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `food-wars-complaint`: Yumeiro Patissiere (AniList 6586)
- `like-food-wars-any-others`: Mister Ajikko (AniList 3437)
