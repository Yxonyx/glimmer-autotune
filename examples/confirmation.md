# Glimmer AutoTune

Apple M2 Max · 64 GiB · oMLX 0.8.7

Objective **speed** · 3 prompts · 3 round(s) · up to 128 output tokens

| Draft | Block | Decode (tok/s) | Total (s) | First token (s) | Accepted | Peak MLX (GB) |
|:--|--:|--:|--:|--:|--:|--:|
| Target only | — | 21.65 | 7.02 | 1.14 | — | 17.06 |
| **Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit (selected)** | 6 | 36.27 | 4.78 | 1.26 | 80.9% | 19.28 |
| Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit | 8 | 32.02 | 5.46 | 1.45 | 81.2% | 19.28 |

Selected decode rate relative to target only **1.68×**. Excluded configurations: 0.

Rates and times are means of per-prompt medians after warm-up. Decode excludes the first streamed chunk. Total includes prompt processing. Peak MLX includes model loading. Acceptance is the pooled ratio of accepted to proposed tokens.

Short greedy runs check output agreement on these prompts only. Repeat close results before changing a server. The settings file is a merge example.

The target-only baseline switched from AC to battery mid-run. Both draft runs used battery, block 6 first. Treat the speedup relative to baseline as indicative only.
