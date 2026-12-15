"""Discover research projects, compare public activity and build the offline atlas."""

import argparse
import csv
import json
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
REGISTRIES = {"GitHub": "github.json", "Hugging Face": "huggingface.json"}
RECENT_DAYS = 30
PROJECT_ID = re.compile(r"[\w.-]+/[\w.-]+")


def public_urls(provider, project):
    if (not PROJECT_ID.fullmatch(project) or
            any(part in (".", "..") for part in project.split("/"))):
        raise ValueError(f"Invalid project ID: {project}")
    if provider == "GitHub":
        url = "https://github.com/" + project
        return url, url + "/commits/HEAD.atom"
    if provider == "Hugging Face":
        return ("https://huggingface.co/datasets/" + project,
                "https://huggingface.co/api/datasets/" + project)
    raise ValueError(f"Unknown provider: {provider}")


def load_json(path):
    def unique(entries):
        result = {}
        for key, value in entries:
            if key in result:
                raise ValueError(f"Duplicate key in {path.name}: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def fetch(url):
    request = Request(url, headers={"User-Agent": "IntentAtlas/1.0", "Accept": "application/json"})
    with urlopen(request, timeout=20) as response:
        return json.load(response)


def read_registry():
    rows = []
    seen = set()
    for provider, filename in REGISTRIES.items():
        for row in load_json(ROOT / filename):
            key = provider + "/" + row["id"]
            public_urls(provider, row["id"])
            if key.lower() in seen:
                raise ValueError(f"Invalid or duplicate project: {key}")
            if row["track"] not in ("Forecasting", "Retrieval", "Evaluation"):
                raise ValueError(f"Invalid track: {key}")
            if any(type(row[k]) is not bool for k in ("cutoff", "repeat")):
                raise ValueError(f"Flags must be booleans: {key}")
            url = urlsplit(row["source"])
            if url.scheme != "https" or not url.hostname or url.username is not None:
                raise ValueError(f"An HTTPS evidence URL is required: {key}")
            if any(not isinstance(row[k], str) or not row[k].strip()
                   for k in ("name", "signal", "question")):
                raise ValueError(f"Incomplete review: {key}")
            seen.add(key.lower())
            rows.append(dict(row, provider=provider, key=key))
    return rows


def metadata(row):
    project = row["id"]
    url, api = public_urls(row["provider"], project)
    if row["provider"] == "GitHub":
        request = Request(api, headers={"User-Agent": "IntentAtlas/1.0"})
        with urlopen(request, timeout=20) as response:
            feed = ET.parse(response)
        entry = feed.find("{*}entry")
        if entry is None:
            raise ValueError(f"No commits found: {project}")
        updated = entry.findtext("{*}updated")
        revision = entry.findtext("{*}id", "").rsplit("/", 1)[-1]
        gated = False
    else:
        data = fetch(api)
        if data["id"].casefold() != project.casefold() or data.get("private") or data.get("disabled"):
            raise ValueError(f"Review renamed, private or disabled listing: {project}")
        updated, revision = data["lastModified"], data["sha"]
        gated = bool(data.get("gated"))
    if not re.fullmatch("[0-9a-f]{40}", revision) or not updated:
        raise ValueError(f"Missing revision or update time: {project}")
    return dict(api=api, url=url, updated=updated, revision=revision, gated=gated)


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Missing activity timestamp")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Missing activity timezone")
    return parsed.astimezone(timezone.utc)


def activity(cache):
    """Validate snapshot links and determine recency at collection time in UTC."""
    today = date.fromisoformat(cache["as_of"])
    if not isinstance(cache["projects"], dict):
        raise ValueError("Expected a dictionary of project metadata")
    result = {}
    for key, meta in cache["projects"].items():
        provider, _, project = key.partition("/")
        if (meta["url"], meta["api"]) != public_urls(provider, project):
            raise ValueError(f"Snapshot links disagree with project ID: {key}")
        if not re.fullmatch("[0-9a-f]{40}", meta["revision"]) or type(meta["gated"]) is not bool:
            raise ValueError(f"Invalid revision or access flag: {key}")
        age = (today - timestamp(meta["updated"]).date()).days
        if age < 0:
            raise ValueError(f"Future activity timestamp: {key}")
        result[key] = dict(url=meta["url"], api=meta["api"], updated=meta["updated"],
                           revision=meta["revision"], gated=meta["gated"],
                           age=age, recent=age <= RECENT_DAYS)
    return result


def rank(rows, cache):
    """Rank by three observable checks. Popularity has no effect."""
    projects = activity(cache)
    result = []
    for row in rows:
        meta = projects[row["key"]]
        score = row["cutoff"] + row["repeat"] + meta["recent"]
        result.append(dict(row, **meta, score=score))
    return sorted(result, key=lambda r: (-r["score"], r["age"], r["name"]))


def compare(before, after):
    """Write one row per changed project without inferring demand from activity."""
    old, new = activity(before), activity(after)
    if date.fromisoformat(before["as_of"]) > date.fromisoformat(after["as_of"]):
        raise ValueError("Pass the earlier snapshot first")

    def details(item):
        if not item:
            return [""] * 5
        link = item["api"] if item["gated"] else item["url"] + "/commit/" + item["revision"]
        return [item["revision"], item["updated"], item["recent"], item["gated"], link]

    writer = csv.writer(sys.stdout, lineterminator="\n")
    fields = ["revision", "updated", "recent", "gated", "evidence_url"]
    writer.writerow(["from_date", "to_date", "project", "changes"] +
                    [side + "_" + field for side in ("old", "new") for field in fields])
    for key in sorted(old.keys() | new.keys()):
        a, b = old.get(key), new.get(key)
        if not a or not b:
            changes = ["added" if b else "removed"]
        else:
            changes = [f for f in ("revision", "recent", "gated") if a[f] != b[f]]
            if "revision" not in changes and timestamp(a["updated"]) != timestamp(b["updated"]):
                changes.append("timestamp")
        if changes:
            writer.writerow([before["as_of"], after["as_of"], key, "|".join(changes)]
                            + details(a) + details(b))


def render(rows, cache):
    payload = {"as_of": cache["as_of"], "projects": rank(rows, cache), "days": RECENT_DAYS}
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    template = (ROOT / "viewer.html").read_text(encoding="utf-8")
    if template.count("%%ATLAS%%") != 1:
        raise ValueError("Missing or duplicate data slot")
    return template.replace("%%ATLAS%%", raw)


def save(name, text):
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=ROOT, delete=False) as out:
        out.write(text)
    Path(out.name).replace(ROOT / name)


def build(refresh=False):
    rows = read_registry()
    if refresh:
        projects = {}
        for row in rows:
            print("Reading", row["key"], file=sys.stderr)
            projects[row["key"]] = metadata(row)
        cache = {"as_of": datetime.now(timezone.utc).date().isoformat(), "projects": projects}
    else:
        cache = load_json(ROOT / "snapshot.json")
    page = render(rows, cache)
    if refresh:
        save("snapshot.json", json.dumps(cache, indent=2) + "\n")
    save("index.html", page)
    print(f"Built {len(rows)} project profiles as of {cache['as_of']}")


def discover(query, limit):
    """Find public datasets outside the reviewed registry for human triage."""
    if not query.strip() or not 1 <= limit <= 100:
        raise ValueError("Provide a search term and a limit between 1 and 100")
    params = urlencode(dict(search=query, sort="lastModified", direction=-1, limit=limit))
    matches = fetch("https://huggingface.co/api/datasets?" + params)
    known = {r["id"].lower() for r in read_registry() if r["provider"] == "Hugging Face"}
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["dataset", "last_modified", "url"])
    for m in matches:
        name = m["id"]
        if m.get("private") or m.get("disabled") or name.lower() in known:
            continue
        if re.fullmatch(r"[\w][\w.-]*/[\w.-]+", name):
            writer.writerow([name, date.fromisoformat(m["lastModified"][:10]),
                             "https://huggingface.co/datasets/" + name])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("refresh", help="Fetch metadata and rebuild")
    commands.add_parser("build", help="Build from the saved snapshot")
    diff = commands.add_parser("compare", help="Export changed projects from two snapshots as CSV")
    diff.add_argument("before", type=Path, help="Earlier snapshot JSON")
    diff.add_argument("after", nargs="?", type=Path, default=ROOT / "snapshot.json",
                      help="Later snapshot JSON, defaulting to the local snapshot")
    search = commands.add_parser("discover", help="Find unreviewed Hugging Face datasets")
    search.add_argument("query")
    search.add_argument("--limit", type=int, default=25)
    args = parser.parse_args()
    try:
        if args.command == "discover":
            discover(args.query, args.limit)
        elif args.command == "compare":
            compare(load_json(args.before), load_json(args.after))
        else:
            build(args.command == "refresh")
    except (OSError, KeyError, ValueError, TypeError, ET.ParseError) as exc:
        parser.exit(1, f"Atlas failed: {exc}\n")


if __name__ == "__main__":
    main()
