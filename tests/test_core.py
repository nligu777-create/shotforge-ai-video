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


class TestV02(unittest.TestCase):
    def test_new_presets_pass(self):
        for name in ("ugc-unboxing.json", "anime-action.json", "food-ad.json"):
            report = check_shot(load_shot(EXAMPLES / name))
            self.assertGreaterEqual(report.score, 90, f"{name}: {report.to_dict()}")

    def test_chinese_model_aliases(self):
        from shotforge import resolve_model
        self.assertEqual(resolve_model("可灵"), "kling")
        self.assertEqual(resolve_model("即梦"), "seedance")
        self.assertEqual(resolve_model("通义万相"), "wan")
        self.assertEqual(resolve_model("unknown-model"), "generic")

    def test_zh_compile_labels(self):
        prompt = compile_prompt(load_shot(EXAMPLES / "ugc-unboxing.json"), lang="zh")
        self.assertIn("动作时间轴", prompt)
        self.assertIn("一致性锁", prompt)

    def test_identical_anchors_flagged(self):
        shot = json.loads((EXAMPLES / "product-ad.json").read_text(encoding="utf-8"))
        shot["last_frame"] = shot["first_frame"]
        codes = [f.code for f in check_shot(shot).findings]
        self.assertIn("identical-anchors", codes)


class TestCrowdedBeat(unittest.TestCase):
    def shot_with(self, action, camera=""):
        shot = json.loads((EXAMPLES / "product-ad.json").read_text(encoding="utf-8"))
        shot["beats"][0]["action"] = action
        shot["beats"][0]["camera"] = camera
        return [f.code for f in check_shot(shot).findings]

    def test_crowded_beat_flagged(self):
        codes = self.shot_with("she grabs, throws, kicks, spins and leaps over the table")
        self.assertIn("crowded-beat", codes)

    def test_camera_move_not_counted_as_subject_action(self):
        # @0xaigod's false-positive case: a pan/track across a crowd is one
        # camera move; only the 3 subject verbs count, so no crowded flag.
        codes = self.shot_with("camera tracks her as she runs, jumps and spins")
        self.assertNotIn("crowded-beat", codes)
        codes = self.shot_with("camera pans across the crowd as dancers wave, spin and leap")
        self.assertNotIn("crowded-beat", codes)

    def test_subject_rotate_still_counts(self):
        codes = self.shot_with("she rotates, grabs, throws and kicks the crate")
        self.assertIn("crowded-beat", codes)

    def test_compound_camera_move_flagged_separately(self):
        codes = self.shot_with("she runs forward", camera="pan left and zoom in fast")
        self.assertIn("compound-camera-move", codes)
        self.assertNotIn("crowded-beat", codes)


class TestKnowledgeChecks(unittest.TestCase):
    def test_empty_adjectives_flagged(self):
        shot = json.loads((EXAMPLES / "product-ad.json").read_text(encoding="utf-8"))
        shot["style"] = "cinematic epic masterpiece 8k"
        codes = [f.code for f in check_shot(shot).findings]
        self.assertIn("empty-adjectives", codes)

    def test_no_scale_anchor_flagged(self):
        shot = json.loads((EXAMPLES / "sci-fi-battle.json").read_text(encoding="utf-8"))
        shot["subject"] = "a giant mech"
        shot["scene"] = "a ruined plain under storm light"
        codes = [f.code for f in check_shot(shot).findings]
        self.assertIn("no-scale-anchor", codes)


class TestSceneMode(unittest.TestCase):
    def _scene(self):
        return json.loads((EXAMPLES / "scene-product-ad.json").read_text(encoding="utf-8"))

    def test_good_scene_scores_high(self):
        from shotforge import check_scene
        self.assertGreaterEqual(check_scene(self._scene()).score, 90)

    def test_lock_drift_flagged(self):
        from shotforge import check_scene
        scene = self._scene()
        scene["shots"][1]["consistency_locks"] = ["a totally different shoe"]
        codes = [f.code for f in check_scene(scene).findings]
        self.assertIn("shot2-lock-drift", codes)

    def test_compile_scene_has_both_shots(self):
        from shotforge import compile_scene
        out = compile_scene(self._scene())
        self.assertIn("Shot 1", out); self.assertIn("Shot 2", out)
