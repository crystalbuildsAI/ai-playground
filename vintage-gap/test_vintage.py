import unittest
import vintage as v


class VintageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.meta = v.load()
        cls.index = {r["month"]: r for r in cls.rows}

    def test_checked_in_sample(self):
        example = [r for r in self.rows if r["month"] <= "2026-09"]
        self.assertEqual(v.summary(example, 0), {
            "threshold_k": 0, "months": 570, "no_to_yes": 23,
            "yes_to_no": 9, "flips": 32, "pct": 5.61})
        self.assertEqual(v.summary(example, 200)["flips"], 70)

    def test_release_anchors(self):
        self.assertEqual(self.index["2025-06"], dict(month="2025-06", first=147, second=14, third=-13))
        r = self.index["2023-09"]
        self.assertEqual(r["third"] - r["second"], -35)

    def test_strict_inequality(self):
        rows = [dict(first=0, third=1), dict(first=100, third=101), dict(first=-1, third=0)]
        self.assertEqual(v.summary(rows, 0)["flips"], 1)
        self.assertEqual(v.summary(rows, 100)["no_to_yes"], 1)

    def test_missing_is_not_zero(self):
        for month in ("2003-03", "2003-04", "2025-10"):
            self.assertNotIn(month, self.index)
        self.assertIsNone(self.index["2025-09"]["second"])
        self.assertEqual(v.number("0"), 0)
        for cell in ["NA***", "-(A)", ""]:
            self.assertIsNone(v.number(cell))
        with self.assertRaises(ValueError):
            v.number("unrecognized")

    def test_one_forecast_two_scores(self):
        p = [dict(month="2025-06", threshold_k=0, p=.8)]
        result = v.score(self.rows, 0, p)
        self.assertAlmostEqual(result["first_brier"], .04)
        self.assertAlmostEqual(result["third_brier"], .64)
        self.assertAlmostEqual(result["delta"], .60)

    def test_input_contract(self):
        a = dict(month="2025-06", threshold_k=0, p=.3)
        for bad in [[], [a,a], [dict(a, month="2003-03")], [dict(a, p="nan")],
                    [dict(a, p=-.5)], [dict(a, threshold_k=100)]]:
            with self.assertRaises(ValueError):
                v.score(self.rows, 0, bad)

    def test_baseline_does_not_read_the_target_or_recent_rows(self):
        original = list(v.baseline(self.rows, 0))
        self.assertEqual(original[0]["month"], "1982-03")
        mutated = [dict(r, first=-900) if r["month"] >= "1982-01" else r for r in self.rows]
        self.assertEqual(list(v.baseline(mutated, 0))[0], original[0])
        changed_thirds = [dict(r, third=42) for r in self.rows]
        self.assertEqual(list(v.baseline(changed_thirds, 0)), original)

    def test_rolling_window_with_omitted_months(self):
        for point in v.baseline(self.rows, 0):
            m = point["month"]
            idx = 12*int(m[:4]) + int(m[5:])
            prior = [r for r in self.rows if 12*int(r["month"][:4])+int(r["month"][5:]) <= idx-3]
            expected = sum(r["first"] > 0 for r in prior[-36:]) / 36
            self.assertEqual(point["p"], round(expected,6))

    def test_parser_rejects_broken_or_incomplete_sources(self):
        with self.assertRaises(ValueError):
            v.parse("<html><body>Maintenance</body></html>")
        parser = v.YearTables()
        parser.feed('<table id="2024"><tr><th>Jan.</th><td><p> 2024 </p></td><td></td></tr></table>')
        self.assertEqual(parser.tables["2024"], [["Jan.", "2024", ""]])


if __name__ == "__main__":
    unittest.main()
