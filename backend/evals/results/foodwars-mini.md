# Eval: foodwars-mini

Models: understand `gpt-4o-mini`, rank `gpt-4o-mini`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 9 cases, 27 picks, 0 errors.

| Metric | Value |
|---|---|
| Cases passed | 56% |
| Recommend cases with a good pick | 89% |
| Picks on the good list | 59% |
| Picks on the bad list | 22% |
| Picks breaking a constraint | 0% |
| Picks not yet labelled | 18% |
| Recommend cases with no picks | 0% |
| Mode correct | 100% |
| Median latency (s) | 7.57 |
| p90 latency (s) | 41.86 |
| Mean tokens per request | 5891 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `like-food-wars` | 1/3 |
| `like-food-wars-any-others` | 2/3 |
| `food-wars-complaint` | 2/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars #1` | FAIL | Mob Psycho 100 (unlabeled), HAIKYU!! (bad), Fruits Basket (2019) (bad) | bad pick: HAIKYU!!; bad pick: Fruits Basket (2019); no pick from the good list — retrieved 34, pool 24; good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Toriko, Restaurant to Another World, Campfire Cooking in Another World with my Absurd Skill |
| `like-food-wars-any-others #1` | FAIL | Delicious in Dungeon (good), Fruits Basket (2019) (bad), Toriko (good) | bad pick: Fruits Basket (2019) — retrieved 33, pool 20; good but filtered: Ben-To (already shown or a reference title); good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Restaurant to Another World, Campfire Cooking in Another World with my Absurd Skill, Fermat Kitchen |
| `food-wars-complaint #1` | pass | Ben-To (good), Toriko (good), Gourmet Girl Graffiti (good) |  |
| `like-food-wars #2` | pass | Yakitate!! Japan (good), Toriko (good), The Eminence in Shadow (unlabeled) |  |
| `like-food-wars-any-others #2` | pass | Campfire Cooking in Another World with my Absurd Skill (good), Welcome to the Ballroom (unlabeled), March comes in like a lion (unlabeled) |  |
| `food-wars-complaint #2` | FAIL | Isekai Izakaya: Japanese Food From Another World (good), Gourmet Girl Graffiti (good), Fruits Basket (2019) (bad) | bad pick: Fruits Basket (2019) — retrieved 33, pool 21; good but filtered: Toriko (already shown or a reference title), Ben-To (already shown or a reference title); good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Restaurant to Another World, Campfire Cooking in Another World with my Absurd Skill, Delicious in Dungeon |
| `like-food-wars #3` | FAIL | Ben-To (good), HAIKYU!! (bad), Fruits Basket (2019) (bad) | bad pick: HAIKYU!!; bad pick: Fruits Basket (2019) — retrieved 33, pool 23; good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Toriko, Restaurant to Another World, Campfire Cooking in Another World with my Absurd Skill |
| `like-food-wars-any-others #3` | pass | Delicious in Dungeon (good), A Silent Voice (unlabeled), Yakitate!! Japan (good) |  |
| `food-wars-complaint #3` | pass | Delicious in Dungeon (good), Gourmet Girl Graffiti (good), Cooking Master Boy (good) |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `like-food-wars`: Mob Psycho 100 (AniList 21507)
- `like-food-wars`: The Eminence in Shadow (AniList 130298)
- `like-food-wars-any-others`: March comes in like a lion (AniList 21366)
- `like-food-wars-any-others`: Welcome to the Ballroom (AniList 98005)
- `like-food-wars-any-others`: A Silent Voice (AniList 20954)
