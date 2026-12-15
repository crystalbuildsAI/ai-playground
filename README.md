# Forecasting tools

**How would you evaluate a forecasting product before paying for it?** Start with three decisions. Define what counts as a correct forecast, check how much evidence supports a model ranking and choose a pilot that could prove the product useful.

[Download all three tools (.zip)](https://github.com/crystalbuildsAI/ai-playground/archive/refs/heads/forecasting-tools.zip) · [Open the single-file version on GitHub](index.html)

Unzip and open the top-level `index.html` in a browser, or download that file alone using GitHub’s **Download raw file** button. All three tools run offline without accounts or API keys.

| Tool | What to try | Evidence |
| --- | --- | --- |
| [Forecast Duel](forecast-duel/) | Play against two models. Four of 25 single-question omissions flip their ranking. | [25 public ForecastBench records](forecast-duel/data/round.json) |
| [Vintage Gap](vintage-gap/) | Rescore payroll forecasts. In 32 months, revisions changed the answer to “Did payrolls grow?” | [570 comparable months from BLS](vintage-gap/data/payrolls.csv) |
| [Intent Atlas](intent-atlas/) | Inspect the three projects meeting all checks. Export a shortlist and plan a pilot. | [14 dated public revisions](intent-atlas/snapshot.json) |

## 01 · [Forecast Duel](forecast-duel/)

Would you have put the chance of another 5% daily drop in the S&P 500 closer to 19% or 55%? In this historical round, GPT-4.1 and Claude 3.7 Sonnet made those respective predictions. Removing that question reverses their ordering on this small selection. [Run the sensitivity check](forecast-duel/sensitivity.py) after playing.

[![Forecast Duel · Set a probability before revealing the outcome](forecast-duel/assets/preview.png)](forecast-duel/)

## 02 · [Vintage Gap](vintage-gap/)

US payrolls for June 2025 went from **+147,000** to **−13,000** in two revisions. That changes the outcome of a growth forecast. [Follow the three releases](vintage-gap/june-2025.md) or check the other 31 months in which the answer changed.

[![Vintage Gap · Compare the first and third releases](vintage-gap/assets/preview.png)](vintage-gap/)

## 03 · [Intent Atlas](intent-atlas/)

Start with the three projects that meet every research check. Each has a public technical reference, a recurring workflow and recent activity. Pick one, verify its evidence and decide what to ask before proposing a collaboration. These checks establish technical overlap only.

[![Intent Atlas · Examine public sources and shortlist projects](intent-atlas/assets/preview.png)](intent-atlas/)

## Reproduce

Each directory contains a working application, a data snapshot, its source files, refresh instructions and tests. Use Python 3.10+ for builds and Node.js 18+ for the additional scoring tests. The following commands work offline.

```sh
python3 bundle.py
python3 verify.py
```

`bundle.py` rebuilds the standalone applications and the top-level switcher. The switcher uses each app's own browser storage when available. Downloads contain the user's current selections. The source snapshots remain unchanged.

Forecast Duel adapts [ForecastBench data under CC BY-SA 4.0](forecast-duel/data/LICENSE). See [attribution and limitations](forecast-duel/README.md#provenance). The other sources are linked within their respective tools. These projects are independent of the organizations referenced.
