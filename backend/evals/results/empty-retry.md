# Eval: empty-retry

Models: understand `gpt-4o-mini`, rank `gpt-6.2-sol`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 12 cases, 32 picks, 0 errors.

| Metric | Value |
|---|---|
| Cases passed | 100% |
| Recommend cases with a good pick | 100% |
| Picks on the good list | 78% |
| Picks on the bad list | 0% |
| Picks breaking a constraint | 0% |
| Picks not yet labelled | 22% |
| Recommend cases with no picks | 0% |
| Mode correct | 100% |
| Median latency (s) | 12.465 |
| p90 latency (s) | 34.7 |
| Mean tokens per request | 3827 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `short-comedy` | 3/3 |
| `sports-not-volleyball` | 3/3 |
| `isekai-not-op` | 3/3 |
| `fantasy-no-romance` | 3/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `short-comedy #1` | pass | KONOSUBA -God's blessing on this wonderful world! (good), HINAMATSURI (good), Kaguya-sama: Love is War (good) |  |
| `sports-not-volleyball #1` | pass | Ping Pong the Animation (good), Kuroko's Basketball (good), Hajime no Ippo: The Fighting! (good) |  |
| `isekai-not-op #1` | pass | Handyman Saitou in Another World (unlabeled), Ascendance of a Bookworm (good), Re:ZERO -Starting Life in Another World- (good) |  |
| `fantasy-no-romance #1` | pass | Made in Abyss (good), Re:CREATORS (unlabeled) |  |
| `short-comedy #2` | pass | KONOSUBA -God's blessing on this wonderful world! (good), Monthly Girls' Nozaki-kun (good), BOCCHI THE ROCK! (good) |  |
| `sports-not-volleyball #2` | pass | Run with the Wind (good), Hajime no Ippo: The Fighting! (good), Ping Pong the Animation (good) |  |
| `isekai-not-op #2` | pass | Re:ZERO -Starting Life in Another World- (good), KONOSUBA -God's blessing on this wonderful world! (good) |  |
| `fantasy-no-romance #2` | pass | Re:CREATORS (unlabeled), Made in Abyss (good) |  |
| `short-comedy #3` | pass | HINAMATSURI (good), BOCCHI THE ROCK! (good), Cautious Hero: The Hero Is Overpowered but Overly Cautious (unlabeled) |  |
| `sports-not-volleyball #3` | pass | Run with the Wind (good), THE FIRST SLAM DUNK (unlabeled), Ping Pong the Animation (good) |  |
| `isekai-not-op #3` | pass | Re:ZERO -Starting Life in Another World- (good), Ascendance of a Bookworm (good), Spirited Away (unlabeled) |  |
| `fantasy-no-romance #3` | pass | Made in Abyss (good), Re:CREATORS (unlabeled) |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `fantasy-no-romance`: Re:CREATORS (AniList 97980)
- `isekai-not-op`: Handyman Saitou in Another World (AniList 144092)
- `isekai-not-op`: Spirited Away (AniList 199)
- `short-comedy`: Cautious Hero: The Hero Is Overpowered but Overly Cautious (AniList 105156)
- `sports-not-volleyball`: THE FIRST SLAM DUNK (AniList 128207)
