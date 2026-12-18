# Eval: foodwars-luna-rank

Models: understand `gpt-4o-mini`, rank `gpt-6-luna`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 9 cases, 27 picks, 0 errors.

| Metric | Value | foodwars-4o-rank | Change |
|---|---|---|---|
| Cases passed | 100% | 100% | +0% |
| Recommend cases with a good pick | 100% | 100% | +0% |
| Picks on the good list | 89% | 93% | -4% |
| Picks on the bad list | 0% | 0% | +0% |
| Picks breaking a constraint | 0% | 0% | +0% |
| Picks not yet labelled | 11% | 7% | +4% |
| Recommend cases with no picks | 0% | 0% | +0% |
| Mode correct | 100% | 100% | +0% |
| Median latency (s) | 12.37 | 8.29 | +4.08 |
| p90 latency (s) | 41.64 | 46.4 | -4.76 |
| Mean tokens per request | 6081 | 6425 | -344 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `like-food-wars` | 3/3 |
| `like-food-wars-any-others` | 3/3 |
| `food-wars-complaint` | 3/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars #1` | pass | Yakitate!! Japan (good), Ben-To (good), Fermat Kitchen (good) |  |
| `like-food-wars-any-others #1` | pass | Yumeiro Patissiere (unlabeled), Fermat Kitchen (good), Kakuriyo -Bed & Breakfast for Spirits- (unlabeled) |  |
| `food-wars-complaint #1` | pass | Iron Wok Jan! (good), Campfire Cooking in Another World with my Absurd Skill (good), Yona of the Dawn (unlabeled) |  |
| `like-food-wars #2` | pass | Yakitate!! Japan (good), Fermat Kitchen (good), Ben-To (good) |  |
| `like-food-wars-any-others #2` | pass | Iron Wok Jan! (good), Toriko (good), Delicious in Dungeon (good) |  |
| `food-wars-complaint #2` | pass | Iron Wok Jan! (good), Fermat Kitchen (good), Campfire Cooking in Another World with my Absurd Skill (good) |  |
| `like-food-wars #3` | pass | Yakitate!! Japan (good), Ben-To (good), Fermat Kitchen (good) |  |
| `like-food-wars-any-others #3` | pass | Ben-To (good), Campfire Cooking in Another World with my Absurd Skill (good), Toriko (good) |  |
| `food-wars-complaint #3` | pass | Iron Wok Jan! (good), Gourmet Girl Graffiti (good), Campfire Cooking in Another World with my Absurd Skill (good) |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `food-wars-complaint`: Yona of the Dawn (AniList 20770)
- `like-food-wars-any-others`: Kakuriyo -Bed & Breakfast for Spirits- (AniList 100500)
- `like-food-wars-any-others`: Yumeiro Patissiere (AniList 6586)
