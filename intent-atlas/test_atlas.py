import csv
import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import atlas


class AtlasTests(unittest.TestCase):
    def setUp(self):
        self.rows = atlas.read_registry()
        self.cache = json.loads((atlas.ROOT / "snapshot.json").read_text(encoding="utf-8"))

    def test_every_snapshot_row_has_a_review_and_revision(self):
        self.assertEqual(set(self.cache["projects"]), {r["key"] for r in self.rows})
        for item in self.cache["projects"].values():
            self.assertRegex(item["revision"], "^[0-9a-f]{40}$")
            self.assertTrue(item["url"].startswith("https://"))
            self.assertTrue(item["api"].startswith("https://"))

    def test_recency_uses_utc_days_and_inclusive_boundary(self):
        row = self.rows[0]
        cache = self.cache
        cache["as_of"] = "2026-12-15"
        item = cache["projects"][row["key"]]
        item["updated"] = "2026-11-15T00:00:00Z"
        self.assertTrue(atlas.rank([row], cache)[0]["recent"])
        item["updated"] = "2026-11-15T00:00:00+01:00"
        self.assertFalse(atlas.rank([row], cache)[0]["recent"])
        item["updated"] = "2026-12-16T01:00:00Z"
        with self.assertRaisesRegex(ValueError, "Future"):
            atlas.rank([row], cache)

    def test_order_and_scores_are_reproducible(self):
        ranked = atlas.rank(self.rows, self.cache)
        self.assertEqual(ranked, atlas.rank(list(reversed(self.rows)), self.cache))
        self.assertEqual(ranked, sorted(ranked, key=lambda r: (-r["score"], r["age"], r["name"])))
        for item in ranked:
            self.assertEqual(item["score"], sum(item[k] for k in ("recent", "cutoff", "repeat")))

    def test_offline_build_matches_checked_in_file(self):
        self.assertEqual(atlas.render(self.rows, self.cache),
                         (atlas.ROOT / "index.html").read_text(encoding="utf-8"))

    def test_embedded_data_cannot_end_the_script(self):
        self.rows[0]["question"] = "</script><script>alert(1)</script>"
        self.assertNotIn(self.rows[0]["question"], atlas.render(self.rows, self.cache))

    def test_refresh_failure_leaves_last_good_snapshot(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(atlas, "ROOT", Path(temp)):
            snapshot = Path(temp) / "snapshot.json"
            snapshot.write_text("last good", encoding="utf-8")
            with patch.object(atlas, "read_registry", return_value=self.rows), \
                 patch.object(atlas, "metadata", side_effect=OSError("offline")), \
                 patch("sys.stderr", new=io.StringIO()), self.assertRaises(OSError):
                atlas.build(refresh=True)
            self.assertEqual(snapshot.read_text(encoding="utf-8"), "last good")

    def test_discovery_excludes_private_disabled_and_reviewed(self):
        reviewed = next(r for r in self.rows if r["provider"] == "Hugging Face")
        data = [{"id": reviewed["id"]}, {"id": "hidden/project", "private": True},
                {"id": "removed/project", "disabled": True}, {"id": "=bad/formula"},
                {"id": "futuresearch-ai/BTF-2", "lastModified": "2026-04-28T00:00:00Z"}]
        out = io.StringIO()
        with patch.object(atlas, "fetch", return_value=data), redirect_stdout(out):
            atlas.discover("future", 5)
        rows = list(csv.DictReader(io.StringIO(out.getvalue())))
        self.assertEqual([r["dataset"] for r in rows], ["futuresearch-ai/BTF-2"])

    def test_github_atom_keeps_only_project_metadata(self):
        xml = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>tag:github.com,2008:Grit::Commit/' + \
            b'a' * 40 + b'</id><updated>2026-11-15T00:00:00Z</updated><author>Example</author></entry></feed>'
        with patch.object(atlas, "urlopen", return_value=io.BytesIO(xml)):
            meta = atlas.metadata(next(r for r in self.rows if r["provider"] == "GitHub"))
        self.assertEqual(meta["revision"], "a" * 40)
        self.assertNotIn("Example", json.dumps(meta))


class SnapshotTests(unittest.TestCase):
    """Small test fixtures isolate activity, access and inventory changes."""
    def setUp(self):
        self.key = "GitHub/demo/project"
        self.entry = {
            "url": "https://github.com/demo/project",
            "api": "https://github.com/demo/project/commits/HEAD.atom",
            "revision": "a" * 40, "updated": "2025-01-01T11:00:00Z", "gated": False,
        }
        self.before = {"as_of": "2025-01-31", "projects": {self.key: self.entry}}
        self.after = deepcopy(self.before)

    def diff(self):
        output = io.StringIO()
        with redirect_stdout(output):
            atlas.compare(self.before, self.after)
        return list(csv.DictReader(io.StringIO(output.getvalue())))

    def test_cli_same_file_outputs_header_only(self):
        snapshot = str(atlas.ROOT / "snapshot.json")
        out = io.StringIO()
        with patch("sys.argv", ["atlas.py", "compare", snapshot]), redirect_stdout(out):
            atlas.main()
        self.assertTrue(out.getvalue().startswith("from_date,to_date,project,changes,"))
        self.assertEqual(len(out.getvalue().splitlines()), 1)

    def test_aging_alone_can_drop_a_recent_flag(self):
        self.after["as_of"] = "2025-02-01"
        row, = self.diff()
        self.assertEqual(row["changes"], "recent")
        self.assertEqual([row["old_recent"], row["new_recent"]], ["True", "False"])
        self.assertEqual(row["old_evidence_url"], row["new_evidence_url"])

    def test_reactivation_and_revision_share_one_row(self):
        self.before["as_of"] = "2025-02-01"
        self.after["as_of"] = "2025-02-02"
        self.after["projects"][self.key].update(revision="b" * 40, updated="2025-02-02T20:00:00Z")
        row, = self.diff()
        self.assertEqual(row["changes"], "revision|recent")
        self.assertTrue(row["old_evidence_url"].endswith("/commit/" + "a" * 40))
        self.assertTrue(row["new_evidence_url"].endswith("/commit/" + "b" * 40))

    def test_access_and_inventory_changes(self):
        self.after["projects"].clear()
        key = "Hugging Face/demo/project"
        url, api = atlas.public_urls("Hugging Face", "demo/project")
        self.after["projects"][key] = dict(self.entry, url=url, api=api, gated=True)
        removed, added = self.diff()
        self.assertEqual((removed["changes"], removed["new_evidence_url"]), ("removed", ""))
        self.assertEqual((added["changes"], added["new_evidence_url"]), ("added", api))
        self.before = deepcopy(self.after)
        self.after["projects"][key]["gated"] = False
        row, = self.diff()
        self.assertEqual(row["changes"], "gated")
        self.assertTrue(row["new_evidence_url"].startswith(url + "/commit/"))

    def test_timestamp_normalization(self):
        self.after["projects"][self.key]["updated"] = "2025-01-01T12:00:00+01:00"
        self.assertEqual(self.diff(), [])
        self.after["projects"][self.key]["updated"] = "2025-01-01T12:00:00Z"
        row, = self.diff()
        self.assertEqual(row["changes"], "timestamp")

    def test_invalid_inputs_fail_before_writing_csv(self):
        for override in [dict(url="https://example.org/"), dict(revision="short"),
                         dict(updated="2025-01-01T12:00:00"), dict(gated="yes")]:
            self.after["projects"][self.key] = dict(self.entry, **override)
            out = io.StringIO()
            with self.subTest(override=override), redirect_stdout(out), self.assertRaises(ValueError):
                atlas.compare(self.before, self.after)
            self.assertEqual(out.getvalue(), "")
        self.after = deepcopy(self.before)
        self.after["as_of"] = "2025-01-30"
        with self.assertRaisesRegex(ValueError, "earlier snapshot"):
            self.diff()

    def test_duplicate_snapshot_keys_and_invalid_ids(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ambiguous.json"
            path.write_text('{"projects": {"same": 1, "same": 2}}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate key"):
                atlas.load_json(path)
        for invalid in ["../demo", "demo/..", "excess/path/segments", "bad id/demo"]:
            with self.assertRaises(ValueError):
                atlas.public_urls("GitHub", invalid)


if __name__ == "__main__":
    unittest.main()
