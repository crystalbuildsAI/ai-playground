"""Check release parsing and scoring in the shipped browser and Python builds."""
import json
import shutil
import subprocess
import unittest

import vintage as v

HEADER = "month,threshold_k,p\n"
VALID = [
    HEADER + "2025-06,0,0.8",
    '\ufeff"month","threshold_k","p"\r\n"2025-06","0","8e-1"\r\n',
    HEADER + "2025-06, 0, .8\n2025-09, 0, 1",
]
INVALID = [
    HEADER, HEADER + "2025-06,0,0.5,unexpected",
    HEADER + "2025-06,0,", HEADER + "2025-06,0,1e10",
    HEADER + "2025-10,0,1", HEADER + "2025-06,0.0,0.8",
    HEADER + "2025-06,0,0.5\n2025-06,0,0.7",
    HEADER + "2025-06,0,NaN", HEADER + "2025-06,0,0_1",
    "month,threshold_k,p,p\n2025-06,0,1,0",
]


class AuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, _ = v.load()

    def test_csv_contract(self):
        for text in VALID:
            with self.subTest(text=text):
                score = v.score(self.rows, 0, v.read_predictions(text))
                self.assertAlmostEqual(score["delta"], 0.60 / score["months"])
        for text in INVALID:
            with self.subTest(text=text), self.assertRaises(ValueError):
                v.score(self.rows, 0, v.read_predictions(text))

    def test_malformed_counts_do_not_become_new_estimates(self):
        self.assertEqual(v.number("-20,000"), -20000)
        for cell in ("20,00", "5,,000", "5,00,0", "1.0", "1_000"):
            with self.subTest(cell=cell), self.assertRaises(ValueError):
                v.number(cell)

    def test_parse_rejects_missing_columns_and_disputed_deltas(self):
        def tr(*fields):
            return "<tr>" + "".join(f"<td>{cell}</td>" for cell in fields) + "</tr>"

        heading = (tr("Month", "Year", "Seasonally adjusted")
                   + tr("Over-the-month change")
                   + tr("1st", "2nd", "3rd", "2nd - 1st", "3rd - 2nd", "3rd - 1st"))

        def source(vintages):
            data = "".join(tr(month, "2025", *vintages, *([0] * 6)) for month in v.MONTHS)
            return '<table id="2025">' + heading + data + '</table>'

        sample = source([120, 130, 140, 10, 10, 20])
        with self.assertRaisesRegex(ValueError, "column order"):
            v.parse(sample.replace("3rd - 1st", "3rd - 2nd"))
        with self.assertRaisesRegex(ValueError, "Missing second release"):
            v.parse(source([120, "", 140, "", "", 20]))
        with self.assertRaisesRegex(ValueError, "revision does not match"):
            v.parse(source([120, 130, 140, 10, 10, 19]))

    @unittest.skipUnless(shutil.which("node"), "Browser calculation parity needs Node.js")
    def test_javascript_and_python_agree(self):
        script = """
        const {baselineCSV, scoreForecasts} = require('./web/model.js');
        const {rows, inputs} = JSON.parse(require('fs').readFileSync(0, 'utf8'));
        const records = new Map(rows.map(r=>[r.month,r]));
        const baselines = [0,100,150,200].map(level=>{
          const {table,n,a,b}=scoreForecasts(records,level,baselineCSV(rows,level));
          return {n,a,b,forecasts:table.map(r=>[r.date,r.p])};
        });
        const accepted = inputs.map(text=>{
          try {scoreForecasts(records,0,text); return true;} catch {return false;}
        });
        process.stdout.write(JSON.stringify({baselines,accepted}));
        """
        run = subprocess.run(["node", "-e", script], cwd=v.ROOT, check=True, text=True,
                             input=json.dumps({"rows": self.rows, "inputs": VALID + INVALID}),
                             stdout=subprocess.PIPE)
        result = json.loads(run.stdout)
        self.assertEqual(result["accepted"], [True]*len(VALID) + [False]*len(INVALID))
        for level, js in zip((0, 100, 150, 200), result["baselines"]):
            with self.subTest(level=level):
                forecasts = list(v.baseline(self.rows, level))
                py = v.score(self.rows, level, forecasts)
                self.assertEqual(js["forecasts"], [[r["month"], r["p"]] for r in forecasts])
                self.assertEqual(js["n"], py["months"])
                self.assertAlmostEqual(js["a"], py["first_brier"], places=12)
                self.assertAlmostEqual(js["b"], py["third_brier"], places=12)


if __name__ == "__main__":
    unittest.main()
