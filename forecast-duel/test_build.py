"""Offline checks for data eligibility and the generated page."""

import json
import unittest
from collections import Counter

import build
import sensitivity


class TestSnapshot(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(build.SNAPSHOT.read_text(encoding="utf-8"))
        cls.cards = cls.data["cards"]

    def test_metadata_and_selection(self):
        self.assertEqual(self.data["due"], build.ROUND)
        self.assertEqual(self.data["revision"], build.COMMIT)
        self.assertEqual(len(self.data["hashes"]), 4)
        self.assertEqual(len(self.cards), 25)
        self.assertEqual(len(set(map(build.key, self.cards))), 25)
        self.assertEqual(sorted(Counter(c["topic"] for c in self.cards).values()), [5]*5)
        selected = json.loads((build.DATA / "selection.json").read_text(encoding="utf-8"))
        self.assertEqual([{k: c[k] for k in ("source", "id", "topic", "rule")} for c in self.cards], selected)

    def test_matched_binary_records(self):
        for card in self.cards:
            with self.subTest(card=build.key(card)):
                self.assertIn(card["result"], (0, 1))
                self.assertEqual(len(card["forecasts"]), 2)
                self.assertGreater(card["resolved"], self.data["due"])
                for p in [*card["forecasts"], card["market"]]:
                    self.assertTrue(0 <= p <= 1)
                self.assertTrue(card["url"].startswith("https://"))

    def test_match_requires_source_and_unique_id(self):
        card = self.cards[0]
        selected = {build.key(card)}
        with self.assertRaises(ValueError):
            build.index([card, card], selected)
        with self.assertRaises(ValueError):
            build.index([dict(card, source="elsewhere")], selected)
        self.assertEqual(build.index([dict(card, id=["a", "b"]), card], selected),
                         {build.key(card): card})

    def test_reject_ineligible_pairs(self):
        card = self.cards[0]
        identity = dict(source=card["source"], id=card["id"])
        question = dict(identity, freeze_datetime=self.data["freeze"], question=card["title"],
                        freeze_datetime_value=card["market"], url=card["url"])
        outcome = dict(identity, resolution_date=card["resolved"], resolved=True, resolved_to=card["result"])
        prediction = dict(outcome, forecast_due_date=build.ROUND,
                          forecast=card["forecasts"][0], imputed=False)
        build.combine(card, question, outcome, [prediction, prediction])
        with self.assertRaises(ValueError):
            build.combine(card, question, outcome, [prediction])
        for fault in [dict(freeze_datetime_value="nan"), dict(url="https://example.org"),
                      dict(freeze_datetime_value=-1), dict(freeze_datetime="2025-05-02")]:
            with self.subTest(fault), self.assertRaises(ValueError):
                build.combine(card, dict(question, **fault), outcome, [prediction, prediction])
        for fault in [dict(imputed=True), dict(resolved=False), dict(forecast=1.1),
                      dict(id="another-market"), dict(forecast=float("nan")),
                      dict(resolved_to=1-card["result"]), dict(resolution_date="2025-05-10"),
                      dict(forecast_due_date="2025-05-10")]:
            with self.subTest(fault), self.assertRaises(ValueError):
                build.combine(card, question, outcome, [prediction, dict(prediction, **fault)])

    def test_frozen_baseline_and_leave_one_out(self):
        self.assertEqual(self.data["models"], build.LABELS)
        self.assertAlmostEqual(sensitivity.frozen_score(self.cards), .19409132846721)
        gpt, claude = sensitivity.ordering(self.cards)
        self.assertAlmostEqual(gpt, .211263)
        self.assertAlmostEqual(claude, .21257428)
        flipped = list(sensitivity.reversals(self.cards))
        self.assertEqual(len(flipped), 4)
        _, gpt, claude = next(row for row in flipped if "S&P 500" in row[0])
        self.assertAlmostEqual(gpt, .21856145833333332)
        self.assertAlmostEqual(claude, .208827375)
        self.assertEqual(list(sensitivity.reversals([
            dict(forecasts=[0.5, 0.5], result=0), dict(forecasts=[1, 0], result=0)
        ])), [])

    def test_page_is_current_and_escapes_script_payload(self):
        self.assertEqual(build.build(self.data), (build.ROOT / "index.html").read_text(encoding="utf-8"))
        self.assertEqual(build.build({"text": "</script><script>"}).count("</script>"), 1)


if __name__ == "__main__":
    unittest.main()
