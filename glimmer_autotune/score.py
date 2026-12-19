"""Pure Python validation and aggregation, independent of Metal."""

import math
import statistics as st
from collections import Counter


def measure(rows, tasks, rounds, reference=None):
    if not rows or rows[0]["task"] != "warmup":
        raise ValueError("Missing warm-up")
    rows = rows[1:]
    if Counter(r["task"] for r in rows) != Counter({t: rounds for t in tasks}):
        raise ValueError("Missing or extra trials")
    signatures = {}
    for r in rows:
        t = r["task"]
        if not (
            r["tokens"] > r["first_chunk"] > 0
            and all(
                math.isfinite(r[k]) and r[k] > 0
                for k in ("decode_tps", "seconds", "peak_GB", "ttft")
            )
        ):
            raise ValueError(f"Invalid measurement: {t}")
        sig = [r["tokens"], r["digest"]]
        if sig != signatures.setdefault(t, sig) or (
            reference is not None and sig != reference.get(t)
        ):
            raise ValueError(f"Greedy output changed: {t}")
        if reference is not None and (
            r["cycles"] <= 0
            or r["proposed"] <= 0
            or not 0 <= r["accepted"] <= r["proposed"]
        ):
            raise ValueError(f"No valid DFlash verification telemetry: {t}")
        if reference is None and r["cycles"]:
            raise ValueError("Reference used speculation")

    def aggregate(key):
        return st.mean(st.median(r[key] for r in rows if r["task"] == t) for t in tasks)

    proposed = sum(r["proposed"] for r in rows)
    return {
        "decode_tps": aggregate("decode_tps"),
        "seconds": aggregate("seconds"),
        "ttft": aggregate("ttft"),
        "peak_GB": max(r["peak_GB"] for r in rows),
        "acceptance": sum(r["accepted"] for r in rows) / proposed if proposed else None,
        "signatures": signatures,
        "per_task": {
            t: st.median(r["decode_tps"] for r in rows if r["task"] == t) for t in tasks
        },
    }


def winner(results, objective):
    valid = [r for r in results if "error" not in r]
    if not valid or valid[0]["draft"] is not None:
        raise ValueError("No valid reference")
    return min(
        valid,
        key=lambda r: (
            r["seconds"] if objective == "latency" else -r["decode_tps"],
            r["peak_GB"],
        ),
    )


def settings(target, best):
    draft = best["draft"]
    row = {"dflash_enabled": bool(draft)}
    if draft:
        row.update(
            dflash_draft_model=draft,
            dflash_block_size=best["block"],
            dflash_draft_quant_enabled=best["on_load"],
        )
        if best["on_load"]:
            row.update(
                dflash_draft_quant_weight_bits=4, dflash_draft_quant_group_size=64
            )
    return {"version": 4, "models": {target: row}}
