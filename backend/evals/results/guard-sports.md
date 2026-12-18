# Eval: guard-sports

Models: understand `gpt-4o-mini`, rank `gpt-4o-mini`, extract `gpt-4o-mini`, Q&A `gpt-4o-mini`. 3 cases, 8 picks, 0 errors.

| Metric | Value |
|---|---|
| Cases passed | 100% |
| Recommend cases with a good pick | 100% |
| Picks on the good list | 62% |
| Picks on the bad list | 0% |
| Picks breaking a constraint | 0% |
| Picks not yet labelled | 38% |
| Recommend cases with no picks | 0% |
| Mode correct | 100% |
| Median latency (s) | 5.98 |
| p90 latency (s) | 6.93 |
| Mean tokens per request | 2894 |

Each case ran 3 times; rates are over all runs.

| Case | Passed |
|---|---|
| `sports-not-volleyball` | 3/3 |

## Cases

| Case | Result | Picks | Why it failed / where good titles went |
|---|---|---|---|
| `sports-not-volleyball #1` | pass | Ace of the Diamond (good), THE FIRST SLAM DUNK (unlabeled) |  |
| `sports-not-volleyball #2` | pass | Kuroko's Basketball (good), Yuri!!! on ICE (unlabeled), Hajime no Ippo: The Fighting! (good) |  |
| `sports-not-volleyball #3` | pass | Kuroko's Basketball (good), Yuri!!! on ICE (unlabeled), Ace of the Diamond (good) |  |

## Picks to label

Add each to the case's `good` or `bad` list in `evals/golden.json`, then run `python -m evals.resolve`.

- `sports-not-volleyball`: Yuri!!! on ICE (AniList 21709)
- `sports-not-volleyball`: THE FIRST SLAM DUNK (AniList 128207)
