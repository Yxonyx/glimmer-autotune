import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from glimmer_autotune.cli import discover, tune
from glimmer_autotune.score import measure, settings, winner


def sample(draft=False, **updates):
    row = {
        "task": "code",
        "tokens": 128,
        "first_chunk": 1,
        "decode_tps": 40 if draft else 20,
        "seconds": 4 if draft else 7,
        "ttft": 1,
        "digest": "same",
        "cycles": 40 if draft else 0,
        "accepted": 86 if draft else 0,
        "proposed": 110 if draft else 0,
        "peak_GB": 19,
    }
    return row | updates


warm = {"task": "warmup"}
ref = {"code": [128, "same"]}


class TestScore(unittest.TestCase):
    def test_outlier(self):
        r = measure([warm, sample(), sample(decode_tps=999), sample()], ["code"], 3)
        self.assertEqual(r["decode_tps"], 20)

    def test_missing_trial(self):
        with self.assertRaises(ValueError):
            measure([warm, sample()], ["code"], 2)

    def test_bad_candidates(self):
        for update in [
            {"digest": "wrong"},
            {"cycles": 0},
            {"proposed": 0},
            {"accepted": 200},
            {"tokens": 90},
            {"seconds": float("nan")},
        ]:
            with self.subTest(update), self.assertRaises(ValueError):
                measure([warm, sample(True, **update)], ["code"], 1, ref)

    def test_baseline(self):
        base = sample(draft=False) | {"draft": None}
        fast = sample(True, seconds=8) | {"draft": "demo"}
        self.assertEqual(winner([base, fast], "latency"), base)
        self.assertEqual(winner([base, fast], "speed"), fast)
        self.assertEqual(winner([base, fast | {"error": "mismatch"}], "speed"), base)
        self.assertFalse(settings("x", base)["models"]["x"]["dflash_enabled"])

    def test_pipeline(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, cfg in [
                ("Glimmer-1.5-base", {"model_type": "muse_glimmer"}),
                (
                    "Glimmer-1.5-draft",
                    {"dflash_config": {"block_size": 16}, "quantization": {"bits": 4}},
                ),
            ]:
                d = root / name
                d.mkdir()
                (d / "config.json").write_text(json.dumps(cfg))
                (d / "model.safetensors").touch()
            target, drafts = discover(root)
            a = SimpleNamespace(
                target=target,
                draft=drafts,
                blocks=[4, 8],
                tokens=128,
                rounds=1,
                objective="speed",
                prompts=None,
            )

            def run(args, draft, block, *rest):
                return [warm] + [
                    sample(
                        bool(draft), task=t, cycles=0 if block == 4 or not draft else 40
                    )
                    for t in ["code", "json", "prose"]
                ]

            report = tune(a, root, {}, run)
            self.assertEqual(report["best_index"], 2)
            profile = json.loads((root / "model_settings.example.json").read_text())[
                "models"
            ][target.name]
            self.assertEqual(profile["dflash_block_size"], 8)
            self.assertFalse(profile["dflash_draft_quant_enabled"])
            (root / "model_settings.example.json").unlink()
            a.blocks = [4]
            with self.assertRaises(ValueError):
                tune(a, root, {}, run)
            self.assertFalse((root / "model_settings.example.json").exists())
