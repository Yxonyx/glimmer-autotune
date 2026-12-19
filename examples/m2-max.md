# Glimmer AutoTune

Apple M2 Max · 64 GiB · oMLX 0.8.7

Objective **speed** · 3 prompts · 1 round(s) · up to 128 output tokens

| Draft | Block | Decode (tok/s) | Total (s) | First token (s) | Accepted | Peak MLX (GB) |
|:--|--:|--:|--:|--:|--:|--:|
| Target only | — | 21.45 | 7.40 | 1.48 | — | 17.06 |
| Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit | 4 | 33.76 | 4.98 | 1.18 | 81.0% | 19.28 |
| Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit | 6 | 39.08 | 4.37 | 1.11 | 81.2% | 19.28 |
| **Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit (selected)** | 8 | 39.43 | 4.33 | 1.09 | 81.0% | 19.28 |
| Muse-Glimmer-1.5-30B-DFlash2-MLX-8bit | 4 | 33.27 | 4.91 | 1.08 | 81.0% | 20.61 |
| Muse-Glimmer-1.5-30B-DFlash2-MLX-8bit | 6 | 37.45 | 4.50 | 1.10 | 80.5% | 20.61 |
| Muse-Glimmer-1.5-30B-DFlash2-MLX-8bit | 8 | 37.68 | 4.50 | 1.13 | 81.6% | 20.61 |

Selected decode rate relative to target only **1.84×**. Excluded configurations: 0.

Rates and times are means of per-prompt medians after warm-up. Decode excludes the first streamed chunk. Total includes prompt processing. Peak MLX includes model loading. Acceptance is the pooled ratio of accepted to proposed tokens.

Short greedy runs check output agreement on these prompts only. Repeat close results before changing a server. The settings file is a merge example.
