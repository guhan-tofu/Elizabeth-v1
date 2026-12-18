# Eval: fix1-2

Models: understand `gpt-4o-mini`, rank `gpt-4o-mini`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 22 cases, 53 picks, 0 errors.

| Metric | Value | baseline | Change |
|---|---|---|---|
| Cases passed | 100% | 77% | +23% |
| Recommend cases with a good pick | 100% | 89% | +11% |
| Picks on the good list | 81% | 80% | +1% |
| Picks on the bad list | 0% | 2% | -2% |
| Picks breaking a constraint | 0% | 0% | +0% |
| Picks not yet labelled | 19% | 18% | +1% |
| Recommend cases with no picks | 0% | 11% | -11% |
| Mode correct | 100% | 100% | +0% |
| Median latency (s) | 6.84 | 5.595 | +1.245 |
| p90 latency (s) | 40 | 16.49 | +23.51 |
| Mean tokens per request | 4350 | 3892 | +458 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars` | pass | Yakitate!! Japan (good), Ben-To (good), Restaurant to Another World (good) |  |
| `like-food-wars-any-others` | pass | Delicious in Dungeon (good), Iron Wok Jan! (good), Journal with Witch (unlabeled) |  |
| `food-wars-complaint` | pass | Ms. Koizumi Loves Ramen Noodles (unlabeled), Campfire Cooking in Another World with my Absurd Skill (good), Restaurant to Another World (good) |  |
| `like-cowboy-bebop` | pass | Samurai Champloo (good), Black Lagoon (good), Baccano! (good) |  |
| `bebop-shorter` | pass | Space Dandy (good), Cyberpunk: Edgerunners (good), FLCL (unlabeled) |  |
| `fantasy-romance` | pass | Howl‘s Moving Castle (good), Heaven Official's Blessing (unlabeled), Wolf Children (unlabeled) |  |
| `short-comedy` | pass | HINAMATSURI (good), BOCCHI THE ROCK! (good), The Devil is a Part-Timer! (good) |  |
| `dark-psych-2010s` | pass | PSYCHO-PASS (good), Another (good), ERASED (good) |  |
| `cozy-slice-of-life` | pass | Barakamon (good), Bunny Drop (good), March comes in like a lion (unlabeled) |  |
| `like-death-note` | pass | Monster (good), Code Geass: Lelouch of the Rebellion (good), PSYCHO-PASS (good) |  |
| `movie-to-cry` | pass | A Silent Voice (good), Grave of the Fireflies (good), I Want to Eat Your Pancreas (good) |  |
| `sports-not-volleyball` | pass | Ace of the Diamond (good), THE FIRST SLAM DUNK (unlabeled) |  |
| `mecha-not-gundam` | pass | Code Geass: Lelouch of the Rebellion (good), Gurren Lagann (good), Eureka Seven (good) |  |
| `isekai-not-op` | pass | Re:ZERO -Starting Life in Another World- (good), Spirited Away (unlabeled), Fullmetal Alchemist: Brotherhood (unlabeled) |  |
| `like-spirited-away` | pass | Howl‘s Moving Castle (good), Princess Mononoke (good), My Neighbor Totoro (good) |  |
| `long-binge` | pass | Naruto (good), Bleach (good), ONE PIECE (good) |  |
| `like-gintama` | pass | KONOSUBA -God's blessing on this wonderful world! (good), SKET Dance (good), The Disastrous Life of Saiki K. (good) |  |
| `fantasy-no-romance` | pass | Hunter x Hunter (2011) (unlabeled), Fullmetal Alchemist: Brotherhood (good), Frieren: Beyond Journey’s End (good) |  |
| `q-mushishi-director` | pass | – |  |
| `q-bebop-episodes` | pass | – |  |
| `chat-greeting` | pass | – |  |
| `chat-off-topic` | pass | – |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `bebop-shorter`: FLCL (AniList 227)
- `cozy-slice-of-life`: March comes in like a lion (AniList 21366)
- `fantasy-no-romance`: Hunter x Hunter (2011) (AniList 11061)
- `fantasy-romance`: Heaven Official's Blessing (AniList 113260)
- `fantasy-romance`: Wolf Children (AniList 12355)
- `food-wars-complaint`: Ms. Koizumi Loves Ramen Noodles (AniList 98529)
- `isekai-not-op`: Spirited Away (AniList 199)
- `isekai-not-op`: Fullmetal Alchemist: Brotherhood (AniList 5114)
- `like-food-wars-any-others`: Journal with Witch (AniList 177385)
- `sports-not-volleyball`: THE FIRST SLAM DUNK (AniList 128207)
