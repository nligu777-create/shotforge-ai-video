import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from shotforge import check_shot, compile_prompt, load_shot  # noqa: E402

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class TestExamples(unittest.TestCase):
    def test_good_examples_pass(self):
        for name in ("product-ad.json", "short-drama.json", "sci-fi-battle.json"):
            report = check_shot(load_shot(EXAMPLES / name))
            self.assertGreaterEqual(report.score, 90, f"{name}: {report.to_dict()}")

    def test_bad_example_fails_hard(self):
        report = check_shot(load_shot(EXAMPLES / "bad-example.json"))
        self.assertLess(report.score, 70)
        self.assertIn("DO NOT GENERATE", report.verdict)

    def test_compile_contains_timeline_and_locks(self):
        prompt = compile_prompt(load_shot(EXAMPLES / "product-ad.json"))
        self.assertIn("[0.0s-1.2s]", prompt)
        self.assertIn("Consistency locks", prompt)
        self.assertIn("Avoid:", prompt)


class TestChecker(unittest.TestCase):
    def base(self):
        return json.loads((EXAMPLES / "product-ad.json").read_text(encoding="utf-8"))

    def test_gap_is_flagged(self):
        shot = self.base()
        shot["beats"][1]["start"] = 2.0
        codes = [f.code for f in check_shot(shot).findings]
        self.assertIn("timeline-gap", codes)

    def test_overrun_is_error(self):
        shot = self.base()
        shot["beats"][-1]["end"] = 9
        report = check_shot(shot)
        self.assertTrue(any(f.code == "timeline-overrun" and f.severity == "error"
                            for f in report.findings))

    def test_static_filler_is_tip(self):
        shot = self.base()
        shot["beats"][0]["action"] = "the beautiful epic shoe strikes the water"
        codes = [f.code for f in check_shot(shot).findings]
        self.assertIn("static-filler", codes)


if __name__ == "__main__":
    unittest.main()
