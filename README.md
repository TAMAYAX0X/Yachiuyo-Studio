# Yachiuyo Studio

面向桌面陪伴与多模态协同的开源 AI 伴侣工作台（内置默认月见八千代 Live2D 模型与零样本语音参考切片）。

整合了 **双模态去人机味对话引擎**、**DSH 长短期记忆整理**、**本地微信语料风格学习 (Style-RAG)**、**7 段昼夜作息与主动陪伴状态机**、**Live2D Cubism 4 互动舞台**、**本地 GPT-SoVITS V2 语音合成**、**本地 ComfyUI 双引擎绘图与手脸精修**，以及 **原生 WebGL2 光学交互界面**。

---

## 核心特性

- **双模态活人感对话引擎（[companion/chat/engine.py](companion/chat/engine.py)）**
  - **日常闲聊态**：自动剥离冗长工具清单，搭配微信式分条短气泡连发（`||` 拆条）与内置 `natural-chat` 活人感规范，彻底摆脱“分点列方案 / 客服腔 / 强行二选一反问”。
  - **全能 Agent 工程态**：识别到代码、文件、终端、绘图、长期记忆、联网搜索或润色指令时，自动挂载 18 项工具与最多 12 步连续 ReAct 自主执行链路（支持修改前自动备份与 `.py` 语法回滚防自毁）。
- **记忆、情绪与个性化子系统（全部开源，不含作者私人记忆）**
  - **DSH 长短期记忆引擎（[companion/memory/manager.py](companion/memory/manager.py)）**：滑动窗口短期缓冲 + 候选记忆池 + SQLite 结构化长期记忆（`PREF` / `HABIT` / `EVENT` / `PROMISE` / `FACT` / `PROFILE`）。
  - **本地微信语料风格学习（[companion/memory/style_rag.py](companion/memory/style_rag.py)）**：纯本地离线导入 `.csv / .json / .txt` 聊天记录并自动脱敏，实时检索真人接话方式（已内置 25 组通用活人种子）。
  - **拟人化作息与主动关怀（[companion/plugins/proactive_companion.py](companion/plugins/proactive_companion.py)）**：7 段昼夜作息、精力变化曲线、前台窗口与单界面停留感知（WhaleVision）及免打扰静默保护（DND）。
  - **精选内置 Skills（[skills/](skills/)）**：内含 `natural-chat`（活人感伴侣口语）、`humanizer-zh`（中文去 AI 味润色）与 `de-ai-ui`（去 AI 味界面规范）。
- **开箱即用的 Live2D 与零样本声线资产**
  - 默认内置完整八千代 Live2D 模型（`models/Yachiyo/`），支持 60Hz 眼球追踪、互斥表情状态机、Web Audio 三频段口型同步与桌面独立置顶挂件。
  - 默认内置精选轻量化黄金参考切片（`voice_samples/yachiyo_ref_sentence1.wav`），配合 GPT-SoVITS V2 零样本推理即可还原声线，并内置语音前置净化器（自动剔除括号动作旁白、Emoji，并将日文台词中的英文专有名词转片假名防乱拼）。
- **本地绘图（ComfyUI）辅助安装助手与脱敏工作流**
  - 提供零依赖图形化安装程序（双击根目录 `一键安装本地绘图与语音助手.bat`），可自由勾选显卡类型、模型、国内高速镜像或海外官方源一键安装，并附全部官网手下网址。
  - 内置 5 份已清空提示词的 ComfyUI 工作流模板（[workflows/comfyui/](workflows/comfyui/)）与自研手脸自动精修节点（[custom_nodes/yachiyo_detailer.py](custom_nodes/yachiyo_detailer.py)）。

---

## 系统需求（System Requirements）

> 以下配置均按 **Windows 10 / 11 (64-bit) + Python 3.10+** 实测整理。不同功能模块均支持按需开关，请对照你想开启的档位查看硬件需求。

### 1. 基础陪伴版（云端对话 + Live2D + 记忆系统 + 微信语料 Style-RAG）

| 项目 | 最低配置 | 推荐配置 |
| :--- | :--- | :--- |
| **操作系统** | Windows 10 (64-bit) | Windows 10 / 11 (64-bit) |
| **处理器 (CPU)** | Intel Core i3 / AMD Ryzen 3（双核四线程） | Intel Core i5 / AMD Ryzen 5 及以上（四核及以上） |
| **内存 (RAM)** | 4 GB RAM | 8 GB RAM 及以上 |
| **显卡 (GPU)** | 支持 WebGL2 的任意核显（可关闭背景光效降载） | 支持硬件 WebGL2 加速的核显或独显（Live2D 60Hz + 光学动效满帧） |
| **存储空间** | 需要 500 MB 可用空间 | 需要 2 GB SSD 可用空间 |
| **网络环境** | 宽带互联网连接（用于调用云端大模型 API） | 稳定宽带连接（可选内置隔离代理沙盒） |

---

### 2. 本地语音版（基础版 + GPT-SoVITS V2 零样本声线）

| 项目 | 最低配置 | 推荐配置 |
| :--- | :--- | :--- |
| **操作系统** | Windows 10 (64-bit) | Windows 10 / 11 (64-bit) |
| **处理器 (CPU)** | 四核 CPU（纯 CPU 推理单句约 3~6 秒） | 六核及以上 CPU（Intel i5 / AMD Ryzen 5+） |
| **内存 (RAM)** | 8 GB RAM | 16 GB RAM |
| **显卡 (GPU)** | 核显（CPU 模式）或 GTX 1650 4GB（需设 `is_half: false`） | **NVIDIA RTX 2060 / 3060 及以上（6 GB+ VRAM，FP16 单句 < 1 秒）** |
| **存储空间** | 需要 6 GB 可用空间（含整合包与 V2 底模） | 需要 8 GB SSD 可用空间 |

---

### 3. 本地二次元绘图版（基础版 + ComfyUI · WAI-Illustrious v16 / SDXL）

| 项目 | 最低配置 | 推荐配置 |
| :--- | :--- | :--- |
| **操作系统** | Windows 10 (64-bit) | Windows 10 / 11 (64-bit) |
| **处理器 (CPU)** | 四核 CPU | 六核及以上 CPU |
| **内存 (RAM)** | 16 GB RAM | 32 GB RAM |
| **显卡 (GPU)** | **NVIDIA RTX 2060 / 3060 (8 GB VRAM)**（可跑 1K / 2K 精绘） | **NVIDIA RTX 3060 12GB / 4060 Ti 16GB / 4070 及以上（12 GB+ VRAM）** |
| **存储空间** | 需要 20 GB SSD 可用空间 | 需要 30 GB NVMe SSD 可用空间 |
| **附注** | 8 GB 显存建议出图时错峰使用，或调低分块尺寸 | 支持 2K 精绘 ~10 秒出图 + 4K 分块精绘与 YOLO 手脸自动精修 |

---

### 4. 全能顶配版（Z-Image-Turbo 6B 中文生字 + 4K 分块精绘 + 全模块常驻同开）

| 项目 | 最低配置 | 推荐配置 |
| :--- | :--- | :--- |
| **操作系统** | Windows 10 / 11 (64-bit) | Windows 11 (64-bit) |
| **处理器 (CPU)** | 六核 CPU（Intel i5 / AMD Ryzen 5） | 八核及以上 CPU（Intel i7 / AMD Ryzen 7 / AI Max 系列） |
| **内存 (RAM)** | 32 GB RAM | 32 GB ~ 64 GB RAM |
| **显卡 (GPU)** | **NVIDIA RTX 4060 Ti 16GB**（Z-Image 建议选 INT8/FP8 量化） | **NVIDIA RTX 3090 / 4090 / 5090 (24 GB+ VRAM)** 或 **AMD 32–40 GB+ 统一显存平台 (ROCm)** |
| **存储空间** | 需要 45 GB SSD 可用空间 | 需要 60 GB NVMe SSD 可用空间 |
| **附注** | 16 GB 显存建议按需启停 SoVITS 与 ComfyUI | 全高精度 BF16 8 步直出 + 4K 手脸精修 + 本地语音 + Live2D 同开无压力 |

---

### 按模型与功能档位速查表

| 功能 / 模型 | 最低显存 (VRAM) | 推荐显存 (VRAM) | 额外硬盘占用 | 适用场景 |
| :--- | :--- | :--- | :--- | :--- |
| **Studio 本体 + Live2D** | 核显即可 | 任意支持 WebGL2 显卡 | ~80 MB | 日常聊天、记忆、微信语料风格、B站漫游、桌面挂件 |
| **GPT-SoVITS V2 (本地语音)** | 0 GB (纯 CPU) / 4 GB | 6 GB+ (NVIDIA CUDA) | ~3.5 GB | 八千代零样本高保真日文/中文声线朗读 |
| **SDXL Base 1.0** | 8 GB | 12 GB+ | ~7 GB | 经典通用底模、快速测试绘图链路 |
| **WAI-Illustrious SDXL v16** | 8 GB | 12 GB+ | ~6.5 GB | 二次元角色立绘、日系插画精绘（1K / 2K / 4K 分块） |
| **4K 超分 + YOLO 手脸精修** | 8 GB | 12 GB+ | ~160 MB | 修复多指/五官模糊、4K 清晰度重绘 |
| **Z-Image-Turbo 6B (INT8/FP8)** | 12–16 GB | 16 GB+ | ~9 GB | 原生中文理解、真实摄影、精准海报汉字（8 步极速） |
| **Z-Image-Turbo 6B (BF16 全精度)** | 16–20 GB | 24 GB+ / 统一显存 | ~14.2 GB | 最高画质写实与中文海报生字（与 SoVITS 同开需 24 GB+） |

---

## 快速开始

### 1. 环境准备
- 操作系统：Windows 10 / 11（推荐）
- Python：**3.10+**

### 2. 安装核心依赖
```bash
git clone https://github.com/TAMAYAX0X/Yachiuyo-Studio.git
cd Yachiuyo-Studio
pip install -r requirements.txt
```

### 3. 初始化配置并填入你的 API Key
1. 复制配置模板：
   ```bash
   copy config.example.json config.json
   ```
   （或直接双击 `启动 Yachiuyo Studio.bat`，脚本会自动为你创建 `config.json`）
2. 启动后在界面右上角 **设置 → API 与代理** 中填入你自己的 DeepSeek / Gemini / OpenAI 兼容 API Key（仓库内不包含任何预设密钥）。

### 4. 启动 Studio
- **推荐**：直接双击根目录 `启动 Yachiuyo Studio.bat`
- **命令行**：
  ```bash
  python "Management Software.pyw"
  ```
- 浏览器访问：`http://127.0.0.1:18999`（桌面壳会自动拉起窗口）

---

## 本地语音与本地绘图配置指南

大体积引擎与模型权重（数 GB）未直接打入 Git 仓库，请直接双击根目录 **`一键安装本地绘图与语音助手.bat`**，或阅读对应详细教程：

- **本地语音（GPT-SoVITS V2 · 英伟达 NVIDIA 适配与拉取原作者仓库教程）**：[docs/GPT_SOVITS_NVIDIA_GUIDE.md](docs/GPT_SOVITS_NVIDIA_GUIDE.md)（同款 V2 完整预训练底模已归档至 [v1.0.0 Release](https://github.com/TAMAYAX0X/Yachiuyo-Studio/releases/tag/v1.0.0)）
- **本地绘图（ComfyUI 辅助安装程序、官网手动下载清单与工作流说明）**：[docs/COMFYUI_PAINT_GUIDE.md](docs/COMFYUI_PAINT_GUIDE.md)
- **人设、性格、记忆、微信语料风格与 Live2D 个性化自调指南**：[docs/CUSTOMIZATION_GUIDE.md](docs/CUSTOMIZATION_GUIDE.md)

---

## 仓库目录结构

```text
Yachiuyo-Studio/
├── Management Software.pyw             # 主启动器（带服务自检、开机引导、优雅下线）
├── 启动 Yachiuyo Studio.bat             # Windows 一键启动入口
├── 一键安装本地绘图与语音助手.bat         # 图形化模型/引擎下载与配置助手入口
├── config.example.json                 # 脱敏配置文件模板（首次运行自动复制为 config.json）
├── companion/                          # 后端核心引擎
│   ├── bridge.py                       # 18999 本地主网关与静态资源托管
│   ├── bootloader.py                   # 服务自检与启动引导界面
│   ├── desktop_shell.py                # 独立桌面置顶壳与托盘管理
│   ├── chat/engine.py                  # 双模态 ReAct 自主 Agent 与活人感闲聊引擎
│   ├── memory/manager.py               # DSH 长短期记忆管理 (SQLite)
│   ├── memory/style_rag.py             # 本地微信语料风格检索与脱敏导入 (Style-RAG)
│   ├── perception/                     # 前台窗口与硬件感知 (WhaleVision / SensorHub)
│   ├── plugins/                        # 主动陪伴、ComfyUI 桥接、B站漫游、隔离代理沙盒等插件
│   ├── routing/                        # 多大模型通道与代理路由 (Gemini / DeepSeek / OpenAI)
│   ├── tools/                          # 本机安全执行器与自动备份回滚护盾
│   └── voice/                          # GPT-SoVITS V2 客户端、语音净化器与离线兜底 TTS
├── studio/assets/                      # 前端工作台 (Obsidian Prism WebGL2 光学交互)
├── models/Yachiyo/                     # 内置默认八千代 Live2D Cubism 4 模型
├── voice_samples/                      # 内置默认八千代零样本黄金参考音频切片
├── skills/                             # 精选 AI 行为规范 (natural-chat / humanizer-zh / de-ai-ui)
├── workflows/comfyui/                  # 已清空提示词的 5 份标准 ComfyUI 工作流模板
├── custom_nodes/yachiyo_detailer.py    # 自研 ComfyUI 手部/脸部自动精修节点
├── configs/tts_infer_nvidia.yaml       # GPT-SoVITS V2 英伟达 CUDA 推荐推理配置
├── scripts/                            # NVIDIA 启动脚本与国内多线程模型下载脚本
├── tools/paint_installer_gui.py        # Tkinter 图形化辅助安装程序源码
└── docs/                               # 英伟达语音、本地绘图与个性化自调教程
```

---

## 开源声明

- `config.json` 与 `data/` 下的运行时数据不会被提交，首次运行请从 `config.example.json` 复制并填入你自己的 API Key。
- `studio/assets/libs/ripple-core.js` 源自开源项目 `RMvdesi/obsidian-prism`（GPL-3.0）。
- `skills/humanizer-zh` 源自开源项目 `op7418/Humanizer-zh`。
- 内置 Live2D 模型与参考音频仅供个人非商业学习与桌面陪伴交流使用，请勿用于任何商业盈利或侵犯版权用途。
