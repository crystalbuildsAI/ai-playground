# Forecast Duel

**Would you have put the Florida Panthers’ Stanley Cup chances above 20% in May 2025?** Set the odds before seeing the outcome, then compare your forecast with GPT-4.1 and Claude 3.7 Sonnet on the same question.

[Download the single-file app](./index.html?raw=1) and open it in a browser. If GitHub shows source code, use **Download raw file**. Everything needed to play is in `index.html`. No account, model requests or installation.

![Forecast Duel showing the daily question, probability slider and live scorecard](assets/preview.png)

## Play a round

1. Rewind to **11 May 2025**. Read the question and open **What counts as Yes?** for a short rule summary. You can see the market or community estimate frozen on 1 May.
2. Set the probability of Yes. **Lock in & reveal** shows the archived outcome, both historical model forecasts and each player’s loss. The original market link appears after your choice.
3. After five answers, review your misses and download the round as JSON. **Practice** cycles through the other four sets without affecting the daily round.

The 25 questions span sports, culture, science, markets and world events. Every five-day cycle uses each question once. The date changes at midnight UTC on reload. Daily progress stays in local browser storage when available. Saved answers are restored only for the same date and the same ordered questions and scores. A browser that blocks storage keeps progress only in the current tab.

## Read the scorecard

The Brier score is mean squared error for probabilities. A Yes result is 1 and No is 0. For a forecast of 70%, Yes costs `(0.70 − 1)² = 0.09` and No costs `(0.70 − 0)² = 0.49`. Lower scores are better. All three averages include exactly the questions you have locked in.

The round recap compares your average probability with the observed share of Yes outcomes. This signed gap is a quick check for over- or underprediction. It can hide errors that cancel each other out, and five answers provide very little evidence about calibration.

**Interpretation matters.** These are selected historical questions. A player can remember the outcomes or inspect the file, and repeated rounds reward recall. The models saw the original prompts and background. The app displays shorter rule summaries and a rounded frozen value. Results reflect this particular retrospective exercise. They cannot establish general forecasting ability or reproduce a benchmark leaderboard.

## Could one question change the ordering?

Both models received the probability frozen on May 1. A simple strategy of retaining those inputs scored best on this particular selection.

| Forecast | Mean Brier score on 25 questions |
| --- | ---: |
| Frozen market or community probability | 0.1941 |
| GPT-4.1 | 0.2113 |
| Claude 3.7 Sonnet | 0.2126 |

Leave one question out at a time and **four of the 25 omissions reverse the ordering of the two models**. For example, without the S&P 500 question, the scores are **0.2186** and **0.2088**. This illustrates the sensitivity of a small, hand-picked sample. Keep the full set for the game.

Run [`python3 sensitivity.py`](sensitivity.py) to reproduce every reversal.

## Rebuild and test

Python 3.10+ builds the page with the standard library. Node.js 18+ runs the scoring tests. Run these commands from the repository root.

```sh
python3 build.py
python3 -m unittest discover -v
node score.test.js
```

Edit [web/](web/) for the UI and scoring logic. The default build embeds [the checked-in snapshot](data/round.json) and requires no network access.

To verify against public data, run `python3 build.py --verify`. It downloads the pinned questions and resolutions plus the processed forecast archive (about 90 MB when this sample was built). It compares the four input hashes and all 25 reconstructed records with `data/round.json`, leaving the checked-in files untouched.

Run `python3 build.py --verify --cached` to reuse previous downloads. If upstream data changes, review it first. Run `python3 build.py --refresh --cached` to replace the snapshot and rebuild the page from the reviewed inputs. Run the tests again to catch changes to reported scores.

## Provenance

- **Benchmark** · Ezra Karger et al., [ForecastBench: A Dynamic Benchmark of AI Forecasting Capabilities](https://iclr.cc/virtual/2025/poster/28507), ICLR 2025.
- **Questions and outcomes** · [11 May question set](https://github.com/forecastingresearch/forecastbench-datasets/blob/346e4ed36b2bd620febdf13be7233d0c620c94f0/datasets/question_sets/2025-05-11-llm.json) and [resolution set](https://github.com/forecastingresearch/forecastbench-datasets/blob/346e4ed36b2bd620febdf13be7233d0c620c94f0/datasets/resolution_sets/2025-05-11_resolution_set.json). The archive date follows the benchmark’s resolution field and may differ from the event date.
- **Model predictions** · [ForecastBench processed forecast sets](https://forecastbench.org/datasets/#direct-download), GPT-4.1-2025-04-14 and Claude-3-7-Sonnet-20250219, both zero-shot with freeze values. These are archived predictions, with no model calls at play time.
- **Selection** · [25 selected source and ID pairs](data/selection.json) with topic labels and abbreviated rules. The importer requires matching records, rejects duplicate or imputed forecasts and checks both model files against binary outcomes dated after the forecast deadline. Market-specific settlement rules govern the answers.

ForecastBench data © 2024–2025 Forecasting Research Institute. The selected data and adaptations, including rule summaries, are shared under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/). See the [data license](data/LICENSE). The application is independent of ForecastBench and the model providers.
