"""Portable Markdown report with no absolute model paths."""

from pathlib import Path


def markdown(report):
    device = report["hardware"]
    chip = device.get("chip", "Unknown")
    lines = [
        "# Glimmer AutoTune",
        "",
        f"{chip} · {device.get('memory_GiB', '?')} GiB · oMLX {device.get('omlx', '?')}",
        "",
        f"Objective **{report['objective']}** · {len(report['tasks'])} prompts · {report['rounds']} round(s) · up to {report['tokens']} output tokens",
        "",
        "| Draft | Block | Decode (tok/s) | Total (s) | First token (s) | Accepted | Peak MLX (GB) |",
        "|:--|--:|--:|--:|--:|--:|--:|",
    ]
    failed = 0
    for i, r in enumerate(report["results"]):
        if "error" in r:
            failed += 1
            continue
        name = (
            Path(r["draft"]).name.replace("|", "\\|") if r["draft"] else "Target only"
        )
        if i == report["best_index"]:
            name = f"**{name} (selected)**"
        acceptance = "—" if r["acceptance"] is None else f"{r['acceptance']:.1%}"
        lines.append(
            f"| {name} | {r['block'] or '—'} | {r['decode_tps']:.2f} | {r['seconds']:.2f} | {r['ttft']:.2f} | {acceptance} | {r['peak_GB']:.2f} |"
        )
    lines.extend(
        [
            "",
            f"Selected decode rate relative to target only **{report['decode_speedup']:.2f}×**. Excluded configurations: {failed}.",
            "",
            "Rates and times are means of per-prompt medians after warm-up. Decode excludes the first streamed chunk. Total includes prompt processing. Peak MLX includes model loading. Acceptance is the pooled ratio of accepted to proposed tokens.",
            "",
            "Short greedy runs check output agreement on these prompts only. Repeat close results before changing a server. The settings file is a merge example.",
        ]
    )
    return "\n".join(lines) + "\n"
