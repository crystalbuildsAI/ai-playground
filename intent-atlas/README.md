# Intent Atlas

**Which forecasting projects are worth a closer look this week?** Intent Atlas pulls project activity from GitHub and Hugging Face, pairs it with reviewed technical evidence and turns each finding into one question to investigate.

[Download the standalone viewer](index.html?raw=1) · [Browse the snapshot](snapshot.json) · [Review GitHub sources](github.json) · [Review Hugging Face sources](huggingface.json)

On GitHub, open `index.html`, choose **Download raw file**, then open the saved file in a browser. Search, filters, bookmarks and CSV export work offline. Only source links need a connection.

![Intent Atlas project list and evidence panel](assets/preview.png)

## A finding worth acting on

The **15 December 2026** snapshot covers 14 projects, seven on each platform. Eleven examples document a relevant time reference, five describe a recurring workflow and ten have a recent update. Three meet all checks.

| Project | Verified public evidence | Investigation |
| --- | --- | --- |
| [FutureX](https://huggingface.co/datasets/futurex-ai/Futurex-Past/blob/16f09b651a4135922a739f8abc0188f62d337a39/README.md) | Its weekly archive excludes some questions when the outcomes cannot be verified. | Compare one live round with the archive. Separate missing outcomes from missing evidence at forecast time. |
| [OpenThomas](https://huggingface.co/datasets/openthomas/weather-forecasts/blob/1020081317963284c510c649c011073491126c1f/README.md) | The project describes daily commits preserving the forecasts available to the weather desk. | Try to reconstruct one historical forecast from the saved inputs. Stop if existing commits already suffice. |
| [Exa Python SDK](https://github.com/exa-labs/exa-py/blob/7c082f1ef5c0d875d66dea7955ce7f94712ac730/README.md) | Documentation includes recurring monitoring and a backtest for a past week. | Compare historical search with a saved monitor run. Check which results disappear when pages change. |

**Start with FutureX for an investigation of language model forecasting.** The weekly cadence gives a repeatable comparison. A missing resolution could reflect an inherently ambiguous question, which better retrieval would not fix. Quantify that distinction before suggesting a partnership.

The directory tracks technical overlap. A project may be a peer, a potential integration or a source of public methods. Its presence establishes no purchasing intent, budget or relationship. No outreach has been sent.

## Use the directory

1. Select **All three checks** under evidence to narrow the list. Filter by focus area or platform, or search the questions and evidence text.
2. Open a project to inspect its source and dated revision. Bookmark useful projects and toggle **Shortlist**.
3. **Export CSV** downloads the visible rows, including sources and questions. Clear other filters first to export the entire shortlist. Bookmarks use local browser storage when available. Save a CSV to keep a portable copy.

## Reproduce or extend

Python 3.9+ with the standard library is sufficient. Run from the project directory.

```sh
# Offline
python3 atlas.py build
python3 -m unittest discover -v

# Online, without account credentials
python3 atlas.py refresh
python3 atlas.py discover "forecastbench" --limit 20 > candidates.csv
```

- **Build** combines the two review registries and `snapshot.json` with `viewer.html`. The checked-in viewer is reproducible from those files.
- **Refresh** reads the latest default branch entry from each public GitHub Atom feed and the dataset revision from each Hugging Face API endpoint. All sources must return valid metadata before the saved snapshot is replaced. It never downloads the underlying datasets.
- **Discover** queries the [Hugging Face Hub API](https://huggingface.co/docs/hub/api), ordered by last modification, for up to 100 matching datasets. It omits disabled, private and already reviewed dataset IDs. The limit applies before filtering. Review each candidate manually, including possible duplicates across platforms. Copy the structure of an existing registry entry, cite an HTTPS source, then refresh. GitHub repositories can be added directly to `github.json`.

## Compare two snapshots

Keep each week's snapshot if you want to see what changed. The comparison runs offline and writes one CSV row per changed project. It also works with snapshots from different project lists.

```sh
# Keep a copy before updating. Choose an unused destination each week.
cp snapshot.json snapshot-week-1.json
python3 atlas.py refresh && python3 atlas.py compare snapshot-week-1.json snapshot.json > changes.csv
```

Pass the earlier file first. Omitting the second file compares against the current local `snapshot.json`. Comparing the same snapshot twice gives a header with no rows. Dates refer to UTC calendar days, so the order of snapshots within one day comes from the argument order.

| Change | What to review |
| --- | --- |
| `revision` | The two saved hashes differ. Follow the evidence URLs to check whether a release changes your research question. Intermediate commits are outside the comparison. |
| `recent` | The 30-day flag changed. A move from true to false can happen solely because time passed. |
| `gated` | Access terms changed. For gated datasets, the evidence URL points to current public metadata. The historical hash stays in the CSV. |
| `timestamp` | The same revision has a different activity time. Check provider metadata before drawing a conclusion. |
| `added` or `removed` | The project appears in only one inventory. An omission can reflect a change in the review list. |

Multiple changes share one row, separated by a vertical bar. Start with projects that have a new revision and moved into the recent group. Inspect the changed material before following up. Snapshots capture project activity only. They cannot establish budget, commercial interest or the state of earlier editorial reviews.

## Ranking and limits

Each check contributes one point. Ties use the latest UTC activity date, then project name.

| Check | What earns a point |
| --- | --- |
| Time reference | The cited example dates an event, observation, search, or evidence window. A date alone cannot rule out information leakage. |
| Recurring workflow | The example specifies repeated updates, scheduled monitoring or recurring publication. |
| Recent activity | The default branch commit or dataset edit is at most 30 UTC calendar days old at collection. A documentation change also counts. |

The first two checks reflect a review of the linked example. A missing check means the example did not establish it. Refresh updates metadata only. Revisit the evidence when a project changes direction. The sample is curated and does not represent an entire market.

Public metadata and original summaries are included with source links. Upstream code and datasets retain their respective terms. FutureSearch’s BTF-3 open dataset has a public description and gated files. The directory uses its public metadata only.
