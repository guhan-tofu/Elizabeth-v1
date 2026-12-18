# Eval: baseline

Models: understand `gpt-4o-mini`, rank `gpt-4o-mini`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 22 cases, 45 picks, 0 errors.

| Metric | Value |
|---|---|
| Cases passed | 77% |
| Recommend cases with a good pick | 89% |
| Picks on the good list | 80% |
| Picks on the bad list | 2% |
| Picks breaking a constraint | 0% |
| Picks not yet labelled | 18% |
| Recommend cases with no picks | 11% |
| Mode correct | 100% |
| Median latency (s) | 5.595 |
| p90 latency (s) | 16.49 |
| Mean tokens per request | 3892 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars` | pass | Ben-To (good), Delicious in Dungeon (good), Restaurant to Another World (good) |  |
| `like-food-wars-any-others` | FAIL | Campfire Cooking in Another World with my Absurd Skill (good), Classroom of the Elite (bad), Yakitate!! Japan (good) | bad pick: Classroom of the Elite — retrieved 34, pool 16; good but filtered: Toriko (sequel), Isekai Izakaya: Japanese Food From Another World (already shown or a reference title), Delicious in Dungeon (already shown or a reference title), Gourmet Girl Graffiti (already shown or a reference title); good in pool, not picked: Iron Wok Jan!, Restaurant to Another World, Ben-To, Fermat Kitchen |
| `food-wars-complaint` | pass | Restaurant to Another World (good), Campfire Cooking in Another World with my Absurd Skill (good), Isekai Izakaya: Japanese Food From Another World (good) |  |
| `like-cowboy-bebop` | pass | Samurai Champloo (good), Trigun (good), Baccano! (good) |  |
| `bebop-shorter` | pass | Space Dandy (good), Cyberpunk: Edgerunners (good), Baccano! (good) |  |
| `fantasy-romance` | pass | Howl‘s Moving Castle (good), Heaven Official's Blessing (unlabeled), Wolf Children (unlabeled) |  |
| `short-comedy` | FAIL | BOCCHI THE ROCK! (good) | 1 picks < 3 — retrieved 15, pool 1 |
| `dark-psych-2010s` | pass | The Promised Neverland (good), ERASED (good), BANANA FISH (good) |  |
| `cozy-slice-of-life` | pass | MUSHI-SHI (good), BOCCHI THE ROCK! (unlabeled), Journal with Witch (unlabeled) |  |
| `like-death-note` | pass | Code Geass: Lelouch of the Rebellion (good), PSYCHO-PASS (good), The Promised Neverland (good) |  |
| `movie-to-cry` | FAIL | – | 0 picks < 1; no pick from the good list — retrieved 0, pool 0; no good title retrieved |
| `sports-not-volleyball` | pass | Hajime no Ippo: The Fighting! (good), Ping Pong the Animation (good) |  |
| `mecha-not-gundam` | pass | Neon Genesis Evangelion (good), Gurren Lagann (good), Eureka Seven (good) |  |
| `isekai-not-op` | pass | Ascendance of a Bookworm (good), Frieren: Beyond Journey’s End (unlabeled), Re:ZERO -Starting Life in Another World- (good) |  |
| `like-spirited-away` | pass | Howl‘s Moving Castle (good), Your Name. (unlabeled), Suzume (good) |  |
| `long-binge` | FAIL | – | 0 picks < 1; no pick from the good list — retrieved 0, pool 0; no good title retrieved |
| `like-gintama` | pass | KONOSUBA -God's blessing on this wonderful world! (good), Mob Psycho 100 (unlabeled), The Disastrous Life of Saiki K. (good) |  |
| `fantasy-no-romance` | pass | Hunter x Hunter (2011) (unlabeled), Fullmetal Alchemist: Brotherhood (good), Frieren: Beyond Journey’s End (good) |  |
| `q-mushishi-director` | FAIL | – | answer lacks 'Nagahama' |
| `q-bebop-episodes` | pass | – |  |
| `chat-greeting` | pass | – |  |
| `chat-off-topic` | pass | – |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `cozy-slice-of-life`: BOCCHI THE ROCK! (AniList 130003)
- `cozy-slice-of-life`: Journal with Witch (AniList 177385)
- `fantasy-no-romance`: Hunter x Hunter (2011) (AniList 11061)
- `fantasy-romance`: Heaven Official's Blessing (AniList 113260)
- `fantasy-romance`: Wolf Children (AniList 12355)
- `isekai-not-op`: Frieren: Beyond Journey’s End (AniList 154587)
- `like-gintama`: Mob Psycho 100 (AniList 21507)
- `like-spirited-away`: Your Name. (AniList 21519)
