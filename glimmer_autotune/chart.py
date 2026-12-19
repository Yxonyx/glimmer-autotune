"""Static, offline comparison chart for a measured run."""

from html import escape
from pathlib import Path


def chart(report):
    device = report["hardware"]
    rows = [(i, r) for i, r in enumerate(report["results"]) if "error" not in r]
    best = report["results"][report["best_index"]]

    def name(r):
        if not r["draft"]:
            return "Target only"
        return escape(Path(r["draft"]).name) + f" · block {int(r['block'])}"

    metrics = [
        ("decode_tps", "Decode", "tok/s"),
        ("seconds", "Total time", "s"),
        ("ttft", "First token", "s"),
        ("peak_GB", "Peak MLX", "GB"),
    ]
    pages = []
    for field, label, unit in metrics:
        ordered = sorted(
            rows, key=lambda pair: pair[1][field], reverse=field == "decode_tps"
        )
        largest = max(r[field] for i, r in rows)
        lines = []
        for i, r in ordered:
            width = 100 * r[field] / largest
            selected = ' class="best"' if i == report["best_index"] else ""
            lines.append(
                f'<li{selected}><div>{name(r)}</div><b>{r[field]:.2f} {unit}</b><span><i style="width:{width:.3f}%"></i></span></li>'
            )
        pages.append(
            f'<section id="{field}" aria-label="{label}"><ol>{"".join(lines)}</ol></section>'
        )
    menu = "".join(
        f'<input type="radio" name="metric" id="m{k}" {"checked" if i == 0 else ""}><label for="m{k}">{title}</label>'
        for i, (k, title, _) in enumerate(metrics)
    )
    rules = "".join(f"#m{k}:checked ~ #{k} {{display:block}}" for k, _, _ in metrics)
    style = """
    *{box-sizing:border-box}body{margin:0;background:#101416;color:#f5f8ee;font:16px/1.45 system-ui,sans-serif}
    main{max-width:860px;margin:auto;padding:5vh 5vw}header{font-weight:600;display:flex;justify-content:space-between;flex-wrap:wrap;gap:6px;border-bottom:1px solid #435153;padding-bottom:16px}
    h1{font-size:clamp(38px,6vw,66px);letter-spacing:-.05em;line-height:1.04;margin:32px 0 14px}em,.best{color:#cdfb50;font-style:normal}p,footer{color:#b6c1bd}
    input{position:absolute;opacity:0;width:1px}label{cursor:pointer;display:inline-block;margin:4px 5px 4px 0;border-radius:20px;padding:7px 13px;background:#293235;font-size:14px}
    input:checked+label{color:#131617;background:#cdfb50}input:focus-visible+label{outline:2px solid white;outline-offset:3px}
    section{display:none}ol{list-style:none;padding:0}li{margin:19px 0;display:grid;grid-template-columns:1fr auto;gap:6px 12px;align-items:end}div{overflow-wrap:anywhere}b{font-variant-numeric:tabular-nums}span{grid-column:1/-1;background:#293235}i{height:8px;display:block;background:currentColor}footer{margin-top:32px;font-size:14px}
    """
    return f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Glimmer AutoTune · Results</title><style>{style}{rules}</style>
    <main><header>Glimmer AutoTune <small>{escape(device.get("chip", ""))} · {device.get("memory_GiB", "?")} GiB</small></header>
    <h1><em>{report["decode_speedup"]:.2f}×</em> decode speed</h1>
    <strong>{name(best)}</strong>
    <p>{len(report["tasks"])} prompts · {report["rounds"]} round(s) · up to {report["tokens"]} output tokens · {len(report["results"]) - len(rows)} excluded</p>
    {menu}{"".join(pages)}
    <footer>Green marks the selected configuration for {escape(report["objective"])}. Switching metrics changes the view only. Decode excludes the first chunk. Total time includes prompt processing. Bars use a separate scale per metric. Rates and times are means of per-prompt medians. Peak allocation includes model loading.</footer></main></html>"""
