# Model deployment configs

`models/configs/` holds end-to-end deployment recipes that were validated on
the M1000 board. Each recipe contains the vLLM-Omni **deploy config** (YAML,
multi-stage pipeline) and the exact **launch script** used for the validation
run. Model weights are *not* stored in this repository.

| Model | Path | Pipeline | Validated on |
| --- | --- | --- | --- |
| Qwen3-TTS VoiceDesign | [`configs/Qwen3-TTS-VoiceDesign/`](configs/Qwen3-TTS-VoiceDesign/) | talker (stage 0) → code2wav (stage 1), shared-memory chunk streaming | M1000 MQ50, 16 GiB unified memory |

## Qwen3-TTS VoiceDesign — low-memory (`qwen3_tts_lowmem.yaml`)

The config is tuned for a 16 GiB unified-memory `mt-igpu`:

* Stage 0 (talker): `max_model_len: 256`, `max_num_seqs: 2`,
  `kv_cache_memory_bytes: 64 MiB`, `enforce_eager: true`, prefix caching off.
  The KV pool is pinned because an auto-sized pool exhausts system RAM while the
  `mtgpu` driver maps page tables (`EngineDeadError` / kernel OOM kill).
* Stage 1 (code2wav): `max_num_batched_tokens: 2048`,
  `max_model_len: 4608`, `enforce_eager: true`; with `async_chunk: true` one
  left-context + chunk window (97 frames × 16 quantizers = 1552 tokens) is
  scheduled per step.
* Both stages share the `SharedMemoryConnector` with `codec_streaming: true`;
  `codec_left_context_frames: 72` must match the decoder sliding attention
  window. Chunk ramps are documented inline in the YAML as opt-in knobs.

### Launch

```bash
cd models/configs/Qwen3-TTS-VoiceDesign
# edit MODEL_PATH and the deploy-config path for your board
vllm-omni serve /path/to/Qwen3-TTS \
  --gpu_memory_utilization 0.7 \
  --stage-overrides '{"0": {"attention_backend": "TRITON_ATTN"}, "1": {"gpu_memory_utilization": 0.15}}' \
  --deploy-config ./qwen3_tts_lowmem.yaml \
  --host 0.0.0.0 --port 7070 \
  --stage-init-timeout 1200 --trust-remote-code --omni
```

The `run_tts.sh` in the same directory is the exact command used for the
validated run; it also exports `VLLM_OMNI_SNAKE_TRITON=0` (patch
`vllm_omni/0003`) to keep the Triton compiler out of memory on this board.

### Response timing

The validation run (see the screenshot in the top-level README) produced
`13.44 s` of 24 kHz audio (322,560 frames / 645,164 bytes WAV) in `102.4 s`
end-to-end on the 16 GiB board, with stage 0 TTFT `662.6 ms` and stage 1 TTFT
`1,253.6 ms`. First request includes compile/warm-up; subsequent requests are
lower.

## Adding a recipe

1. Create `models/configs/<Model>/` with the deploy YAML and a `run_*.sh`.
2. Keep machine-specific absolute paths out of the committed script where
   possible; document the values that must be edited in a comment block.
3. Record the board revision, MUSA driver/toolkit version and measured latency
   in the PR description and add the row to the table above.
