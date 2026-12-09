# The Triton SnakeBeta kernel pulls in the Triton compiler (about 1 GiB on
# this board) for a tiny elementwise op; keep it on the eager path.
export VLLM_OMNI_SNAKE_TRITON=0

# Keep --gpu_memory_utilization 0.7 for stage-0 startup, but pin stage 1 back
# to its deploy-config value so the global flag doesn't double-reserve memory
# on the single 16 GiB shared-memory iGPU.
# M1000 MQ50 is MP22: mate's mubin FMHA needs MP31, and the Triton KV-cache
# reshape kernel is rejected by the MUSA driver, so stage 0 uses TRITON_ATTN
# with the native MUSA reshape_and_cache_flash path (patched in triton_attn.py).
vllm-omni serve \
    /root/Qwen3_TTS_Test/models/Qwen3-TTS \
    --gpu_memory_utilization 0.7 \
    --stage-overrides '{"0": {"attention_backend": "TRITON_ATTN"}, "1": {"gpu_memory_utilization": 0.15}}' \
    --deploy-config /root/Qwen3_TTS_Test/qwen3_tts_lowmem.yaml \
    --host 0.0.0.0 \
    --port 7070 \
    --stage-init-timeout 1200 \
    --trust-remote-code \
    --omni
