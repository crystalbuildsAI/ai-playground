"""Audit forecast labels against first and third releases of US payroll data."""
import argparse
import csv
import hashlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data/payrolls.csv"
URL = "https://www.bls.gov/web/empsit/cesnaicsrev.htm"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
KEYS = ("month", "first", "second", "third")
INPUT_KEYS = ("month", "threshold_k", "p")
PROBABILITY = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[Ee][-+]?[0-9]+)?")
NO_PAIR = {"2003-03", "2003-04", "2025-10"}


class YearTables(HTMLParser):
    """Extract only the BLS tables identified by year. Ignore the summary tables."""
    def __init__(self):
        super().__init__()
        self.year = self.cell = None
        self.tables = {}

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            name = dict(attrs).get("id", "")
            if re.fullmatch(r"[12]\d{3}", name):
                if name in self.tables:
                    raise ValueError("Duplicate year table")
                self.year = name
                self.tables[name] = []
        if self.year:
            if tag == "tr":
                self.row = []
            elif tag in ("td", "th"):
                self.cell = []

    def handle_data(self, text):
        if self.cell is not None:
            self.cell.append(text)

    def handle_endtag(self, tag):
        if self.year:
            if tag in ("td", "th") and self.cell is not None:
                self.row.append(" ".join("".join(self.cell).split()))
                self.cell = None
            elif tag == "tr":
                self.tables[self.year].append(self.row)
            elif tag == "table":
                self.year = None


def number(text):
    if text in ("", "-(A)", "NA***", "NA"):
        return None
    value = text.removesuffix("(B)").strip()
    if not re.fullmatch(r"-?(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)", value):
        raise ValueError(f"Unexpected BLS count {text!r}")
    return int(value.replace(",", ""))


def parse(source):
    table = YearTables()
    table.feed(source)
    records = []
    for year, rows in sorted(table.tables.items()):
        if (len(rows) < 15 or rows[0][:3] != ["Month", "Year", "Seasonally adjusted"]
                or rows[1][:1] != ["Over-the-month change"]
                or rows[2][:6] != ["1st", "2nd", "3rd", "2nd - 1st", "3rd - 2nd", "3rd - 1st"]):
            raise ValueError(f"Unexpected column order for {year}")
        for index, name in enumerate(MONTHS, 1):
            row = rows[index + 2]
            month = f"{year}-{index:02d}"
            if len(row) != 14 or row[0].rstrip(".") != name or row[1] != year:
                raise ValueError(f"Expected a full row for {month}")
            a, b, c, ab, bc, ac = map(number, row[2:8])
            # The BLS explicitly marks these design-transition revisions NA
            # even though the HTML displays zero in unavailable estimate cells.
            if month in ("2003-03", "2003-04"):
                c = None
            if month == "2003-04":
                b = None
            if month == "2025-10":
                b = None  # delayed initial estimate, not a standard second release
            # BLS lists 297 -> 262 as -34 in September 2023. We use the
            # three published levels, testing the primary first-to-third delta.
            if month == "2023-09" and (a, b, c, bc) == (336, 297, 262, -34):
                bc = c - b
            for x, y, delta in ((a, b, ab), (b, c, bc), (a, c, ac)):
                if x is not None and y is not None and y - x != delta:
                    raise ValueError(f"Published revision does not match in {month}")
            if a is not None and c is not None:
                if b is None and month != "2025-09":
                    raise ValueError(f"Missing second release for {month}")
                records.append(dict(month=month, first=a, second=b, third=c))
            elif month not in NO_PAIR:
                if year != max(table.tables) and (int(year) != int(max(table.tables))-1 or index<10):
                    raise ValueError(f"Missing historical release for {month}")
    if len(records) < 500 or records[0]["month"] != "1979-01":
        raise ValueError("Source does not cover the expected history")
    months = {r["month"] for r in records} | NO_PAIR
    first, last = records[0]["month"], records[-1]["month"]
    for year in range(int(first[:4]), int(last[:4])+1):
        for m in range(1, 13):
            stamp = f"{year}-{m:02d}"
            if stamp <= last and stamp not in months:
                raise ValueError("Unexpected gap at " + stamp)
    return records


def refresh(raw):
    source = raw.decode("utf-8", errors="replace")
    records = parse(source)
    modified = re.search(r"Last Modified Date:\s*</strong>\s*([^<]+)", source)
    if not modified:
        raise ValueError("No update date in source")
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=KEYS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(records)
    payload = buf.getvalue().encode()
    meta = dict(url=URL, modified=modified[1].strip(), html_sha256=hashlib.sha256(raw).hexdigest(),
                csv_sha256=hashlib.sha256(payload).hexdigest(), rows=len(records), units="thousands")
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_bytes(payload)
    DATA.with_suffix(".json").write_text(json.dumps(meta, indent=2)+"\n", encoding="utf-8")


def load():
    meta = json.loads(DATA.with_suffix(".json").read_text(encoding="utf-8"))
    if hashlib.sha256(DATA.read_bytes().replace(b"\r\n", b"\n")).hexdigest() != meta["csv_sha256"]:
        raise ValueError("Snapshot checksum mismatch")
    with DATA.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        if tuple(reader.fieldnames or ()) != KEYS:
            raise ValueError("Unexpected payroll columns")
        rows = [dict(month=r["month"], first=int(r["first"]), second=number(r["second"]),
                     third=int(r["third"])) for r in reader]
    months = [r["month"] for r in rows]
    if (not rows or len(rows) != meta["rows"] or sorted(set(months)) != months
            or any(not re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", m) for m in months)):
        raise ValueError("Expected a chronological sequence of unique payroll months")
    return rows, meta


def summary(rows, threshold):
    up = sum(r["first"] <= threshold < r["third"] for r in rows)
    down = sum(r["third"] <= threshold < r["first"] for r in rows)
    return dict(threshold_k=threshold, months=len(rows), no_to_yes=up, yes_to_no=down,
                flips=up+down, pct=round(100*(up+down)/len(rows), 2))


def baseline(rows, threshold):
    """Last 36 observed first-print outcomes ending no later than t-3."""
    from collections import deque
    def index(month):
        return int(month[:4]) * 12 + int(month[5:])
    window = deque(maxlen=36)
    cursor = 0
    for r in rows:
        while cursor < len(rows) and index(rows[cursor]["month"]) <= index(r["month"]) - 3:
            window.append(int(rows[cursor]["first"] > threshold))
            cursor += 1
        if len(window) == 36:
            yield dict(month=r["month"], threshold_k=threshold, p=round(sum(window) / 36, 6))


def read_predictions(text):
    """Parse the same three-field CSV format accepted by the offline app."""
    # These three scalar fields never contain commas or line breaks.
    def fields_of(line):
        fields = [value.strip() for value in line.split(",")]
        return [v[1:-1].strip() if re.fullmatch(r'"[^"]*"', v) else v for v in fields]

    lines = re.split(r"\r\n?|\n", text.strip().lstrip("\ufeff"))
    if tuple(fields_of(lines[0])) != INPUT_KEYS:
        raise ValueError("Expected the header month,threshold_k,p")
    for line, content in enumerate(lines[1:], 2):
        fields = fields_of(content)
        if len(fields) != len(INPUT_KEYS):
            raise ValueError(f"Row {line} needs exactly three fields")
        yield dict(zip(INPUT_KEYS, fields))


def score(rows, threshold, predictions):
    """Join one probability per month. Refuse unmatched rows or changed questions."""
    indexed = {r["month"]: r for r in rows}
    matched = []
    seen = set()
    for item in predictions:
        month = item["month"]
        if month not in indexed or month in seen or str(item["threshold_k"]) != str(threshold):
            raise ValueError(f"Unmatched month, duplicate or wrong threshold at {month}")
        seen.add(month)
        if not PROBABILITY.fullmatch(str(item["p"])):
            raise ValueError(f"Invalid probability in {month}")
        p = float(item["p"])
        if not 0 <= p <= 1:
            raise ValueError("p must be a probability in [0,1]")
        r = indexed[month]
        matched.append([(p - (r[key] > threshold))**2 for key in ("first", "third")])
    if not matched:
        raise ValueError("No predictions")
    a, b = [sum(series) / len(matched) for series in zip(*matched)]
    return dict(months=len(matched), first_brier=a, third_brier=b, delta=b-a)


def build(rows, meta):
    body = (ROOT / "web/page.html").read_text(encoding="utf-8")
    data = json.dumps(dict(rows=rows, meta=meta), separators=(",", ":")).replace("<", "\\u003c")
    for k, path in [("STYLE", "style.css"), ("MODEL", "model.js"), ("SCRIPT", "app.js")]:
        body = body.replace("{{"+k+"}}", (ROOT / "web" / path).read_text(encoding="utf-8"))
    (ROOT / "index.html").write_bytes(body.replace("{{DATA}}", data).encode())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--refresh", action="store_true", help="Refresh data from BLS")
    group.add_argument("--source", type=Path, help="Parse a saved BLS HTML page")
    parser.add_argument("--build", action="store_true", help="Rebuild standalone HTML")
    parser.add_argument("--threshold", type=int, default=0, help="Strict threshold in thousands")
    scoring = parser.add_mutually_exclusive_group()
    scoring.add_argument("--predictions", type=Path, help="CSV with month,threshold_k,p")
    scoring.add_argument("--baseline", action="store_true", help="Score a 36-observation rolling frequency")
    args = parser.parse_args()
    try:
        if args.refresh:
            with urlopen(Request(URL, headers={"User-Agent":"VintageGap/1.0 (public CES analysis)"}), timeout=30) as r:
                refresh(r.read())
        elif args.source:
            refresh(args.source.read_bytes())
        rows, meta = load()
        result = summary(rows, args.threshold)
        if args.baseline:
            result["scores"] = score(rows, args.threshold, baseline(rows, args.threshold))
        if args.predictions:
            text = args.predictions.read_text(encoding="utf-8-sig")
            result["scores"] = score(rows, args.threshold, read_predictions(text))
        if args.build:
            build(rows, meta)
        print(json.dumps(result, indent=2))
    except (ValueError, OSError, IndexError, TypeError, KeyError, csv.Error) as exc:
        parser.error(f"Unable to complete audit: {exc}")
