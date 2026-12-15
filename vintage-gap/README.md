# Vintage Gap

**How often does the scoring rule change the answer to a forecast?** Across 570 months of US payroll data, 32 answers to “Did payrolls grow?” changed between the first and third estimates. Raise the threshold to 200,000 jobs and 70 answers change.

[Download the offline app](index.html?raw=1) · [Read the June 2025 audit](june-2025.md) · [Inspect the data](data/payrolls.csv)

![A calendar of revised US employment estimates and the three June 2025 releases](assets/preview.png)

## Try it in 30 seconds

Open the downloaded `index.html`. Click the June 2025 chart’s source dates. The first announcement reported **+147,000** jobs, the second **+14,000** and the third **−13,000**. A forecast assigning an 80% chance of growth earns a Brier loss of 0.04 against the initial release and 0.64 against the third.

Use the arrow buttons to visit another changed month. Select a different threshold to redraw the full calendar. Go to **Score forecasts** to upload a CSV or test the bundled historical baseline. All calculations run locally.

## What changes?

The snapshot covers January 1979 through September 2026. Each threshold uses exactly the same 570 comparable release pairs. Equality counts as No.

| Event | No → Yes | Yes → No | Changed |
|---|---:|---:|---:|
| Growth above zero | 23 | 9 | 5.61% |
| Over 100,000 jobs | 26 | 19 | 7.89% |
| Over 150,000 jobs | 46 | 20 | 11.58% |
| Over 200,000 jobs | 46 | 24 | 12.28% |

**The effect can go in either direction.** On 532 scoreable months, a rolling frequency baseline for growth scores 0.1647 against first estimates and 0.1611 against thirds. For growth above 200,000 it scores 0.2297 and 0.2507 respectively. Lower is better. Within each question, only the outcome vintage changes.

For a data vendor or forecasting team, specify the reference month, threshold, seasonal adjustment, resolving release and timestamp policy before scoring. Save the actual release seen by the model. Updating a historical series in place can silently rewrite a leaderboard.

## Run the audit

Python 3.9+ and the standard library. No account, server or API key is needed to use the snapshot.

```sh
python3 vintage.py --threshold 200 --baseline
python3 vintage.py --predictions data/example.csv
python3 -m unittest discover
python3 vintage.py --build
```

A forecast file contains one probability per observation month. The following is an illustrative probability for testing the file format.

```csv
month,threshold_k,p
2025-06,0,0.8
```

Use UTF-8 CSV with these three columns in order. Supply an observation month in `YYYY-MM` format, an integer threshold in thousands, and a probability from 0 to 1. Set one threshold per run. The browser offers 0, 100, 150 and 200. The CLI accepts any integer threshold. Fields can be quoted. Duplicate months, unknown months, mismatched thresholds, extra columns and invalid probabilities stop the calculation.

The Brier score averages `(p − outcome)²`. The reported `delta` equals the third-release score minus the first-release score. A positive value means revisions increased the loss. The optional baseline is the fraction of Yes outcomes among the most recent 36 comparable first estimates through month `t−3`, rounded to six decimals. This is a retrospective sensitivity check. The set of comparable months is known in hindsight and the lag approximates release timing.

The test suite checks parsing, revision arithmetic, strict thresholds and the rolling forecast window. When Node.js 18+ is available, it also validates the browser and Python implementations against the same CSV inputs and compares every baseline prediction and both scores at all four thresholds.

## Provenance and edge cases

- [BLS monthly revisions](https://www.bls.gov/web/empsit/cesnaicsrev.htm) · seasonally adjusted changes in total nonfarm payrolls, thousands of jobs. The third estimate is sample-based and may change at annual benchmarking. The [manifest](data/payrolls.json) records the source update date and SHA-256 hashes. The app displays the release stages in order, with a dashed reference at the selected threshold.
- The [BLS methods](https://www.bls.gov/opub/hom/ces/presentation.htm#revisions) and table notes distinguish missing values from zero. March and April 2003 lack valid third-release comparisons during a survey redesign. October 2025 lacks a standard first release. September 2025 retains the first and third observations, with a blank second.
- **A source discrepancy worth checking.** The September 2023 table lists a second-to-third revision of −34,000. The archived [first](https://www.bls.gov/news.release/archives/empsit_10062023.htm), [second](https://www.bls.gov/news.release/archives/empsit_11032023.htm) and [third](https://www.bls.gov/news.release/archives/empsit_12082023.htm) releases show +336,000, +297,000 and +262,000. The last release explicitly says −35,000. The importer uses the published estimates, checks the −74,000 cumulative revision and handles this exact discrepancy.

To refresh from BLS run `python3 vintage.py --refresh --build`. If you saved the source table, run `python3 vintage.py --source path/to/table.html --build`. The importer checks the column layout, month continuity and revision arithmetic before writing data. Historical results and screenshots here refer to the included snapshot.
