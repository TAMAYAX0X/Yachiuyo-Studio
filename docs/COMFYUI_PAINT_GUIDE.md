# 本地绘图引擎（ComfyUI）安装与工作流使用指南

Yachiuyo Studio 内置了完整的 ComfyUI 多架构双引擎桥接（[companion/plugins/comfy_bridge.py](../companion/plugins/comfy_bridge.py)），支持：
- **二次元精绘**：WAI-Illustrious SDXL v16（1K / 2K / 4K 分块精绘 + YOLO 手脸自动精修）
- **写实与原生中文生字**：Z-Image-Turbo 6B（8 步极速出图）
- **视觉自检闭环**：出图后可由多模态视觉模型自动检查五指数量与线稿清晰度

由于 ComfyUI 本体与大模型权重动辄 6~20 GB，无法直接打包在 Git 仓库中。本仓库为你提供了 **图形化一键辅助安装程序** 与 **全部官方手下链接**（防脚本失效兜底）。

---

## 方式一：使用图形化一键辅助安装程序（推荐）

直接双击仓库根目录下的：
> **`一键安装本地绘图与语音助手.bat`**（源码位于 [tools/paint_installer_gui.py](../tools/paint_installer_gui.py)）

在界面中：
1. 选择你的显卡类型（**NVIDIA CUDA 推荐** / AMD / CPU）和下载线路（**国内推荐 ModelScope / HF-Mirror 高速直连**，海外选官方源）；
2. 指定 ComfyUI 安装目录（默认 `./ComfyUI` 或 `D:\ComfyUI`）；
3. 自由勾选你需要的模型与组件（例如只勾二次元主模型 + 4K 超分 + 手脸精修，或连同 Z-Image-Turbo 一起勾选）；
4. 点击 **「一键下载并安装已勾选项」**，程序会自动断点续传下载，并自动帮你同步本仓库的 **5 份脱敏工作流** 与 **自研手脸精修节点 `yachiyo_detailer.py`**；
5. 如果某个链接将来变动或拉取失败，每一项右侧都有 **「打开官网」** 按钮，点开即可手动下载。

---

## 方式二：手动从官网下载与安装（防脚本失效全清单）

### 1. 安装 ComfyUI 本体
- **GitHub 官方仓库**：https://github.com/comfyanonymous/ComfyUI
- **Windows 英伟达（NVIDIA）官方便携整合包（强烈推荐，解压即用无需配环境）**：https://github.com/comfyanonymous/ComfyUI/releases
- **ComfyUI Desktop 桌面版官网**：https://www.comfy.org/download

> 解压后建议把目录路径填进 Yachiuyo Studio 的 `config.json` 中 `"comfyui": { "dir": "你的ComfyUI路径" }`，或者在系统环境变量里设置 `COMFYUI_DIR`。

### 2. 模型文件与存放目录清单

| 模块 | 推荐文件名 | 应放置的目录（相对于 ComfyUI 根目录） | 国内高速源（ModelScope / HF-Mirror） | 海外官方源 |
| :--- | :--- | :--- | :--- | :--- |
| **二次元主模型** | `waiIllustriousSDXL_v160.safetensors` | `models/checkpoints/` | https://www.modelscope.cn/models/QWQ114514123/WAI-illustrious-SDXL-v16 | https://huggingface.co/WAI0731/WAI-NSFW-illustrious-SDXL |
| **写实/中文生字主模** | `z_image_turbo_bf16.safetensors` | `models/diffusion_models/` | https://www.modelscope.cn/models/Comfy-Org/z_image_turbo | https://huggingface.co/Comfy-Org/z_image_turbo |
| **Qwen3 语言编码器** | `qwen_3_4b.safetensors` | `models/text_encoders/` | 同上 (`split_files/text_encoders/`) | 同上 |
| **Z-Image VAE** | `ae.safetensors` | `models/vae/` | 同上 (`split_files/vae/`) | 同上 |
| **二次元 4K 超分** | `RealESRGAN_x4plus_anime_6B.pth` | `models/upscale_models/` | https://ghfast.top/https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth | https://github.com/xinntao/Real-ESRGAN/releases |
| **写实 4K 超分** | `4x-UltraSharp.pth` | `models/upscale_models/` | https://hf-mirror.com/Kim2091/UltraSharp | https://huggingface.co/Kim2091/UltraSharp |
| **手部精修检测** | `hand_yolov8s.pt` | `models/ultralytics/bbox/` | https://hf-mirror.com/Bingsu/adetailer | https://huggingface.co/Bingsu/adetailer |
| **脸部精修检测** | `face_yolov8m.pt` | `models/ultralytics/bbox/` | https://hf-mirror.com/Bingsu/adetailer | https://huggingface.co/Bingsu/adetailer |

### 3. 安装必备自定义节点
1. **4K 分块精绘节点 (`ComfyUI_UltimateSDUpscale`)**：
   - 官方仓库：https://github.com/ssitu/ComfyUI_UltimateSDUpscale
   - 克隆或解压到 `ComfyUI/custom_nodes/ComfyUI_UltimateSDUpscale/`
2. **本仓库自研手脸精修节点 (`yachiyo_detailer.py`)**：
   - 直接将本仓库的 `custom_nodes/yachiyo_detailer.py` 复制到 `ComfyUI/custom_nodes/`；
   - 若提示缺少 `ultralytics`，在 ComfyUI 的 Python 环境中执行 `pip install ultralytics`。

---

## 脱敏 ComfyUI 工作流模板说明

仓库 [workflows/comfyui/](../workflows/comfyui/) 中已附带 5 份编译好的干净工作流（**已彻底清空所有正面/负面提示词文本框，绝不含任何敏感词或作者私人词条**）：

1. `01_SDXL_Base_1.0_基础文生图.json` — SDXL 基础标准文生图流程
2. `02_WAI_Illustrious_二次元单图精绘.json` — 二次元竖向高精单图工作流
3. `03_WAI_Illustrious_多格分镜模板.json` — 连环画多格分镜编排模板
4. `04_WAI_Illustrious_4格竖向连环画模板.json` — 4 格竖向 A4 连环画工作流模板
5. `05_Z_Image_Turbo_中文写实API模板.json` — Z-Image-Turbo 6B 中文写实 8 步 API 模板

**使用方法**：
- 方式 A：点击辅助安装程序中的 **「同步脱敏工作流与精修节点」**，自动复制到 `ComfyUI/user/default/workflows/`；
- 方式 B：启动 ComfyUI（默认 `http://127.0.0.1:8188`），直接将上述 `.json` 文件拖入 ComfyUI 浏览器画布，在空的 `CLIPTextEncode` 文本框中填入你自己的画面描述词即可生成。
