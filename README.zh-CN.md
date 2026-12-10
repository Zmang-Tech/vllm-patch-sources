# 面向摩尔线程 M1000 SoC 的 vLLM 补丁源码仓库

<p align="center">
  <a href="README.md">English</a> ·
  <b>简体中文</b> ·
  <a href="docs/INSTALL.md">安装</a> ·
  <a href="docs/PATCHES.md">补丁</a> ·
  <a href="docs/MODELS.md">模型</a> ·
  <a href="docs/BUILD.md">构建</a> ·
  <a href="docs/RELEASE.md">发布</a>
</p>

<p align="center">
  <a href="https://github.com/Zmang-Tech/vllm-patch-sources/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Zmang-Tech/vllm-patch-sources/actions/workflows/ci.yml/badge.svg?branch=vllm-patch-for-mthreads-m1000-soc"></a>
  <a href="https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.0.2"><img alt="Release" src="https://img.shields.io/badge/release-vllm--m1000--soc--patch--v0.0.2-blue"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.10-blue">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux%20aarch64-lightgrey">
  <img alt="Backend" src="https://img.shields.io/badge/backend-MUSA%205.2.0-green">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-yellow.svg"></a>
</p>

本仓库是面向**摩尔线程 M1000 SoC 开发板**的 vLLM / vLLM-Omni 补丁与构建工作区：
把厂商源码、板级适配补丁、预编译 `aarch64` wheel 包以及经过验证的多阶段模型部署
配置集中在一个仓库里，使一块开发板可以从同一个带 tag 的发布版本完成部署。

当前发布版本线为 `vllm-m1000-soc-patch-v0.0.2`，位于分支
[`vllm-patch-for-mthreads-m1000-soc`](https://github.com/Zmang-Tech/vllm-patch-sources/tree/vllm-patch-for-mthreads-m1000-soc)。

## 仓库内容

| 目录 | 说明 |
| --- | --- |
| [`patches/`](patches/README.md) | 板级适配补丁：MATE、vLLM、vLLM-Omni 共 5 个，每个补丁都基于固定的上游版本生成 |
| [`source_codes/`](source_codes/README.md) | 构建所用的厂商源码快照（MATE `v0.2.7`、vLLM-MUSA `v0.28.0-dev` 及其内置 vLLM `v0.28.0`、已包含板级补丁的 vLLM-Omni `v0.28.0`）；压缩包作为发布附件提供 |
| [`wheel/`](wheel/README.md) | 面向 MUSA / `aarch64` / CPython 3.10 的预编译 wheel 包，附 `SHA256SUMS` |
| [`models/`](models/README.md) | 经过验证的部署配置与启动脚本（目前为 Qwen3-TTS VoiceDesign） |
| [`assets/`](assets/) | 文档中使用的图片 |
| [`scripts/`](scripts/) | 源码下载、打补丁、构建、打包与发布脚本 |
| [`docs/`](docs/) | 安装、补丁、模型、构建、发布文档 |
| `.github/workflows/` | CI（校验与发布打包）以及手动触发的源码校验工作流 |

### 整体流程

```mermaid
flowchart LR
    subgraph Upstream["上游厂商源码"]
        M["MATE v0.2.7"]
        V["vLLM v0.28.0<br/>（内置于 vLLM-MUSA）"]
        O["vLLM-Omni v0.28.0"]
        MU["vLLM-MUSA v0.28.0-dev"]
    end
    subgraph Patch["板级适配（本仓库）"]
        P["patches/<br/>mate · vllm · vllm_omni"]
    end
    subgraph Build["wheel 构建（MUSA aarch64，CPython 3.10）"]
        W["wheel/*.whl<br/>mate · vllm · vllm_musa · vllm_omni"]
    end
    subgraph Board["M1000 MQ50（MP22，16 GiB）"]
        S["vllm-omni serve<br/>Qwen3-TTS VoiceDesign"]
    end
    M --> P
    V --> P
    O --> P
    MU --> W
    P --> W
    W --> S
```

## 已验证的软硬件配置

| 项目 | 取值 |
| --- | --- |
| 开发板 | 摩尔线程 **M1000 MQ50**（MP22），`mtgpu` / `mt-igpu`，**16 GiB 统一内存** |
| CPU / 系统 | Linux `aarch64`，Ubuntu 22.04 用户态 |
| MUSA 栈 | MUSA **5.2.0**，PyTorch / `torch_musa` **2.11.0.post2**，`torchada` 0.1.95 |
| Python | CPython **3.10** |
| 推理引擎 | vLLM `0.28.1.dev0`、vLLM-MUSA 插件 `0.1.28`、vLLM-Omni `0.28.0+musa`、MATE `0.2.7` |
| 验证负载 | Qwen3-TTS VoiceDesign，两阶段 talker → code2wav，`TRITON_ATTN`，`enforce_eager` |

### 实测记录（Qwen3-TTS VoiceDesign）

![M1000 SoC 开发板上 vLLM-Omni Qwen3-TTS VoiceDesign 的请求统计日志](assets/qwen3_tts_voice_design_omni.png)

上图是开发板上一次 `POST /v1/audio/speech` 请求的服务端日志（VoiceDesign 模型，
`stream=false`）：

* 返回 **13.44 秒**、24 kHz 音频（322,560 帧），WAV 响应 **645,164 字节**
* 首个请求端到端 **102.4 秒**（含预热/编译），stage 0 TTFT 662.6 ms，stage 1 TTFT 1,253.6 ms
* `http://127.0.0.1:7070/v1/audio/speech` 返回 HTTP 200
* 在 16 GiB 统一内存预算内，两个阶段均可稳定运行，对应配置已提交在
  [`models/`](models/README.md)

## 快速开始

### 1. 获取发布附件

```bash
export RELEASE_TAG=vllm-m1000-soc-patch-v0.0.2
git clone --branch vllm-patch-for-mthreads-m1000-soc \
  https://github.com/Zmang-Tech/vllm-patch-sources.git
cd vllm-patch-sources
git checkout "${RELEASE_TAG}"          # 该 tag 的归档中同样包含 wheel/
```

下载源码压缩包（体积过大，未提交进 git）：

```bash
./scripts/fetch_sources.sh             # 下载到 source_codes/*.tar.gz 并校验 SHA256SUMS
```

也可以直接使用 GitHub CLI 从 Release 页面下载全部产物：

```bash
gh release download "${RELEASE_TAG}" --repo Zmang-Tech/vllm-patch-sources
```

### 2. 在开发板上安装 wheel

MUSA PyTorch 栈（`torch` / `torch_musa` 2.11.0.post2，MUSA 5.2.0）需要已经安装并在
当前镜像中可见，然后按以下顺序安装 4 个 wheel，务必使用 `--no-deps`：

```bash
python -m pip install --no-deps ./wheel/mate-0.2.7-py3-none-any.whl
python -m pip install --no-deps ./wheel/vllm-0.28.1.dev0+g2cf0a6915.d20261209.empty-cp310-cp310-linux_aarch64.whl
python -m pip install --no-deps ./wheel/vllm_musa-0.1.28-cp310-cp310-linux_aarch64.whl
python -m pip install --no-deps ./wheel/vllm_omni-0.28.0+musa-py3-none-any.whl

cd wheel && sha256sum -c SHA256SUMS && cd ..
python -c "from vllm_musa import musa_platform_plugin; print('MUSA plugin loaded')"
```

依赖前置条件、环境变量与排错细节见 [`docs/INSTALL.md`](docs/INSTALL.md)。

### 3. 启动模型服务

```bash
export MUSA_VISIBLE_DEVICES=0
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_PLUGINS=musa,musa_custom_ops
export VLLM_OMNI_SNAKE_TRITON=0      # 对应补丁 vllm_omni/0003：让 Snake 小算子走 eager

cd models/configs/Qwen3-TTS-VoiceDesign
# 先修改 run_tts.sh 中的模型路径，然后：
bash run_tts.sh
```

服务默认监听 `http://0.0.0.0:7070`，提供 vLLM-Omni 的 OpenAI 兼容接口。合成长文本：

```bash
curl -s http://127.0.0.1:7070/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{
        "model": "VoiceDesign",
        "input": "你好，这是来自 M1000 SoC 开发板的声音。",
        "response_format": "wav"
      }' --output hello.wav
```

音色设计相关字段（音色描述 / 参考音频）取决于具体 checkpoint 版本，实测使用的请求
结构见 [`docs/MODELS.md`](docs/MODELS.md)。

部署配置、实测所用的覆盖参数与延迟预期见 [`docs/MODELS.md`](docs/MODELS.md)。

### 4. 手动打补丁（可选）

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check   # 只检查不修改
./scripts/apply_patches.sh --src-dir ./src           # 应用缺失的补丁
```

每个补丁的目标上游版本及其对仓库内源码快照的适用状态，见
[`patches/README.md`](patches/README.md) 与 [`docs/PATCHES.md`](docs/PATCHES.md)。
脚本是幂等的，并会在需要时自动从仓库自带的 vLLM-Omni 克隆中检出 `v0.28.0` tag。

### 5. 重新构建 wheel（可选）

仓库内的 wheel 即为准产物；如需重新构建，需要厂商 MUSA 工具链，详见
[`docs/BUILD.md`](docs/BUILD.md) 与 `./scripts/build_wheels.sh --help`。

## 补丁一览

| 补丁 | 作用位置 | 解决的问题 |
| --- | --- | --- |
| [`mate/0001-mha-interface-mutlass-backend.patch`](patches/mate/0001-mha-interface-mutlass-backend.patch) | `mate/mha_interface.py` | MP22 板卡上把 MATE 注意力后端固定为 `mutlass`，因为 `mubin` 需要 MP31 |
| [`vllm/0001-triton-attn-musa-native-kv-cache.patch`](patches/vllm/0001-triton-attn-musa-native-kv-cache.patch) | `vllm/v1/attention/backends/triton_attn.py` | 改用 MUSA 原生 reshape-and-cache 算子，MP22 驱动会拒绝 Triton 版本 |
| [`vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch`](patches/vllm_omni/0001-qwen3-tts-code2wav-skip-primary-checkpoint.patch) | `qwen3_tts_code2wav.py` | 加载 decoder 时不再遍历 3.57 GiB 的 talker checkpoint 生成器 |
| [`vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch`](patches/vllm_omni/0002-qwen3-code-predictor-enforce-eager.patch) | `qwen3_code_predictor.py` | 让 code predictor 遵守 `--enforce-eager`，避免第二份 Dynamo/Inductor 工作集 |
| [`vllm_omni/0003-snake-activation-tl-and-eager-env.patch`](patches/vllm_omni/0003-snake-activation-tl-and-eager-env.patch) | `snake_activation.py` | 在模块级导入 `triton.language`，并提供 `VLLM_OMNI_SNAKE_TRITON=0` 开关 |

## 发布与版本管理

| 项目 | 取值 |
| --- | --- |
| 分支 | `vllm-patch-for-mthreads-m1000-soc` |
| 发布 tag | `vllm-m1000-soc-patch-v0.0.2` |
| tag 归档 | `vllm-m1000-soc-patch-v0.0.2.zip`（包含 `wheel/*.whl`、补丁、模型配置与文档） |
| Release 页面 | <https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.0.2> |

Release 中附带 4 个 wheel、完整的 `vllm-m1000-soc-patch-v0.0.2.zip`、
`SHA256SUMS` 校验文件以及 3 个源码压缩包。命名规则与发布步骤见
[`docs/RELEASE.md`](docs/RELEASE.md)，`scripts/publish_release.py` 可自动完成发布。

`vllm-m1000-soc-patch-v0.0.2` 使用更新后的、已打补丁的厂商源码重新构建了全部
4 个 wheel（vLLM-Omni 源码包现在是已合入板级补丁的 `v0.28.0` 工作树，版本
`0.28.0+musa`）。此前的 `vllm-m1000-soc-patch-v0.0.1` tag 与 Release 保持不变以
保证可复现性，详见 [`CHANGELOG.md`](CHANGELOG.md)。

## 持续集成（CI）

| 工作流 | 触发方式 | 校验内容 |
| --- | --- | --- |
| [`ci.yml`](.github/workflows/ci.yml) | push / pull request | 仓库结构、README 与文档链接、wheel 元数据与校验和、补丁语法、YAML 配置、Shell 脚本，并构建发布包作为 artifact |
| [`release.yml`](.github/workflows/release.yml) | 推送 `vllm-m1000-soc-patch-*` tag | 重新校验、构建 `vllm-m1000-soc-patch-<version>.zip` 并发布 GitHub Release（包含 wheel） |
| [`verify-sources.yml`](.github/workflows/verify-sources.yml) | 手动触发 | 下载发布中的源码压缩包，验证补丁可正常应用 |

真正加载引擎、合成音频的运行时验证只能在 M1000 开发板上执行，因此
[`docs/MODELS.md`](docs/MODELS.md) 提供了手动验收流程。

## 仓库结构

```text
vllm-patch-sources/
├── assets/                      # 文档图片
├── docs/                        # 安装 / 补丁 / 模型 / 构建 / 发布文档
├── models/                      # 已验证的部署配置与启动脚本
├── patches/                     # 板级补丁（mate、vllm、vllm_omni）
├── scripts/                     # 下载 / 打补丁 / 构建 / 校验 / 打包 / 发布
├── source_codes/                # 源码快照说明 + SHA256SUMS
├── wheel/                       # 预编译 aarch64 wheel + SHA256SUMS
├── README.md                    # 英文版
├── README.zh-CN.md              # 本文件
├── CHANGELOG.md
├── LICENSE                      # MIT
└── .github/workflows/           # CI、发布与源码校验
```

## 常见问题

| 现象 | 可能原因 / 处理 |
| --- | --- |
| 解码时报 `Triton Error [MUSA]: invalid argument` | 缺少 `patches/vllm/0001`；MP22 上 Triton KV-cache 内核不可用 |
| 启动时 `mubin` / FMHA 失败 | MATE 选了 `mubin` 后端；应用 `patches/mate/0001`（MP22 需要 `mutlass`） |
| 启动时 `EngineDeadError` 或被内核 OOM kill | 16 GiB 统一内存下自动 KV pool 过大；保持 `kv_cache_memory_bytes` 固定（stage 0 为 64 MiB） |
| 首个 TTS 请求特别慢 | 正常现象，首请求包含编译/预热，后续请求复用图 |
| TTS 输出为空 / HTTP 400 | 确认 talker 阶段 `min_tokens: 2`（已包含在部署 YAML 中） |
| Snake 内核报 `NameError: tl` | 应用 `patches/vllm_omni/0003`，或设置 `VLLM_OMNI_SNAKE_TRITON=0` |
| pip 试图安装 CUDA 版 PyTorch | 安装这些 wheel 时必须加 `--no-deps`；PyTorch 栈请使用 MUSA 软件源 |

## 参与贡献

欢迎提交板级修复。补丁规范见 [`patches/README.md`](patches/README.md)，
发布流程见 [`docs/RELEASE.md`](docs/RELEASE.md)。新的部署配方请放到
`models/configs/<Model>/`，并附上实测数据。

## 许可证

本仓库使用 [MIT License](LICENSE)。Release 中的厂商源码与 wheel 保留各自许可证：
MATE、vLLM-MUSA 为 Apache-2.0，vLLM、vLLM-Omni 为 Apache-2.0，
PyTorch / `torch_musa` 为 BSD 风格许可证。再分发二进制前请核对这些许可证。

## 致谢

上游项目：[vLLM](https://github.com/vllm-project/vllm)、
[vLLM-Omni](https://github.com/vllm-project/vllm-omni)、
[vLLM-MUSA](https://github.com/MooreThreads/vllm-musa)、
[MATE](https://github.com/MooreThreads/mate)、
[torch_musa](https://github.com/MooreThreads/torch_musa)、
[torchada](https://github.com/MooreThreads/torchada)。
感谢摩尔线程与 vLLM 社区提供的 MUSA 软件栈。
