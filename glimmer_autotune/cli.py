"""Offline tuner. Run each model in a fresh process for comparable MLX peaks."""

import argparse
import datetime
import importlib.metadata
import json
import os
import platform
import subprocess
import sys
from pathlib import Path

from .chart import chart
from .report import markdown
from .score import measure, settings, winner


def config(path):
    if not any(path.glob("*.safetensors")):
        raise ValueError(f"No local safetensors in {path}")
    return json.loads((path / "config.json").read_text())


def discover(root):
    # Avoid pairing arbitrary models by parameter count or file name.
    targets = []
    drafts = []
    for p in sorted(root.glob("*/config.json")):
        if "glimmer-1.5" not in p.parent.name.lower():
            continue
        cfg = config(p.parent)
        if cfg.get("dflash_config"):
            drafts.append(p.parent)
        elif cfg.get("model_type") == "muse_glimmer":
            targets.append(p.parent)
    if len(targets) != 1 or not drafts:
        raise ValueError(
            "Auto-discovery needs one Muse Glimmer 1.5 target and at least one matching draft under --models. Otherwise pass --target and --draft explicitly."
        )
    return targets[0], drafts


def hardware():
    import mlx.core as mx

    device = mx.device_info()
    return {
        "chip": device["device_name"],
        "memory_GiB": round(device["memory_size"] / 2**30),
        "macOS": platform.mac_ver()[0],
        "omlx": importlib.metadata.version("omlx"),
        "mlx": importlib.metadata.version("mlx"),
    }


def run_worker(a, draft, block, on_load, folder, index):
    command = [
        sys.executable,
        str(Path(__file__).with_name("worker.py")),
        str(a.target),
    ]
    if draft:
        command += [str(draft), "--block", str(block)]
    if on_load:
        command.append("--auto")
    command += [
        "--tokens",
        str(a.tokens),
        "--rounds",
        str(a.rounds),
        "--engine",
        a.engine,
    ]
    if a.prompts:
        command += ["--prompts", str(a.prompts.resolve())]
    log = folder / f"{index:02}.log"
    with log.open("w") as err:
        proc = subprocess.run(
            check=False,
            args=command,
            stdout=subprocess.PIPE,
            stderr=err,
            text=True,
            timeout=a.timeout,
            env={**os.environ, "HF_HUB_OFFLINE": "1", "HOME": str(folder / "sandbox")},
        )
    if proc.returncode:
        raise ValueError(f"Worker exit {proc.returncode}, see {log.name}")
    return [json.loads(s) for s in proc.stdout.splitlines() if s.startswith("{")]


def tune(a, folder, device, execute=run_worker):
    tasks = ["code", "json", "prose"]
    if a.prompts:
        obj = json.loads(a.prompts.read_text())
        if (
            not isinstance(obj, dict)
            or not obj
            or "warmup" in obj
            or not all(isinstance(s, str) and s.strip() for s in obj.values())
        ):
            raise ValueError(
                "Prompts must be a nonempty JSON object of strings without a warmup key"
            )
        tasks = list(obj)
    results = []
    report = {
        "hardware": device,
        "target": str(a.target),
        "objective": a.objective,
        "rounds": a.rounds,
        "tokens": a.tokens,
        "tasks": tasks,
        "results": results,
    }

    def save():
        (folder / "report.json").write_text(
            json.dumps(report, indent=2, allow_nan=False) + "\n"
        )

    plan = [(None, None, False)]
    for draft in a.draft:
        cfg = config(draft)
        if not cfg.get("dflash_config"):
            raise ValueError(f"Missing dflash_config: {draft}")
        for block in a.blocks:
            plan.append((draft, block, not bool(cfg.get("quantization"))))
    for index, (draft, block, auto) in enumerate(plan):
        label = f"{draft.name} block {block}" if draft else "Target only"
        print(f"[{index + 1}/{len(plan)}] {label}", flush=True)
        row = {"draft": str(draft) if draft else None, "block": block, "on_load": auto}
        results.append(row)
        try:
            samples = execute(a, draft, block, auto, folder, index)
            row.update(
                measure(
                    samples,
                    tasks,
                    a.rounds,
                    results[0]["signatures"] if draft else None,
                )
            )
            row["trials"] = samples[1:]
            acc = f" · {row['acceptance']:.1%} accepted" if draft else ""
            print(
                f"  {row['decode_tps']:.2f} tok/s · {row['seconds']:.2f} s · {row['peak_GB']:.2f} GB{acc}",
                flush=True,
            )
        except (ValueError, KeyError, subprocess.TimeoutExpired) as e:
            row["error"] = str(e)
            print("  Excluded:", e, flush=True)
            if draft is None:
                save()
                raise ValueError("Reference failed. No settings exported.") from e
        save()
    if not any("error" not in r for r in results[1:]):
        raise ValueError("All draft tests failed. No settings exported.")
    best = winner(results, a.objective)
    report["best_index"] = results.index(best)
    report["decode_speedup"] = best["decode_tps"] / results[0]["decode_tps"]
    save()
    (folder / "summary.md").write_text(markdown(report))
    (folder / "compare.html").write_text(chart(report))
    out = folder / "model_settings.example.json"
    out.write_text(json.dumps(settings(a.target.name, best), indent=2) + "\n")
    print(
        f"Best: {best['draft'] or 'target only'} · block {best['block']} · {report['decode_speedup']:.2f}x decode\nSettings: {out}"
    )
    return report


def main():
    p = argparse.ArgumentParser(
        description="Compare local oMLX DFlash drafts on Apple Silicon"
    )
    p.add_argument(
        "--auto", action="store_true", help="Discover Glimmer 1.5 folders in --models"
    )
    p.add_argument("--models", type=Path, default=Path.home() / ".omlx/models")
    p.add_argument("--target", type=Path)
    p.add_argument(
        "--draft",
        action="append",
        type=Path,
        help="Local DFlash draft folder. Repeat for more drafts.",
    )
    p.add_argument("--blocks", nargs="+", type=int, default=[4, 6, 8])
    p.add_argument("--engine", choices=["auto", "vlm", "batched"], default="auto")
    p.add_argument("--objective", choices=["speed", "latency"], default="speed")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--tokens", type=int, default=128)
    p.add_argument(
        "--timeout", type=int, default=900, help="Seconds per isolated worker"
    )
    p.add_argument("--prompts", type=Path)
    p.add_argument("--out", type=Path, help="New folder for results and logs")
    a = p.parse_args()
    if a.rounds < 1 or a.tokens < 8 or a.timeout <= 0 or min(a.blocks) < 2:
        p.error("Check rounds, token count (>=8), timeout and block size (>=2)")
    try:
        if a.auto:
            if a.target or a.draft:
                p.error("Use either --auto or explicit folders")
            a.target, a.draft = discover(a.models.expanduser())
        if not a.target or not a.draft:
            p.error("Provide --auto or --target and --draft")
        a.target = a.target.expanduser().resolve()
        config(a.target)
        a.draft = list(dict.fromkeys(d.expanduser().resolve() for d in a.draft))
        a.blocks = list(dict.fromkeys(a.blocks))
        device = hardware()
        print(device, flush=True)
        folder = (
            a.out or Path(datetime.datetime.now().strftime("autotune-%Y%m%d-%H%M%S-%f"))
        ).resolve()
        folder.mkdir(parents=True, exist_ok=False)
        (folder / "sandbox").mkdir()
        print("Results:", folder, flush=True)
        tune(a, folder, device)
    except (
        ValueError,
        OSError,
        ImportError,
        importlib.metadata.PackageNotFoundError,
    ) as e:
        p.exit(1, f"AutoTune: {e}\n")


if __name__ == "__main__":
    main()
