# Eval: foodwars-4o-rank

Models: understand `gpt-4o-mini`, rank `gpt-4o`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 9 cases, 27 picks, 0 errors.

| Metric | Value | foodwars-mini | Change |
|---|---|---|---|
| Cases passed | 100% | 56% | +44% |
| Recommend cases with a good pick | 100% | 89% | +11% |
| Picks on the good list | 93% | 59% | +33% |
| Picks on the bad list | 0% | 22% | -22% |
| Picks breaking a constraint | 0% | 0% | +0% |
| Picks not yet labelled | 7% | 18% | -11% |
| Recommend cases with no picks | 0% | 0% | +0% |
| Mode correct | 100% | 100% | +0% |
| Median latency (s) | 8.29 | 7.57 | +0.72 |
| p90 latency (s) | 46.4 | 41.86 | +4.54 |
| Mean tokens per request | 6425 | 5891 | +534 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `like-food-wars` | 3/3 |
| `like-food-wars-any-others` | 3/3 |
| `food-wars-complaint` | 3/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars #1` | pass | Yakitate!! Japan (good), Gourmet Girl Graffiti (good), Delicious in Dungeon (good) |  |
| `like-food-wars-any-others #1` | pass | Delicious in Dungeon (good), Campfire Cooking in Another World with my Absurd Skill (good), Toriko (good) |  |
| `food-wars-complaint #1` | pass | Iron Wok Jan! (good), Toriko (good), Ben-To (good) |  |
| `like-food-wars #2` | pass | Yakitate!! Japan (good), Delicious in Dungeon (good), Iron Wok Jan! (good) |  |
| `like-food-wars-any-others #2` | pass | Delicious in Dungeon (good), Campfire Cooking in Another World with my Absurd Skill (good), Iron Wok Jan! (good) |  |
| `food-wars-complaint #2` | pass | Delicious in Dungeon (good), Campfire Cooking in Another World with my Absurd Skill (good), Restaurant to Another World (good) |  |
| `like-food-wars #3` | pass | Yakitate!! Japan (good), Ms. Koizumi Loves Ramen Noodles (unlabeled), Iron Wok Jan! (good) |  |
| `like-food-wars-any-others #3` | pass | Delicious in Dungeon (good), Campfire Cooking in Another World with my Absurd Skill (good), Restaurant to Another World (good) |  |
| `food-wars-complaint #3` | pass | Ms. Koizumi Loves Ramen Noodles (unlabeled), Restaurant to Another World (good), Gourmet Girl Graffiti (good) |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `food-wars-complaint`: Ms. Koizumi Loves Ramen Noodles (AniList 98529)
- `like-food-wars`: Ms. Koizumi Loves Ramen Noodles (AniList 98529)
