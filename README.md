# Glimmer AutoTune

Find a fast DFlash draft and block size for your Apple Silicon Mac. This local CLI runs oMLX in isolated processes, checks greedy output agreement and exports a settings snippet. It never writes to the running server's settings.

[Example M2 Max sweep](examples/m2-max.md) · [Download the interactive HTML report](https://raw.githubusercontent.com/Yxonyx/glimmer-autotune/main/examples/m2-max.html)

## M2 Max example

The one-round sweep selected the 4-bit draft at block 8 (39.43 tok/s), narrowly ahead of block 6 (39.08). A separate [three-round comparison](examples/confirmation.md) selected block 6 at 36.27 tok/s, versus 32.02 for block 8 and 21.65 for the target alone. The first sweep ran on AC. The Mac switched to battery during the follow-up target-only baseline, before either draft was tested. Both follow-up draft runs used battery power. The 8-token configuration ran last and slowed across rounds. The run order was fixed, so the results cannot isolate the effect of block size from changing system load. Repeat finalists in reverse order before treating a small lead as stable.

[27 timed trials](examples/confirmation.json) · Shiftedx QAD INT4 Vision MLX target at revision `4f1c891648233ddc07519403951a3f97a0742d1e` with the kaisers 4-bit draft. Local paths are replaced with model IDs. To repeat, pass the target and a single 4-bit draft with `--blocks 6 8 --rounds 3`.

## Quick start

Tested with Python 3.12, MLX 0.32.5 and [oMLX 0.8.7](https://github.com/jundot/omlx/tree/70b48f6a02321430db2276d0fd7d0454724db2a0). Clone the repository and install in a separate environment. The oMLX dependency is installed explicitly because the worker uses internal engine APIs.

```sh
git clone https://github.com/Yxonyx/glimmer-autotune.git
cd glimmer-autotune
uv venv --python 3.12
source .venv/bin/activate
uv pip install 'git+https://github.com/jundot/omlx.git@70b48f6a02321430db2276d0fd7d0454724db2a0'
uv pip install .
glimmer-optimize --auto --models /path/to/models --rounds 1
```

Auto discovery looks for a single Glimmer 1.5 target and DFlash drafts in direct subdirectories containing `Glimmer-1.5` in their names. The default root is `~/.omlx/models`. Download [the tested target](https://huggingface.co/Shiftedx/Muse-Glimmer-1.5-30B-QAD-INT4-Vision-MLX) and [4-bit](https://huggingface.co/kaisers/Muse-Glimmer-1.5-30B-DFlash2-MLX-4bit) or [8-bit](https://huggingface.co/kaisers/Muse-Glimmer-1.5-30B-DFlash2-MLX-8bit) drafts separately. This package contains no weights.

For other layouts or model families, explicitly pair a local target with its own trained assistants:

```sh
glimmer-optimize --target /path/to/target \
  --draft /path/to/4bit --draft /path/to/8bit \
  --blocks 4 6 8 --rounds 3 --tokens 128 --objective speed
```

The VLM and text adapters use oMLX's supported-model list. Only Muse Glimmer 1.5 on M2 Max has been exercised here. Other families are experimental. Use `--engine vlm` or `--engine batched` to override detection. Use trusted local safetensors checkpoints with a config.json and a chat template on the target. Each draft needs dflash_config. Drafts without MLX quantization metadata request oMLX's automatic 4-bit quantization. Use an unquantized BF16 assistant for that mode.

## Reading the results

- The default run is one warm-up per configuration, then three rounds of code, JSON and prose. Glimmer uses low reasoning. Each trial is greedy, capped at 128 generated tokens with prefix reuse disabled. Close other GPU workloads before comparing.
- Supply `--prompts my.json` for your own workload, for example `{"code":"Write a Python merge sort with tests."}`. Avoid one-word answers. Keep prompt files and logs private. Workers use offline Hugging Face mode.
- Speed ranks the mean of per-task median decode rates, excluding the first streamed chunk. Use `--objective latency` for elapsed time including prefill. The target alone can win. Check peak memory and acceptance separately.
- A draft must match the target's decoded text hashes and token counts on each trial. Missing verifier telemetry, clamped block sizes and changed answers exclude that configuration. These conservative checks can reject numerically different but usable models. A short test cannot prove general equivalence.
- Each worker gets 900 seconds by default. Change `--timeout` for larger workloads. Results go into a new directory, optionally named with `--out`. Open compare.html for an offline chart or read summary.md and report.json. The latter and worker logs can contain local paths.
- Merge only the selected model entry from model_settings.example.json into your oMLX settings. Match the target's directory name, verify the draft path and preserve other entries. Reload the target and look for verification cycles in the logs.

Run `python -m unittest discover -s tests` for scoring and discovery tests without MLX. Apache-2.0. Upstream models have their own licensing and usage terms.
