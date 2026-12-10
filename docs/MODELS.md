# Model deployment on the M1000 board

The `models/configs/` directory contains deploy configurations that were run on
the board. A config is a vLLM-Omni multi-stage deploy file (YAML) plus the
launch script used for the validation run.

The runtime is the offline Python 3.12 / MUSA 5.2.1 wheelhouse from release
`vllm-m1000-soc-patch-v0.1.0` — install it first with
[`INSTALL.md`](INSTALL.md) before starting a model.

## Available recipes

| Model | Directory | Stages | Status |
| --- | --- | --- | --- |
| Qwen3-TTS VoiceDesign | [`models/configs/Qwen3-TTS-VoiceDesign/`](../models/configs/Qwen3-TTS-VoiceDesign/) | talker (stage 0) → code2wav (stage 1), shared-memory chunk streaming | Verified, see screenshot in root README |

## 1. Prepare model weights

Download the Qwen3-TTS checkpoint to the board (Hugging Face or your internal
mirror) and point the launch script at the snapshot directory:

```text
/path/to/Qwen3-TTS/
├── config.json
├── speech_tokenizer/
├── *.safetensors            # talker checkpoint (the code2wav decoder lives in speech_tokenizer/)
└── …
```

The validated run used `/root/Qwen3_TTS_Test/models/Qwen3-TTS`. Keep model
weights on a volume with at least ~8 GiB free.

## 2. Review the deploy config

[`qwen3_tts_lowmem.yaml`](../models/configs/Qwen3-TTS-VoiceDesign/qwen3_tts_lowmem.yaml)
is tuned for a 16 GiB unified-memory `mt-igpu`. The comments in the file are the
authoritative reference; the important choices are:

| Setting | Value | Why |
| --- | --- | --- |
| `async_chunk` | `true` | Streams codec chunks between stages instead of materialising the full waveform buffer |
| `connector_of_shared_memory` | `SharedMemoryConnector`, `codec_streaming: true` | Zero-copy hand-off between stage 0 and stage 1 |
| `codec_chunk_frames` / `codec_left_context_frames` | `25` / `72` | Left context must match the decoder sliding attention window |
| stage 0 `max_model_len` / `max_num_batched_tokens` | `256` / `256` | Keeps prefill and KV pool small |
| stage 0 `kv_cache_memory_bytes` | `64 MiB` | Pins the KV pool: an auto-sized pool exhausts system RAM and the kernel OOM-kills the engine while the driver maps page tables |
| stage 0 `gpu_memory_utilization` | `0.42` | Init-time ceiling only; the KV pool is pinned above |
| stage 0 `enforce_eager`, `enable_prefix_caching` | `true`, `false` | No extra graph pools on this device |
| stage 0 `min_tokens` | `2` | Qwen3-TTS checkpoints can sample codec EOS on the first frame and return empty audio (HTTP 400) otherwise |
| stage 1 `max_num_batched_tokens` | `2048` | One left-context + chunk window (97 frames × 16 quantizers = 1552 tokens) per step |
| stage 1 `max_model_len` | `4608` | 256 talker frames × 16 quantizers + prompt margin |

The `platforms:` section keeps ROCm/NPU overrides for other deployments; they
are ignored on MUSA.

## 3. Launch the server

```bash
export MUSA_VISIBLE_DEVICES=0
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_PLUGINS=musa,musa_custom_ops
export VLLM_OMNI_SNAKE_TRITON=0

cd models/configs/Qwen3-TTS-VoiceDesign
# edit the two absolute paths in run_tts.sh first
bash run_tts.sh
```

`run_tts.sh` contains the exact command of the validated run:

```bash
vllm-omni serve /path/to/Qwen3-TTS \
  --gpu_memory_utilization 0.7 \
  --stage-overrides '{"0": {"attention_backend": "TRITON_ATTN"}, "1": {"gpu_memory_utilization": 0.15}}' \
  --deploy-config ./qwen3_tts_lowmem.yaml \
  --host 0.0.0.0 --port 7070 \
  --stage-init-timeout 1200 --trust-remote-code --omni
```

Notes:

* `--stage-overrides` is required: stage 0 must use `TRITON_ATTN` because the
  MATE FMHA/MUBIN path is unavailable on MP22 and the Triton KV-cache kernel is
  redirected to the native MUSA op by `patches/vllm/0001`. Stage 1 is pinned back
  to its deploy-config memory budget so the global `0.7` does not double-reserve.
* `--stage-init-timeout 1200` gives the code2wav stage enough time to load on the
  board; the first start is slow.
* Keep `--trust-remote-code` only for checkpoints you trust; it is required by
  the Qwen3-TTS model code.

## 4. Call the API

The server exposes the vLLM-Omni OpenAI-compatible API on port 7070.

```bash
curl -s http://127.0.0.1:7070/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{
        "model": "VoiceDesign",
        "input": "Hello from the M1000 SoC board.",
        "response_format": "wav"
      }' --output hello.wav
```

Voice-design specific fields (voice description / reference audio) depend on the
Qwen3-TTS checkpoint variant; see the Qwen3-TTS model card and
`vllm-omni serve --help` for the accepted request fields. The validated run used
`stream=false`; streaming is supported by the same endpoint.

Health check and stage inspection:

```bash
curl -s http://127.0.0.1:7070/health
curl -s http://127.0.0.1:7070/v1/models
```

## 5. Expected results and acceptance criteria

From the validated run (see the screenshot in the root README):

* first request: ~102 s end-to-end for 13.44 s of audio, 645,164-byte WAV,
  stage 0 TTFT 662.6 ms, stage 1 TTFT 1,253.6 ms
* both stages report `enforce_eager`-style execution and stay within 16 GiB
  unified memory; no kernel OOM kill
* HTTP 200 from `/v1/audio/speech`, audible 24 kHz WAV output

An acceptance run is: start the server with the committed config, wait for
`Application startup complete`, send one speech request, confirm HTTP 200 and
play the WAV. Keep the server log: the `[Overall Summary]`, `[StageRequestStats]`
and `[OmniTiming]` blocks are the numbers referenced above.

## 6. Tuning knobs

| Knob | Effect on this board |
| --- | --- |
| `kv_cache_memory_bytes` (stage 0) | Lower to save memory, raise carefully for longer prompts; keep the pool pinned |
| `max_num_batched_tokens` / `max_model_len` (stage 1) | Must cover one async chunk; keep divisible by `num_code_groups` (16) |
| `codec_chunk_frames` | Larger chunks → fewer hand-offs but more per-chunk latency; must stay aligned with the decoder sliding window |
| `codec_chunk_ramp` | Opt-in ramp of chunk sizes to smooth the first→steady chunk cliff; see the YAML comments |
| `gpu_memory_utilization` | Init-time ceiling only; overriding it per stage via `--stage-overrides` avoids double reservation |
| `VLLM_OMNI_SNAKE_TRITON` | `0` keeps the Triton SnakeBeta kernel off; `1` re-enables it (costs ~1 GiB of compiler memory) |

## 7. Adding a new model recipe

1. Create `models/configs/<Model>/` with the deploy YAML and `run_<model>.sh`.
2. Add the row to [`models/README.md`](../models/README.md) and this page.
3. Record board revision, driver/toolkit versions, model revision and measured
   latency in the PR, and attach the `[Overall Summary]` log block.
4. Add any new board-specific fix as a patch under `patches/` and reference it
   from the recipe.
