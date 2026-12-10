# MUSA SDK / clang compatibility shim

`musa_sdk/.musa_shim/` contains two headers that are overlaid on the MUSA SDK
include path when kernels are compiled from source with the MUSA (clang-based)
toolchain:

| File | Purpose |
| --- | --- |
| `.musa_shim/new` | Clang CUDA wrapper for `<new>`: provides the `__device__` placement/non-placement `new`/`delete` operators and retries the include when the CUDA-style macros are not defined yet |
| `.musa_shim/crt/host_defines.h` | Includes the MUSA SDK `crt/host_defines.h` and undefines `__noinline__` so host/device attributes compile with the wheel build's clang |

These are **build-time** shims only — installing the prebuilt wheelhouse does
not require them. They matter when rebuilding `vllm_musa` / MATE kernel
extensions with [`docs/BUILD.md`](../docs/BUILD.md):

```bash
# example: prepend the shim before the MUSA SDK headers
export CFLAGS="-I$(pwd)/musa_sdk/.musa_shim ${CFLAGS:-}"
export CXXFLAGS="-I$(pwd)/musa_sdk/.musa_shim ${CXXFLAGS:-}"
```

They were used for the kernel builds shipped in `vllm-m1000-soc-patch-v0.1.0`
and are kept in the repository so that the build environment is reproducible.
