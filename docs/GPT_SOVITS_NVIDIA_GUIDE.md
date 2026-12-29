# GPT-SoVITS V2 本地语音配置指南（英伟达 NVIDIA CUDA 适配版）

本仓库已经内置了八千代当前使用的**零样本黄金参考音频切片**：
- 默认切片：`voice_samples/yachiyo_ref_sentence1.wav`（约 0.48 MB）
- 对应参考台词：`スワイプしようとしているそこな君、もう遅い時間だよ。今日は無理せずぐっすり寝ちゃおうね。`
- 引擎模式：**GPT-SoVITS V2 官方预训练零样本推理**（无需额外下载几百 MB 私有微调权重，直接用官方 V2 预训练底座 + 内置参考切片即可还原声线！）

由于完整 GPT-SoVITS 运行时与预训练模型总计约 2.6 GB，无法直接放入 Git 仓库，请按下方两种方式任选其一部署（英伟达 N 卡推理单句通常 **< 1 秒**，显存仅占 **2.5 GB** 左右）。

---

## 方案一（最省心推荐）：下载原作者官方 Windows NVIDIA 整合包

1. 前往原作者仓库 Releases 页面下载最新版 Windows 整合包（包含内置 Python、CUDA PyTorch 与预训练权重）：
   - 原作者 GitHub 仓库：https://github.com/RVC-Boss/GPT-SoVITS
   - 官方 Releases / 整合包下载页：https://github.com/RVC-Boss/GPT-SoVITS/releases
   - 官方完整中文文档（含国内网盘整合包链接）：https://www.yuque.com/baicaigongchang1145haoyuangong/ib3g1e
2. 将下载好的整合包解压到本仓库根目录下的 **`GPT-SoVITS/`** 文件夹中，确保目录结构如下：
   ```text
   Yachiuyo-Studio/
   ├── GPT-SoVITS/
   │   ├── api_v2.py
   │   ├── runtime/python.exe
   │   └── GPT_SoVITS/
   │       ├── configs/tts_infer.yaml
   │       └── pretrained_models/
   │           ├── chinese-roberta-wwm-ext-large/
   │           ├── chinese-hubert-base/
   │           └── gsv-v2final-pretrained/
   │               ├── s1bert25hz-5kh-longer-epoch=12-step=369668.ckpt
   │               └── s2G2333k.pth
   ```
3. 应用本仓库预置的 **NVIDIA CUDA 推理配置**：
   - 将本仓库的 `configs/tts_infer_nvidia.yaml` 复制覆盖到 `GPT-SoVITS/GPT_SoVITS/configs/tts_infer.yaml`；
   - **RTX 20 / 30 / 40 / 50 系显卡**：默认 `device: cuda`、`is_half: true` 即可满速 FP16 推理；
   - **GTX 16 系等不支持 FP16 的显卡**：用记事本打开 `configs/tts_infer_nvidia.yaml`，把 `is_half: true` 改成 `is_half: false`（防止推理出黑声/杂音）。
4. 启动语音服务：
   - 直接双击 **`scripts/start_sovits_nvidia.bat`**（自动在 `127.0.0.1:9880` 监听）；
   - 或者直接双击 `启动 Yachiuyo Studio.bat`，主启动器会自动检测并静默拉起 9880 语音服务。

---

## 方案二（手动拉取原作者仓库 + 配置 CUDA 环境）

如果你习惯自己管理 Python / Conda 环境，也可以直接从原作者仓库拉源码（或运行根目录 `一键安装本地绘图与语音助手.bat` 勾选 GPT-SoVITS 源码）：

```bash
# 1. 在 Yachiuyo-Studio 根目录下克隆原作者仓库
git clone https://github.com/RVC-Boss/GPT-SoVITS.git
cd GPT-SoVITS

# 2. 创建 Python 3.10 虚拟环境并安装 NVIDIA CUDA 版 PyTorch（以 CUDA 12.1 为例）
python -m venv .venv
.venv\Scripts\activate
pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121

# 3. 安装 GPT-SoVITS 依赖
pip install -r requirements.txt
```

### 手动下载 V2 预训练模型（推荐优先使用本仓库 Release 同款归档）
- **作者同款 V2 完整底模一键归档（推荐，防上游迭代找不到 V2）**：
  - Release 页面：https://github.com/TAMAYAX0X/Yachiuyo-Studio/releases/tag/v1.0.0
  - 附件名：`GPT-SoVITS-v2-pretrained-models.zip`（约 1.15 GB，下载后直接全部解压至 `GPT-SoVITS/GPT_SoVITS/pretrained_models/` 即可；也可在根目录「一键安装本地绘图与语音助手.bat」中直接勾选自动下载解压）
- **上游官方备用源**：
  - HuggingFace 官方源：https://huggingface.co/lj1995/GPT-SoVITS
  - 国内镜像（HF-Mirror）：https://hf-mirror.com/lj1995/GPT-SoVITS
  - ModelScope 魔搭社区：https://www.modelscope.cn/models/AI-ModelScope/GPT-SoVITS

将以下四个目录放到 `GPT-SoVITS/GPT_SoVITS/pretrained_models/` 下即可：
1. `gsv-v2final-pretrained/`（含 `s1bert25hz-5kh-longer-epoch=12-step=369668.ckpt` 和 `s2G2333k.pth`）
2. `chinese-roberta-wwm-ext-large/`
3. `chinese-hubert-base/`
4. `fast_langdetect/`（含 `lid.176.bin`）

---

## 与 Yachiuyo Studio 对接校验

1. 启动 `scripts/start_sovits_nvidia.bat`，看到终端出现 `Uvicorn running on http://127.0.0.1:9880` 即代表成功。
2. 在 Yachiuyo Studio 中打开 **设置 → 语音播报**：
   - API 地址保持 `http://127.0.0.1:9880`
   - 参考音频保持 `voice_samples/yachiyo_ref_sentence1.wav`（也可自行换成 `voice_samples/` 里的其他切片或你自己的 5~10 秒干净干声）
   - 点击测试合成，正常出声即大功告成。

> **关于语音净化**：[companion/voice/sovits.py](../companion/voice/sovits.py) 已内置前置文本净化器，会自动滤除括号动作旁白（如 `（笑）`）、Emoji 和 Markdown 符号，并将日文模式下的常见英文专有名词（如 `VRChat`、`ComfyUI`、`Live2D`、`AI`）自动转为自然日文片假名读音，避免乱拼字母和声线断层。
