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
  <a href="https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.1.1"><img alt="Release" src="https://img.shields.io/badge/release-vllm--m1000--soc--patch--v0.1.1-blue"></a>
  <img alt="Python" src="https://img.shields.io/badge/python-3.12-blue">
  <img alt="Platform" src="https://img.shields.io/badge/platform-Linux%20aarch64-lightgrey">
  <img alt="Backend" src="https://img.shields.io/badge/backend-MUSA%205.2.1-green">
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/badge/license-MIT-yellow.svg"></a>
</p>

本仓库是面向**摩尔线程 M1000 SoC 开发板**的**离线优先** vLLM / vLLM-Omni /
MUSA 软件栈补丁与构建工作区。每个发布版本同时提供厂商源码、板级补丁、已验证的
模型部署配置，以及一套**完整的 Python 3.12 离线 wheelhouse**——开发板无需联网，
解压一个 tag 包即可完成部署。

当前发布版本为 `vllm-m1000-soc-patch-v0.1.1`，位于分支
[`vllm-patch-for-mthreads-m1000-soc`](https://github.com/Zmang-Tech/vllm-patch-sources/tree/vllm-patch-for-mthreads-m1000-soc)。

## 仓库内容

| 目录 | 说明 |
| --- | --- |
| [`patches/`](patches/README.md) | 板级补丁：MATE、vLLM、vLLM-MUSA、vLLM-Omni 共 **9 个补丁 / 4 组** |
| [`source_codes/`](source_codes/README.md) | 厂商源码快照（MATE `v0.2.7`、vLLM-MUSA `v0.28.0-dev` 及内置 vLLM `v0.28.0`、vLLM-Omni `v0.28.0`）；压缩包作为发布附件 |
| [`wheel/`](wheel/README.md) | 完整离线 wheelhouse（206 个 wheel + `libs/`，865 MiB），wheel 本体通过 **Git LFS** 管理，另附 `SHA256SUMS` 清单；`git lfs pull` 可拉取本体，或直接使用 Release 的 tag 包 |
| [`requirements312.txt`](requirements312.txt)、[`constraints312.txt`](constraints312.txt) | Python 3.12 依赖清单与 torch/MUSA 栈版本约束 |
| [`musa_sdk/`](musa_sdk/) | 从源码编译内核时使用的 MUSA SDK / clang 兼容 shim（`new`、`crt/host_defines.h`） |
| [`models/`](models/README.md) | 已验证的 vLLM-Omni 部署配置与启动脚本 |
| [`assets/`](assets/) | 文档图片 |
| [`scripts/`](scripts/) | 源码下载、打补丁、打包、校验与发布脚本 |
| [`docs/`](docs/) | 安装、补丁、模型、构建、发布文档 |
| `.github/workflows/` | CI（校验）、tag 自动发布、源码/补丁校验工作流 |

### 交付方式

```mermaid
flowchart LR
    subgraph Repo["git 仓库（体积小）"]
        P["patches/（9 个）"]
        S["source_codes + SHA256SUMS"]
        M["models/ + docs/ + scripts/"]
        W["wheel/（Git LFS）+ 清单"]
    end
    subgraph Release["发布 vllm-m1000-soc-patch-v0.1.1"]
        B["tag 包 .zip：仓库 + 206 个 whl + libs（约 866 MiB）"]
        R["仓库包 .zip（仅文档/脚本）"]
        SRC["3 个厂商源码包"]
    end
    subgraph Board["M1000 MQ50（MP22，16 GiB）"]
        I["python3.12 -m pip --no-index --find-links wheel"]
        E["vllm-omni serve（Qwen3-TTS）"]
    end
    P --> B
    S --> SRC
    W --> B
    B --> I
    SRC --> P
    I --> E
```

## 已验证的软硬件配置

| 项目 | 取值 |
| --- | --- |
| 开发板 | 摩尔线程 **M1000 MQ50**（MP22），`mtgpu` / `mt-igpu`，**16 GiB 统一内存** |
| CPU / 系统 | Linux `aarch64`，Ubuntu 22.04 用户态 |
| MUSA 栈 | MUSA **5.2.1**（MP22），PyTorch / `torch_musa` **2.11.0.post1+musa5.2.1mp22**，`torchada` 0.1.95 |
| Python | CPython **3.12** |
| 加速库 | `triton_musa 3.2.0+musa5.2.1`、`flash_attn_3` / `flash_mla` / `flashinfer_python` / `sageattention` / `deep_gemm` `0.2.7+musa` |
| 推理引擎 | vLLM `0.28.1.dev0+g2cf0a6915.d20261210`（cp312）、vLLM-MUSA `0.1.28`（cp312）、vLLM-Omni `0.28.0+musa`、MATE `0.2.7` + `mate_mubin 0.2.7` |
| 验证负载 | Qwen3-TTS VoiceDesign，两阶段 talker → code2wav，`TRITON_ATTN`，`enforce_eager` |

### 实测记录（Qwen3-TTS VoiceDesign）

![M1000 SoC 开发板上 vLLM-Omni Qwen3-TTS VoiceDesign 的请求统计日志](assets/qwen3_tts_voice_design_omni.png)

上图为开发板上一次 `POST /v1/audio/speech` 请求的服务端日志（VoiceDesign，
`stream=false`），记录于使用相同部署配置的早期 CPython 3.10 栈：

* 返回 **13.44 秒**、24 kHz 音频（322,560 帧），WAV 响应 **645,164 字节**
* 首个请求端到端 **102.4 秒**（含预热/编译）；stage 0 TTFT 662.6 ms，stage 1 TTFT 1,253.6 ms
* `http://127.0.0.1:7070/v1/audio/speech` 返回 HTTP 200
* 在 16 GiB 统一内存预算内，两个阶段均可稳定运行，对应配置见 [`models/`](models/README.md)

## 快速开始

### 1. 获取发布包

```bash
export RELEASE_TAG=vllm-m1000-soc-patch-v0.1.1
git clone --branch vllm-patch-for-mthreads-m1000-soc \
  https://github.com/Zmang-Tech/vllm-patch-sources.git
cd vllm-patch-sources
git checkout "${RELEASE_TAG}"

# 离线可用包（约 866 MiB，包含完整 wheelhouse）
gh release download "${RELEASE_TAG}" --repo Zmang-Tech/vllm-patch-sources \
  --pattern "${RELEASE_TAG}.zip" --pattern "${RELEASE_TAG}.zip.sha256"
sha256sum -c "${RELEASE_TAG}.zip.sha256"
unzip "${RELEASE_TAG}.zip"
cd "${RELEASE_TAG}"

# 用于重新构建的厂商源码包是单独的附件
./scripts/fetch_sources.sh
```

### 2. 在开发板上离线安装

`wheel/` 中的 wheelhouse 覆盖 [`requirements312.txt`](requirements312.txt) 的全部依赖，
torch/MUSA 栈版本由 [`constraints312.txt`](constraints312.txt) 固定：

```bash
python3.12 -m pip install --no-index --find-links wheel -c constraints312.txt \
  torch==2.11.0.post1+musa5.2.1mp22 \
  torch_musa==2.11.0.post1+musa5.2.1mp22 \
  torchvision==0.26.0.post1+musa5.2.1mp22 \
  torchaudio==2.11.0+musa5.2.1mp22

python3.12 -m pip install --no-index --find-links wheel -c constraints312.txt \
  -r requirements312.txt

python3.12 -m pip install --no-index --find-links wheel --no-deps \
  mate-0.2.7-py3-none-any.whl mate_mubin-0.2.7-py3-none-any.whl \
  vllm-0.28.1.dev0+*.whl vllm_musa-0.1.28-*.whl vllm_omni-0.28.0+musa-py3-none-any.whl

python -c "from vllm_musa import musa_platform_plugin; print('MUSA plugin loaded')"
```

完整前置条件、可选的 `wheel/libs` `libstdc++` 配置与排错见
[`docs/INSTALL.md`](docs/INSTALL.md)。

### 3. 启动模型服务

```bash
export MUSA_VISIBLE_DEVICES=0
export VLLM_WORKER_MULTIPROC_METHOD=spawn
export VLLM_PLUGINS=musa,musa_custom_ops
export VLLM_OMNI_SNAKE_TRITON=0      # 让 Snake 小算子保持在 eager 路径

cd models/configs/Qwen3-TTS-VoiceDesign
# 先修改 run_tts.sh 中的模型路径，然后：
bash run_tts.sh
```

服务监听 `http://0.0.0.0:7070`，提供 vLLM-Omni 的 OpenAI 兼容接口：

```bash
curl -s http://127.0.0.1:7070/v1/audio/speech \
  -H "Content-Type: application/json" \
  -d '{
        "model": "VoiceDesign",
        "input": "你好，这是来自 M1000 SoC 开发板的声音。",
        "response_format": "wav"
      }' --output hello.wav
```

部署配置、实测覆盖参数与验收流程见 [`docs/MODELS.md`](docs/MODELS.md)。

### 4. 基于厂商源码重新构建（可选）

```bash
./scripts/fetch_sources.sh --extract ./src
./scripts/apply_patches.sh --src-dir ./src --check   # 只检查不修改
./scripts/apply_patches.sh --src-dir ./src           # 应用缺失的 2 个补丁
```

9 个补丁（4 组）的清单见 [`patches/README.md`](patches/README.md)。仓库内源码快照
已包含其中 7 个；`vllm_musa/0003` 与 `vllm_omni/0004` 由脚本应用。重新构建 wheel
需要厂商 MUSA 工具链，详见 [`docs/BUILD.md`](docs/BUILD.md)。

## 补丁一览

| 组 / 补丁 | 作用位置 | 解决的问题 |
| --- | --- | --- |
| `mate/0001` | `mate/mha_interface.py` | MP22 板卡：把 MATE 注意力后端固定为 `mutlass`（`mubin` 需要 MP31） |
| `vllm/0001` | `vllm/v1/attention/backends/triton_attn.py` | 改用 MUSA 原生 KV-cache reshape 算子（Triton 版本在 MP22 上被驱动拒绝） |
| `vllm_musa/0001` | `vllm_musa/model_executor/__init__.py` | 可选导入 Qwen3.5 GDN 内核（TileLang 缺失时不影响插件加载） |
| `vllm_musa/0002` | `vllm_musa/custom_op_modules.py` | 自定义算子预加载时跳过缺失的 TileLang 模块 |
| `vllm_musa/0003` | `pyproject.toml` | 允许 Python 3.12（`requires-python >=3.10,<3.13`） |
| `vllm_omni/0001` | `qwen3_tts_code2wav.py` | 加载 decoder 时不再遍历 3.57 GiB 的 talker checkpoint 生成器 |
| `vllm_omni/0002` | `qwen3_code_predictor.py` | 让 code predictor 遵守 `--enforce-eager` |
| `vllm_omni/0003` | `snake_activation.py` | 模块级导入 `triton.language`，支持 `VLLM_OMNI_SNAKE_TRITON=0` |
| `vllm_omni/0004` | `vllm_omni/diffusion/data.py` | 为 Python 3.10 提供 `StrEnum` 兼容实现 |

## 发布与版本管理

| 项目 | 取值 |
| --- | --- |
| 分支 | `vllm-patch-for-mthreads-m1000-soc` |
| 发布 tag | `vllm-m1000-soc-patch-v0.1.1` |
| 完整 tag 包 | `vllm-m1000-soc-patch-v0.1.1.zip`（约 866 MiB：仓库 + wheelhouse） |
| 仓库包 | `vllm-m1000-soc-patch-v0.1.1-repo.zip`（文档、补丁、脚本、清单） |
| Git 中的 wheelhouse | Git LFS：`wheel/*.whl` + `wheel/libs/`（约 865 MiB，`git lfs pull`） |
| Release 页面 | <https://github.com/Zmang-Tech/vllm-patch-sources/releases/tag/vllm-m1000-soc-patch-v0.1.1> |

此前的 `v0.0.1` / `v0.0.2` tag 已删除；`v0.1.0` 是唯一受支持的发布版本。wheel 本体
通过 **Git LFS** 管理（`wheel/*.whl`、`wheel/libs/`）：直接 `git clone` 得到的是 LFS
指针，需要执行 `git lfs pull --include='wheel/**'` 拉取 865 MiB 本体，或直接使用
Release 上的完整 tag 包。受版本管理的 [`wheel/SHA256SUMS`](wheel/SHA256SUMS)
清单是哈希的权威来源。发布步骤见 [`docs/RELEASE.md`](docs/RELEASE.md)。

## 持续集成（CI）

| 工作流 | 触发方式 | 校验内容 |
| --- | --- | --- |
| [`ci.yml`](.github/workflows/ci.yml) | push / pull request | 仓库结构、README 与文档链接、wheelhouse 清单与关键 wheel 元数据、补丁语法、YAML 配置、Shell 脚本，并构建仓库发布包 |
| [`release.yml`](.github/workflows/release.yml) | 推送 `vllm-m1000-soc-patch-*` tag | 重新校验，发布 GitHub Release（仓库包 + 校验清单） |
| [`verify-sources.yml`](.github/workflows/verify-sources.yml) | 手动触发 | 下载发布中的源码压缩包，验证全部 9 个补丁可正确应用 |

真正加载引擎、合成音频的运行时验证只能在 M1000 开发板上执行，验收流程见
[`docs/MODELS.md`](docs/MODELS.md)。

## 仓库结构

```text
vllm-patch-sources/
├── assets/                      # 文档图片
├── constraints312.txt           # wheelhouse 的 torch/MUSA 栈约束
├── requirements312.txt          # Python 3.12 依赖清单
├── docs/                        # 安装 / 补丁 / 模型 / 构建 / 发布文档
├── models/                      # 已验证的部署配置与启动脚本
├── musa_sdk/                    # MUSA SDK / clang 兼容 shim
├── patches/                     # 9 个板级补丁（mate、vllm、vllm_musa、vllm_omni）
├── scripts/                     # 下载 / 打补丁 / 打包 / 校验 / 发布
├── source_codes/                # 源码快照说明 + SHA256SUMS
├── wheel/                       # wheelhouse 清单 + 说明（二进制在 Release 中）
├── README.md                    # 英文版
├── README.zh-CN.md              # 本文件
├── CHANGELOG.md
├── LICENSE                      # MIT
└── .github/workflows/           # CI、发布与源码校验
```

## 常见问题

| 现象 | 可能原因 / 处理 |
| --- | --- |
| 离线安装时 `No matching distribution found` | 有依赖被解析到 wheelhouse 之外；使用 `--no-index --find-links wheel` 并带 `constraints312.txt` |
| `ImportError: GLIBCXX_3.4.xx not found` | 板卡系统 `libstdc++` 过旧；把 `wheel/libs` 加入 `LD_LIBRARY_PATH`（见 [`docs/INSTALL.md`](docs/INSTALL.md)） |
| 安装 vLLM-MUSA 报 `requires-python ==3.10.*` | 仍在使用旧 wheelhouse；v0.1.0 提供的是 cp312 的 `vllm_musa` |
| 解码时报 `Triton Error [MUSA]: invalid argument` | 缺少 `patches/vllm/0001` |
| 启动时 `mubin` / FMHA 失败 | MATE 选了 `mubin`；应用 `patches/mate/0001`（MP22 需要 `mutlass`） |
| 出现 Qwen3.5 GDN / TileLang 相关告警 | 未安装 TileLang 时的预期行为，插件会跳过这些内核（`vllm_musa/0001-0002`） |
| 启动时 `EngineDeadError` 或被内核 OOM kill | 16 GiB 统一内存下自动 KV pool 过大；保持 `kv_cache_memory_bytes` 固定（stage 0 为 64 MiB） |
| TTS 输出为空 / HTTP 400 | 确认 talker 阶段 `min_tokens: 2`（已包含在部署 YAML 中） |

## 参与贡献

欢迎提交板级修复。补丁规范见 [`patches/README.md`](patches/README.md)，发布流程见
[`docs/RELEASE.md`](docs/RELEASE.md)。新的部署配方请放到 `models/configs/<Model>/`
并附上实测数据。

## 许可证

本仓库使用 [MIT License](LICENSE)。Release 中的厂商源码与 wheel 保留各自的许可证：
MATE、vLLM-MUSA 为 Apache-2.0，vLLM、vLLM-Omni 为 Apache-2.0，
PyTorch / `torch_musa` 为 BSD 风格许可证。再分发二进制前请核对这些许可证。

## 致谢

上游项目：[vLLM](https://github.com/vllm-project/vllm)、
[vLLM-Omni](https://github.com/vllm-project/vllm-omni)、
[vLLM-MUSA](https://github.com/MooreThreads/vllm-musa)、
[MATE](https://github.com/MooreThreads/mate)、
[torch_musa](https://github.com/MooreThreads/torch_musa)、
[torchada](https://github.com/MooreThreads/torchada)。
