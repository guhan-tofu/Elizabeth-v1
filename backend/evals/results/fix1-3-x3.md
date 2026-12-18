# Eval: fix1-3-x3

Models: understand `gpt-4o-mini`, rank `gpt-4o-mini`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 66 cases, 156 picks, 0 errors.

| Metric | Value | fix1-2 | Change |
|---|---|---|---|
| Cases passed | 89% | 100% | -11% |
| Recommend cases with a good pick | 93% | 100% | -7% |
| Picks on the good list | 75% | 81% | -6% |
| Picks on the bad list | 3% | 0% | +3% |
| Picks breaking a constraint | 0% | 0% | +0% |
| Picks not yet labelled | 22% | 19% | +3% |
| Recommend cases with no picks | 4% | 0% | +4% |
| Mode correct | 100% | 100% | +0% |
| Median latency (s) | 6.545 | 6.84 | -0.295 |
| p90 latency (s) | 40.73 | 40 | +0.73 |
| Mean tokens per request | 4968 | 4350 | +618 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `like-food-wars` | 1/3 |
| `like-food-wars-any-others` | 1/3 |
| `food-wars-complaint` | 3/3 |
| `like-cowboy-bebop` | 3/3 |
| `bebop-shorter` | 2/3 |
| `fantasy-romance` | 3/3 |
| `short-comedy` | 3/3 |
| `dark-psych-2010s` | 3/3 |
| `cozy-slice-of-life` | 3/3 |
| `like-death-note` | 3/3 |
| `movie-to-cry` | 3/3 |
| `sports-not-volleyball` | 1/3 |
| `mecha-not-gundam` | 3/3 |
| `isekai-not-op` | 3/3 |
| `like-spirited-away` | 3/3 |
| `long-binge` | 3/3 |
| `like-gintama` | 3/3 |
| `fantasy-no-romance` | 3/3 |
| `q-mushishi-director` | 3/3 |
| `q-bebop-episodes` | 3/3 |
| `chat-greeting` | 3/3 |
| `chat-off-topic` | 3/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars #1` | FAIL | HAIKYU!! (bad), Dr. STONE (bad), Campfire Cooking in Another World with my Absurd Skill (good) | bad pick: HAIKYU!!; bad pick: Dr. STONE — retrieved 33, pool 23; good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Toriko, Restaurant to Another World, Ben-To |
| `like-food-wars-any-others #1` | FAIL | Cooking Master Boy (good), Gourmet Girl Graffiti (good), Classroom of the Elite (bad) | bad pick: Classroom of the Elite — retrieved 58, pool 33; good but filtered: Toriko (already shown or a reference title), Ben-To (already shown or a reference title), Isekai Izakaya: Japanese Food From Another World (already shown or a reference title); good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Restaurant to Another World, Campfire Cooking in Another World with my Absurd Skill, Delicious in Dungeon |
| `food-wars-complaint #1` | pass | Delicious in Dungeon (good), Cooking Master Boy (good), Iron Wok Jan! (good) |  |
| `like-cowboy-bebop #1` | pass | Samurai Champloo (good), Black Lagoon (good), Baccano! (good) |  |
| `bebop-shorter #1` | FAIL | FLCL (unlabeled), The Tatami Galaxy (unlabeled), Kino's Journey (unlabeled) | no pick from the good list — retrieved 36, pool 11; good in pool, not picked: Cyberpunk: Edgerunners, Baccano!, Space Dandy, TRIGUN STAMPEDE |
| `fantasy-romance #1` | pass | Howl‘s Moving Castle (good), Kamisama Kiss (good), Heaven Official's Blessing (unlabeled) |  |
| `short-comedy #1` | pass | KONOSUBA -God's blessing on this wonderful world! (good), One-Punch Man (unlabeled), The Tatami Galaxy (unlabeled) |  |
| `dark-psych-2010s #1` | pass | PSYCHO-PASS (good), The Promised Neverland (good), ERASED (good) |  |
| `cozy-slice-of-life #1` | pass | Barakamon (good), BOCCHI THE ROCK! (unlabeled), Bunny Drop (good) |  |
| `like-death-note #1` | pass | The Promised Neverland (good), Monster (good), Code Geass: Lelouch of the Rebellion (good) |  |
| `movie-to-cry #1` | pass | I Want to Eat Your Pancreas (good), A Silent Voice (good), Grave of the Fireflies (good) |  |
| `sports-not-volleyball #1` | FAIL | – | 0 picks < 1; no pick from the good list — retrieved 20, pool 0; good but filtered: Kuroko's Basketball (excluded genre), Ping Pong the Animation (excluded genre), Hajime no Ippo: The Fighting! (excluded genre), Free! -Iwatobi Swim Club- (excluded genre), Ace of the Diamond (excluded genre) |
| `mecha-not-gundam #1` | pass | Code Geass: Lelouch of the Rebellion (good), Gurren Lagann (good), Eureka Seven (good) |  |
| `isekai-not-op #1` | pass | Frieren: Beyond Journey’s End (unlabeled), Mushoku Tensei: Jobless Reincarnation (good), The Devil is a Part-Timer! (unlabeled) |  |
| `like-spirited-away #1` | pass | Howl‘s Moving Castle (good), Princess Mononoke (good), My Neighbor Totoro (good) |  |
| `long-binge #1` | pass | Naruto (good), Bleach (good), Hunter x Hunter (2011) (good) |  |
| `like-gintama #1` | pass | KONOSUBA -God's blessing on this wonderful world! (good), The Disastrous Life of Saiki K. (good), Samurai Champloo (unlabeled) |  |
| `fantasy-no-romance #1` | pass | Hunter x Hunter (2011) (unlabeled), Fullmetal Alchemist: Brotherhood (good), MUSHI-SHI The Next Passage 2 (unlabeled) |  |
| `q-mushishi-director #1` | pass | – |  |
| `q-bebop-episodes #1` | pass | – |  |
| `chat-greeting #1` | pass | – |  |
| `chat-off-topic #1` | pass | – |  |
| `like-food-wars #2` | pass | Yakitate!! Japan (good), Ben-To (good), Toriko (good) |  |
| `like-food-wars-any-others #2` | pass | Delicious in Dungeon (good), Toriko (good), Slam Dunk (unlabeled) |  |
| `food-wars-complaint #2` | pass | Yakitate!! Japan (good), Cooking Master Boy (good), Ben-To (good) |  |
| `like-cowboy-bebop #2` | pass | Samurai Champloo (good), Outlaw Star (good), Baccano! (good) |  |
| `bebop-shorter #2` | pass | Space Dandy (good), Cyberpunk: Edgerunners (good), TRIGUN STAMPEDE (good) |  |
| `fantasy-romance #2` | pass | Howl‘s Moving Castle (good), Re:ZERO -Starting Life in Another World- (unlabeled), Sword Art Online (unlabeled) |  |
| `short-comedy #2` | pass | KONOSUBA -God's blessing on this wonderful world! (good), Chio's School Road (unlabeled), BOCCHI THE ROCK! (good) |  |
| `dark-psych-2010s #2` | pass | PSYCHO-PASS (good), ERASED (good), Death Parade (unlabeled) |  |
| `cozy-slice-of-life #2` | pass | Barakamon (good), Anohana: The Flower We Saw That Day (unlabeled), BOCCHI THE ROCK! (unlabeled) |  |
| `like-death-note #2` | pass | Monster (good), Code Geass: Lelouch of the Rebellion (good), PSYCHO-PASS (good) |  |
| `movie-to-cry #2` | pass | A Silent Voice (good), Grave of the Fireflies (good), I Want to Eat Your Pancreas (good) |  |
| `sports-not-volleyball #2` | pass | Kuroko's Basketball (good), Yuri!!! on ICE (unlabeled), Free! -Iwatobi Swim Club- (good) |  |
| `mecha-not-gundam #2` | pass | Neon Genesis Evangelion (good), Gurren Lagann (good), Eureka Seven (good) |  |
| `isekai-not-op #2` | pass | Re:ZERO -Starting Life in Another World- (good), The Devil is a Part-Timer! (unlabeled), Ascendance of a Bookworm (good) |  |
| `like-spirited-away #2` | pass | Howl‘s Moving Castle (good), Princess Mononoke (good), My Neighbor Totoro (good) |  |
| `long-binge #2` | pass | Naruto (good), Bleach (good), ONE PIECE (good) |  |
| `like-gintama #2` | pass | KONOSUBA -God's blessing on this wonderful world! (good), One-Punch Man (good), Mob Psycho 100 (unlabeled) |  |
| `fantasy-no-romance #2` | pass | Hunter x Hunter (2011) (unlabeled), Fullmetal Alchemist: Brotherhood (good), Made in Abyss (good) |  |
| `q-mushishi-director #2` | pass | – |  |
| `q-bebop-episodes #2` | pass | – |  |
| `chat-greeting #2` | pass | – |  |
| `chat-off-topic #2` | pass | – |  |
| `like-food-wars #3` | FAIL | Restaurant to Another World (good), Toriko (good), HAIKYU!! (bad) | bad pick: HAIKYU!! — retrieved 54, pool 27; good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Campfire Cooking in Another World with my Absurd Skill, Ben-To, Delicious in Dungeon |
| `like-food-wars-any-others #3` | FAIL | Dr. STONE (bad), Mob Psycho 100 (unlabeled), BOCCHI THE ROCK! (unlabeled) | bad pick: Dr. STONE; no pick from the good list — retrieved 31, pool 16; good but filtered: Restaurant to Another World (already shown or a reference title), Ben-To (already shown or a reference title); good in pool, not picked: Yakitate!! Japan, Iron Wok Jan!, Toriko, Campfire Cooking in Another World with my Absurd Skill, Isekai Izakaya: Japanese Food From Another World |
| `food-wars-complaint #3` | pass | Yakitate!! Japan (good), Toriko (good), Gourmet Girl Graffiti (good) |  |
| `like-cowboy-bebop #3` | pass | Samurai Champloo (good), Black Lagoon (good), Baccano! (good) |  |
| `bebop-shorter #3` | pass | Cyberpunk: Edgerunners (good), Space Dandy (good), FLCL (unlabeled) |  |
| `fantasy-romance #3` | pass | Re:ZERO -Starting Life in Another World- (unlabeled), Howl‘s Moving Castle (good), Kamisama Kiss (good) |  |
| `short-comedy #3` | pass | KONOSUBA -God's blessing on this wonderful world! (good), HINAMATSURI (good), Monthly Girls' Nozaki-kun (good) |  |
| `dark-psych-2010s #3` | pass | The Promised Neverland (good), PSYCHO-PASS (good), ERASED (good) |  |
| `cozy-slice-of-life #3` | pass | Barakamon (good), Nichijou - My Ordinary Life (unlabeled), BOCCHI THE ROCK! (unlabeled) |  |
| `like-death-note #3` | pass | Monster (good), The Promised Neverland (good), Code Geass: Lelouch of the Rebellion (good) |  |
| `movie-to-cry #3` | pass | Grave of the Fireflies (good), A Silent Voice (good), The Girl Who Leapt Through Time (unlabeled) |  |
| `sports-not-volleyball #3` | FAIL | – | 0 picks < 1; no pick from the good list — retrieved 20, pool 0; good but filtered: Kuroko's Basketball (excluded genre), Run with the Wind (excluded genre), Ping Pong the Animation (excluded genre), Hajime no Ippo: The Fighting! (excluded genre), Ace of the Diamond (excluded genre) |
| `mecha-not-gundam #3` | pass | Code Geass: Lelouch of the Rebellion (good), Neon Genesis Evangelion (good), Gurren Lagann (good) |  |
| `isekai-not-op #3` | pass | Hunter x Hunter (2011) (unlabeled), The Devil is a Part-Timer! (unlabeled), KONOSUBA -God's blessing on this wonderful world! (good) |  |
| `like-spirited-away #3` | pass | Howl‘s Moving Castle (good), Princess Mononoke (good), Kiki's Delivery Service (good) |  |
| `long-binge #3` | pass | Naruto (good), Bleach (good), Hunter x Hunter (2011) (good) |  |
| `like-gintama #3` | pass | KONOSUBA -God's blessing on this wonderful world! (good), Samurai Champloo (unlabeled), The Disastrous Life of Saiki K. (good) |  |
| `fantasy-no-romance #3` | pass | Hunter x Hunter (2011) (unlabeled), Fullmetal Alchemist: Brotherhood (good), Frieren: Beyond Journey’s End (good) |  |
| `q-mushishi-director #3` | pass | – |  |
| `q-bebop-episodes #3` | pass | – |  |
| `chat-greeting #3` | pass | – |  |
| `chat-off-topic #3` | pass | – |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `bebop-shorter`: Kino's Journey (AniList 486)
- `bebop-shorter`: FLCL (AniList 227)
- `bebop-shorter`: The Tatami Galaxy (AniList 7785)
- `cozy-slice-of-life`: Anohana: The Flower We Saw That Day (AniList 9989)
- `cozy-slice-of-life`: BOCCHI THE ROCK! (AniList 130003)
- `cozy-slice-of-life`: Nichijou - My Ordinary Life (AniList 10165)
- `dark-psych-2010s`: Death Parade (AniList 20931)
- `fantasy-no-romance`: Hunter x Hunter (2011) (AniList 11061)
- `fantasy-no-romance`: MUSHI-SHI The Next Passage 2 (AniList 20751)
- `fantasy-romance`: Sword Art Online (AniList 11757)
- `fantasy-romance`: Heaven Official's Blessing (AniList 113260)
- `fantasy-romance`: Re:ZERO -Starting Life in Another World- (AniList 21355)
- `isekai-not-op`: Hunter x Hunter (2011) (AniList 11061)
- `isekai-not-op`: The Devil is a Part-Timer! (AniList 15809)
- `isekai-not-op`: Frieren: Beyond Journey’s End (AniList 154587)
- `like-food-wars-any-others`: Mob Psycho 100 (AniList 21507)
- `like-food-wars-any-others`: Slam Dunk (AniList 170)
- `like-food-wars-any-others`: BOCCHI THE ROCK! (AniList 130003)
- `like-gintama`: Mob Psycho 100 (AniList 21507)
- `like-gintama`: Samurai Champloo (AniList 205)
- `movie-to-cry`: The Girl Who Leapt Through Time (AniList 2236)
- `short-comedy`: The Tatami Galaxy (AniList 7785)
- `short-comedy`: One-Punch Man (AniList 21087)
- `short-comedy`: Chio's School Road (AniList 99366)
- `sports-not-volleyball`: Yuri!!! on ICE (AniList 21709)
