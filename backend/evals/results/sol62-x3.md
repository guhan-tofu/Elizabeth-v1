# Eval: sol62-x3

Models: understand `gpt-4o-mini`, rank `gpt-6.2-sol`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 66 cases, 153 picks, 0 errors.

| Metric | Value | fix1-3-x3 | Change |
|---|---|---|---|
| Cases passed | 96% | 89% | +6% |
| Recommend cases with a good pick | 96% | 93% | +4% |
| Picks on the good list | 86% | 75% | +11% |
| Picks on the bad list | 0% | 3% | -3% |
| Picks breaking a constraint | 0% | 0% | +0% |
| Picks not yet labelled | 14% | 22% | -8% |
| Recommend cases with no picks | 2% | 4% | -2% |
| Mode correct | 100% | 100% | +0% |
| Median latency (s) | 9.96 | 6.545 | +3.415 |
| p90 latency (s) | 32.66 | 40.73 | -8.07 |
| Mean tokens per request | 4768 | 4968 | -200 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `like-food-wars` | 3/3 |
| `like-food-wars-any-others` | 3/3 |
| `food-wars-complaint` | 3/3 |
| `like-cowboy-bebop` | 3/3 |
| `bebop-shorter` | 3/3 |
| `fantasy-romance` | 3/3 |
| `short-comedy` | 3/3 |
| `dark-psych-2010s` | 3/3 |
| `cozy-slice-of-life` | 3/3 |
| `like-death-note` | 3/3 |
| `movie-to-cry` | 3/3 |
| `sports-not-volleyball` | 2/3 |
| `mecha-not-gundam` | 3/3 |
| `isekai-not-op` | 3/3 |
| `like-spirited-away` | 3/3 |
| `long-binge` | 3/3 |
| `like-gintama` | 3/3 |
| `fantasy-no-romance` | 2/3 |
| `q-mushishi-director` | 2/3 |
| `q-bebop-episodes` | 3/3 |
| `chat-greeting` | 3/3 |
| `chat-off-topic` | 3/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `like-food-wars #1` | pass | Yakitate!! Japan (good), Cooking Master Boy (good), Iron Wok Jan! (good) |  |
| `like-food-wars-any-others #1` | pass | Cooking Master Boy (good), Fermat Kitchen (good), Delicious in Dungeon (good) |  |
| `food-wars-complaint #1` | pass | Fermat Kitchen (good), Gourmet Girl Graffiti (good), Campfire Cooking in Another World with my Absurd Skill (good) |  |
| `like-cowboy-bebop #1` | pass | Samurai Champloo (good), Trigun (good), Space Dandy (good) |  |
| `bebop-shorter #1` | pass | TRIGUN STAMPEDE (good), Cyberpunk: Edgerunners (good), Black Lagoon (unlabeled) |  |
| `fantasy-romance #1` | pass | Howl‘s Moving Castle (good), Heaven Official's Blessing (unlabeled), Re:ZERO -Starting Life in Another World- (unlabeled) |  |
| `short-comedy #1` | pass | KONOSUBA -God's blessing on this wonderful world! (good), One-Punch Man (unlabeled), BOCCHI THE ROCK! (good) |  |
| `dark-psych-2010s #1` | pass | PSYCHO-PASS (good), The Promised Neverland (good), Terror in Resonance (good) |  |
| `cozy-slice-of-life #1` | pass | Laid-Back Camp (good), Barakamon (good), My Roommate is a Cat (unlabeled) |  |
| `like-death-note #1` | pass | Moriarty the Patriot (good), Monster (good), Terror in Resonance (good) |  |
| `movie-to-cry #1` | pass | Grave of the Fireflies (good), A Silent Voice (good), When Marnie Was There (unlabeled) |  |
| `sports-not-volleyball #1` | FAIL | THE FIRST SLAM DUNK (unlabeled) | no pick from the good list — retrieved 21, pool 1; good but filtered: Kuroko's Basketball (excluded genre), Run with the Wind (excluded genre), Ping Pong the Animation (excluded genre), Hajime no Ippo: The Fighting! (excluded genre), Free! -Iwatobi Swim Club- (excluded genre) |
| `mecha-not-gundam #1` | pass | Gurren Lagann (good), Neon Genesis Evangelion (good), Code Geass: Lelouch of the Rebellion (good) |  |
| `isekai-not-op #1` | pass | Re:ZERO -Starting Life in Another World- (good), KONOSUBA -God's blessing on this wonderful world! (good) |  |
| `like-spirited-away #1` | pass | Howl‘s Moving Castle (good), My Neighbor Totoro (good), Into the Forest of Fireflies' Light (good) |  |
| `long-binge #1` | pass | Hunter x Hunter (2011) (good), Bleach (good), Naruto (good) |  |
| `like-gintama #1` | pass | SKET Dance (good), The Disastrous Life of Saiki K. (good), Samurai Champloo (unlabeled) |  |
| `fantasy-no-romance #1` | pass | Made in Abyss (good) |  |
| `q-mushishi-director #1` | FAIL | – | answer lacks 'Nagahama' |
| `q-bebop-episodes #1` | pass | – |  |
| `chat-greeting #1` | pass | – |  |
| `chat-off-topic #1` | pass | – |  |
| `like-food-wars #2` | pass | Yakitate!! Japan (good), Iron Wok Jan! (good), Ben-To (good) |  |
| `like-food-wars-any-others #2` | pass | Cooking Master Boy (good), Fermat Kitchen (good), Delicious in Dungeon (good) |  |
| `food-wars-complaint #2` | pass | Fermat Kitchen (good), Campfire Cooking in Another World with my Absurd Skill (good), Restaurant to Another World (good) |  |
| `like-cowboy-bebop #2` | pass | Samurai Champloo (good), Trigun (good), Outlaw Star (good) |  |
| `bebop-shorter #2` | pass | TRIGUN STAMPEDE (good), Cyberpunk: Edgerunners (good), Black Lagoon (unlabeled) |  |
| `fantasy-romance #2` | pass | Kamisama Kiss (good), Howl‘s Moving Castle (good), The World is Still Beautiful (unlabeled) |  |
| `short-comedy #2` | pass | KONOSUBA -God's blessing on this wonderful world! (good), Daily Lives of High School Boys (good), Haven't You Heard? I'm Sakamoto (unlabeled) |  |
| `dark-psych-2010s #2` | pass | PSYCHO-PASS (good), Another (good), ERASED (good) |  |
| `cozy-slice-of-life #2` | pass | Barakamon (good), Bunny Drop (good), ARIA The ORIGINATION (unlabeled) |  |
| `like-death-note #2` | pass | Moriarty the Patriot (good), Code Geass: Lelouch of the Rebellion (good), Monster (good) |  |
| `movie-to-cry #2` | pass | Grave of the Fireflies (good), A Silent Voice (good), Wolf Children (good) |  |
| `sports-not-volleyball #2` | pass | Run with the Wind (good), Ping Pong the Animation (good), Kuroko's Basketball (good) |  |
| `mecha-not-gundam #2` | pass | Gurren Lagann (good), 86 EIGHTY-SIX (good), Neon Genesis Evangelion (good) |  |
| `isekai-not-op #2` | pass | Re:ZERO -Starting Life in Another World- (good), KONOSUBA -God's blessing on this wonderful world! (good), Spirited Away (unlabeled) |  |
| `like-spirited-away #2` | pass | Howl‘s Moving Castle (good), Suzume (good), My Neighbor Totoro (good) |  |
| `long-binge #2` | pass | Bleach (good), Naruto (good), Hunter x Hunter (2011) (good) |  |
| `like-gintama #2` | pass | SKET Dance (good), Samurai Champloo (unlabeled), The Disastrous Life of Saiki K. (good) |  |
| `fantasy-no-romance #2` | FAIL | – | 0 picks < 1; no pick from the good list — retrieved 21, pool 10; good in pool, not picked: Frieren: Beyond Journey's End, Fullmetal Alchemist: Brotherhood, Magi: The Labyrinth of Magic |
| `q-mushishi-director #2` | pass | – |  |
| `q-bebop-episodes #2` | pass | – |  |
| `chat-greeting #2` | pass | – |  |
| `chat-off-topic #2` | pass | – |  |
| `like-food-wars #3` | pass | Yakitate!! Japan (good), Iron Wok Jan! (good), Ben-To (good) |  |
| `like-food-wars-any-others #3` | pass | Fermat Kitchen (good), Toriko (good), Delicious in Dungeon (good) |  |
| `food-wars-complaint #3` | pass | Fermat Kitchen (good), Gourmet Girl Graffiti (good), Campfire Cooking in Another World with my Absurd Skill (good) |  |
| `like-cowboy-bebop #3` | pass | Outlaw Star (good), Trigun (good), Space Dandy (good) |  |
| `bebop-shorter #3` | pass | TRIGUN STAMPEDE (good), Black Lagoon (unlabeled), Cyberpunk: Edgerunners (good) |  |
| `fantasy-romance #3` | pass | Howl‘s Moving Castle (good), InuYasha (good), Revolutionary Girl Utena (unlabeled) |  |
| `short-comedy #3` | pass | KONOSUBA -God's blessing on this wonderful world! (good), HINAMATSURI (good), One-Punch Man (unlabeled) |  |
| `dark-psych-2010s #3` | pass | PSYCHO-PASS (good), The Promised Neverland (good), ERASED (good) |  |
| `cozy-slice-of-life #3` | pass | Non Non Biyori (good), Barakamon (good), Amanchu! (unlabeled) |  |
| `like-death-note #3` | pass | Code Geass: Lelouch of the Rebellion (good), Monster (good), PSYCHO-PASS (good) |  |
| `movie-to-cry #3` | pass | Grave of the Fireflies (good), A Silent Voice (good), LOOK BACK (good) |  |
| `sports-not-volleyball #3` | pass | Kuroko's Basketball (good), Ace of the Diamond (good), THE FIRST SLAM DUNK (unlabeled) |  |
| `mecha-not-gundam #3` | pass | Gurren Lagann (good), Neon Genesis Evangelion (good), Code Geass: Lelouch of the Rebellion (good) |  |
| `isekai-not-op #3` | pass | Re:ZERO -Starting Life in Another World- (good), KONOSUBA -God's blessing on this wonderful world! (good), Spirited Away (unlabeled) |  |
| `like-spirited-away #3` | pass | Howl‘s Moving Castle (good), My Neighbor Totoro (good), Suzume (good) |  |
| `long-binge #3` | pass | ONE PIECE (good), Hunter x Hunter (2011) (good), Bleach (good) |  |
| `like-gintama #3` | pass | SKET Dance (good), The Disastrous Life of Saiki K. (good), Daily Lives of High School Boys (good) |  |
| `fantasy-no-romance #3` | pass | Saga of Tanya the Evil (unlabeled), Made in Abyss (good) |  |
| `q-mushishi-director #3` | pass | – |  |
| `q-bebop-episodes #3` | pass | – |  |
| `chat-greeting #3` | pass | – |  |
| `chat-off-topic #3` | pass | – |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `bebop-shorter`: Black Lagoon (AniList 889)
- `cozy-slice-of-life`: Amanchu! (AniList 21406)
- `cozy-slice-of-life`: My Roommate is a Cat (AniList 103874)
- `cozy-slice-of-life`: ARIA The ORIGINATION (AniList 3297)
- `fantasy-no-romance`: Saga of Tanya the Evil (AniList 21613)
- `fantasy-romance`: Heaven Official's Blessing (AniList 113260)
- `fantasy-romance`: Re:ZERO -Starting Life in Another World- (AniList 21355)
- `fantasy-romance`: The World is Still Beautiful (AniList 20599)
- `fantasy-romance`: Revolutionary Girl Utena (AniList 440)
- `isekai-not-op`: Spirited Away (AniList 199)
- `like-gintama`: Samurai Champloo (AniList 205)
- `movie-to-cry`: When Marnie Was There (AniList 20555)
- `short-comedy`: Haven't You Heard? I'm Sakamoto (AniList 21595)
- `short-comedy`: One-Punch Man (AniList 21087)
- `sports-not-volleyball`: THE FIRST SLAM DUNK (AniList 128207)
