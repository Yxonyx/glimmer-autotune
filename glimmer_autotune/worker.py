import argparse
import asyncio
import hashlib
import json
import logging
import re
import time
from pathlib import Path

import mlx.core as mx
from omlx.engine.batched import BatchedEngine
from omlx.engine.vlm import VLMBatchedEngine
from omlx.engine_core import get_mlx_executor
from omlx.model_settings import ModelSettings
from omlx.speculative.dflash import load_dflash_drafter
from omlx.utils.model_loading import dflash_batched_supported


class Acceptance(logging.Handler):
    def __init__(self):
        super().__init__()
        self.values = []

    def emit(self, record):
        m = re.search(
            r"MTP\[.*?\] finish=.*?cycles=(\d+).*?accept=(\d+)/(\d+)",
            record.getMessage(),
        )
        if m:
            self.values.append(tuple(map(int, m.groups())))


logging.basicConfig(level=logging.INFO)
prompts = {
    "warmup": "List five prime numbers.",
    "code": "Write a Python function for binary search on a sorted list of integers, with a docstring and tests. Output only Python.",
    "json": "Output only a JSON array with 20 objects, each with id, name and score fields. Use sequential ids and fictional names.",
    "prose": "Explain how a rainbow forms to a curious twelve-year-old in 200 words.",
}
parser = argparse.ArgumentParser(description="Glimmer 1.5 oMLX decode benchmark")
parser.add_argument("target", type=Path)
parser.add_argument("draft", type=Path, nargs="?")
parser.add_argument(
    "--auto", action="store_true", help="Quantize Meta BF16 assistant at load"
)
parser.add_argument("--rounds", type=int, default=3)
parser.add_argument("--block", type=int, default=8)
parser.add_argument("--tokens", type=int, default=128)
parser.add_argument("--engine", choices=["auto", "vlm", "batched"], default="auto")
parser.add_argument("--prompts", type=Path)
args = parser.parse_args()
if args.prompts:
    prompts = {"warmup": prompts["warmup"], **json.loads(args.prompts.read_text())}
cfg = json.loads((args.target / "config.json").read_text())
model_type = cfg["model_type"]
kind = args.engine
if kind == "auto":
    kind = (
        "vlm"
        if cfg.get("vision_config")
        or not dflash_batched_supported(model_type, "batched")
        else "batched"
    )
if not dflash_batched_supported(model_type, kind):
    parser.error(f"oMLX does not list DFlash for {model_type} on {kind}")
Engine = VLMBatchedEngine if kind == "vlm" else BatchedEngine
meter = Acceptance()
logging.getLogger().addHandler(meter)

if args.rounds < 1 or (args.auto and not args.draft):
    parser.error("Use positive rounds and supply a draft with --auto")
for path in (args.target, args.draft):
    if path and not (path / "config.json").is_file():
        parser.error(f"Missing config.json in {path}")
if (
    args.draft
    and bool(json.loads((args.draft / "config.json").read_text()).get("quantization"))
    == args.auto
):
    parser.error("Use --auto only for the unquantized BF16 assistant")


async def main():
    draft = str(args.draft.resolve()) if args.draft else None
    settings = ModelSettings(
        dflash_enabled=bool(draft),
        dflash_draft_model=draft,
        dflash_block_size=args.block,
        dflash_draft_quant_enabled=args.auto,
    )
    engine = Engine(str(args.target.resolve()), model_settings=settings)
    await engine.start()
    try:
        if draft:

            def load():
                return load_dflash_drafter(
                    draft,
                    engine.prepare_dflash_target(),
                    tokenizer=engine.tokenizer,
                    block_size=args.block,
                    quant_enabled=args.auto,
                )

            d = await asyncio.get_running_loop().run_in_executor(
                get_mlx_executor(), load
            )
            if d is None:
                raise RuntimeError("DFlash attachment failed")
            if d.block_size != args.block:
                raise RuntimeError(
                    f"Requested block {args.block} clamped to {d.block_size}"
                )
            engine.set_dflash_drafter(d)
        for label, prompt in list(prompts.items()) + list(prompts.items())[1:] * (
            args.rounds - 1
        ):
            text = engine.tokenizer.apply_chat_template(
                [{"role": "user", "content": prompt}],
                tokenize=False,
                add_generation_prompt=True,
                **({"reasoning_effort": "low"} if model_type == "muse_glimmer" else {}),
            )
            meter.values.clear()
            first = None
            start = time.perf_counter()
            async for out in engine.stream_generate(
                text,
                max_tokens=24 if label == "warmup" else args.tokens,
                temperature=0,
                top_p=1,
                skip_cache_store=True,
                bypass_prefix_cache=True,
            ):
                if first is None and out.completion_tokens:
                    first = time.perf_counter()
                    n = out.completion_tokens
            end = time.perf_counter()
            if first is None or out.completion_tokens <= n:
                raise RuntimeError("Too few tokens for a decode measurement")
            cycles, accepted, proposed = (
                meter.values[0] if len(meter.values) == 1 else (0, 0, 0)
            )
            print(
                json.dumps(
                    {
                        "task": label,
                        "engine": kind,
                        "cycles": cycles,
                        "accepted": accepted,
                        "proposed": proposed,
                        "ttft": first - start,
                        "tokens": out.completion_tokens,
                        "first_chunk": n,
                        "seconds": end - start,
                        "decode_tps": (out.completion_tokens - n) / (end - first),
                        "peak_GB": mx.get_peak_memory() / 1e9,
                        "digest": hashlib.sha256(out.text.encode()).hexdigest(),
                    }
                ),
                flush=True,
            )
    finally:
        await engine.stop()


asyncio.run(main())
