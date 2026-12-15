"""Build the offline game. Use --refresh to verify and import public data."""

import argparse
import hashlib
import json
import shutil
import tarfile
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
CACHE = ROOT / ".cache"
ROUND = "2025-05-11"
COMMIT = "346e4ed36b2bd620febdf13be7233d0c620c94f0"
BASE = f"https://raw.githubusercontent.com/forecastingresearch/forecastbench-datasets/{COMMIT}/datasets/"
ARCHIVE = "https://forecastbench.org/assets/data/processed-forecast-sets/processed_forecast_sets.tar.gz"
MODELS = ["OpenAI.gpt-4.1-2025-04-14", "Anthropic.claude-3-7-sonnet-20250219"]
LABELS = ["GPT-4.1-2025-04-14 (zero shot with freeze values)",
          "Claude-3-7-Sonnet-20250219 (zero shot with freeze values)"]
MARKETS = {"polymarket": "polymarket.com", "manifold": "manifold.markets",
           "metaculus": "www.metaculus.com", "infer": "www.randforecastinginitiative.org"}
FILES = [f"{ROUND}/{ROUND}.{m}_zero_shot_with_freeze_values.json" for m in MODELS]
SNAPSHOT = DATA / "round.json"


def download(url, filename, cached):
    path = CACHE / filename
    if cached and path.exists():
        return path
    CACHE.mkdir(exist_ok=True)
    temp = path.with_suffix(".part")
    with urlopen(url, timeout=120) as response, temp.open("wb") as stream:
        shutil.copyfileobj(response, stream)
    temp.replace(path)
    return path


def model_files(path):
    # Read the two members directly. No untrusted archive paths are extracted.
    matches = {}
    with tarfile.open(path, "r|gz") as archive:
        for member in archive:
            relative = member.name.partition("/")[2]
            if relative in FILES and member.isfile():
                matches[relative] = archive.extractfile(member).read()
                if len(matches) == len(FILES):
                    return [matches[name] for name in FILES]
    raise ValueError("Historical models missing from the upstream archive")


def key(row):
    return row["source"], row["id"]


def index(rows, selected):
    lookup = {}
    for row in rows:
        if isinstance(row["id"], str) and key(row) in selected:
            if key(row) in lookup:
                raise ValueError(f"Ambiguous match for {key(row)}")
            lookup[key(row)] = row
    if set(lookup) != selected:
        raise ValueError(f"Missing inputs for {selected - set(lookup)}")
    return lookup


def combine(item, question, outcome, predictions):
    if len(predictions) != len(MODELS) or any(
        key(r) != key(item) for r in (question, outcome, *predictions)
    ):
        raise ValueError(f"Expected both model predictions for {key(item)}")
    resolution = outcome["resolution_date"]
    freeze = question["freeze_datetime"][:10]
    y = outcome["resolved_to"]
    if not (freeze == "2025-05-01" and date.fromisoformat(ROUND) < date.fromisoformat(resolution)
            and outcome["resolved"] is True and y in (0, 1)):
        raise ValueError(f"Invalid resolution for {key(item)}")
    for record in predictions:
        if not (record["resolved"] is True and record["imputed"] is False
                and record["forecast_due_date"][:10] == ROUND
                and record["resolution_date"][:10] == resolution
                and record["resolved_to"] == y and 0 <= record["forecast"] <= 1):
            raise ValueError(f"Disputed, imputed or invalid prediction for {key(item)}")
    url = urlparse(question["url"])
    if (url.scheme != "https" or not url.netloc or
            url.netloc != MARKETS.get(item["source"])):
        raise ValueError("Invalid market or source link")
    market = float(question["freeze_datetime_value"])
    if not 0 <= market <= 1:
        raise ValueError("Invalid frozen market probability")
    return dict(item, title=question["question"], url=question["url"],
                market=market, resolved=resolution,
                result=int(y), forecasts=[r["forecast"] for r in predictions])


def refresh(cached):
    selection = json.loads((DATA / "selection.json").read_text(encoding="utf-8"))
    selected = {key(i) for i in selection}
    if len(selected) != 25 or sorted(Counter(i["topic"] for i in selection).values()) != [5] * 5:
        raise ValueError("Select 25 unique markets in five equal topics")
    sources = [f"question_sets/{ROUND}-llm.json", f"resolution_sets/{ROUND}_resolution_set.json"]
    blobs = [download(BASE + src, src.split("/")[0] + ".json", cached).read_bytes() for src in sources]
    blobs += model_files(download(ARCHIVE, "results.tar.gz", cached))
    raw = [json.loads(blob) for blob in blobs]
    if any(d["forecast_due_date"] != ROUND or d["question_set"] != f"{ROUND}-llm.json" for d in raw):
        raise ValueError("Round mismatch")
    if [d["model"] for d in raw[2:]] != LABELS:
        raise ValueError("Unexpected models or order in the archive")
    questions, results, *forecasts = [
        index(d[field], selected)
        for d, field in zip(raw, ["questions", "resolutions", "forecasts", "forecasts"])
    ]
    cards = [combine(i, questions[key(i)], results[key(i)], [f[key(i)] for f in forecasts])
             for i in selection]
    return dict(due=ROUND, freeze="2025-05-01", revision=COMMIT, archive=ARCHIVE,
                hashes={n: hashlib.sha256(b).hexdigest() for n, b in zip(sources + FILES, blobs)},
                models=[d["model"] for d in raw[2:]], cards=cards)


def build(snapshot):
    def read(name):
        return (ROOT / "web" / name).read_text(encoding="utf-8")

    page = read("page.html").replace("/* STYLES */", read("style.css"))
    page = page.replace("/* SCORING */", read("score.js")).replace("/* GAME */", read("game.js"))
    payload = json.dumps(snapshot, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return page.replace("/* DATA */", payload.replace("<", r"\u003c"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--refresh", action="store_true", help="Reimport the historical round")
    mode.add_argument("--verify", action="store_true", help="Compare upstream files without replacing the snapshot")
    parser.add_argument("--cached", action="store_true", help="Reuse downloads when refreshing")
    args = parser.parse_args()
    if args.verify:
        if refresh(args.cached) != json.loads(SNAPSHOT.read_text(encoding="utf-8")):
            parser.error("Source hashes or selected records changed. Review before refreshing.")
        print("All four input hashes and 25 matched questions verified.")
        raise SystemExit(0)
    if args.refresh:
        data = refresh(args.cached)
        SNAPSHOT.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    else:
        data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    (ROOT / "index.html").write_text(build(data), encoding="utf-8")
    print(f"Built index.html with {len(data['cards'])} historical questions.")
