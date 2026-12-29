# -*- coding: utf-8 -*-
"""
Yachiuyo Studio — 本地绘图 (ComfyUI) 与本地语音 (GPT-SoVITS) 图形化辅助安装助手
----------------------------------------------------------------------------
特点：
1. 仅使用 Python 标准库 (tkinter / urllib / zipfile / threading)，无需提前安装第三方包，双击即可打开
2. 自由勾选硬件平台 (NVIDIA CUDA / AMD / CPU)、下载线路 (国内高速镜像 / 海外官方) 与所需模型/组件
3. 一键自动下载安装、支持断点续传、自动同步本仓库脱敏工作流与自研手脸精修节点 yachiyo_detailer.py
4. 每一项均同时给出官方原始网址与备用镜像网址，防止脚本因链接变更失效时用户可直接手动去官网下载
"""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHUNK_BYTES = 1024 * 512  # 512KB 流式读写

# ============================================================================
# 组件与模型目录清单（含官方原始页面 URL + 直链/镜像下载源 + 目标落盘路径）
# ============================================================================
CATALOG = [
    {
        "id": "comfyui_core",
        "group": "核心引擎",
        "name": "ComfyUI 本体源码 (comfyanonymous/ComfyUI)",
        "size": "~15 MB (源码) / 整合包见官网",
        "default": True,
        "official_page": "https://github.com/comfyanonymous/ComfyUI/releases",
        "note": "若未装过 Python/PyTorch，推荐直接点右侧【打开官网】下载官方便携整合包 (Windows NVIDIA 一键解压即用)。",
        "action": "zip_repo",
        "urls": {
            "cn": "https://ghfast.top/https://github.com/comfyanonymous/ComfyUI/archive/refs/heads/master.zip",
            "global": "https://github.com/comfyanonymous/ComfyUI/archive/refs/heads/master.zip",
        },
        "target_root": "comfy",
    },
    {
        "id": "custom_nodes",
        "group": "核心引擎",
        "name": "4K 分块精绘节点 (UltimateSDUpscale) + 自研手脸精修节点 + 脱敏工作流",
        "size": "~2 MB",
        "default": True,
        "official_page": "https://github.com/ssitu/ComfyUI_UltimateSDUpscale",
        "note": "自动安装 UltimateSDUpscale，并同步本仓库 custom_nodes/yachiyo_detailer.py 与 workflows/comfyui/*.json。",
        "action": "nodes_and_workflows",
        "urls": {
            "cn": "https://ghfast.top/https://github.com/ssitu/ComfyUI_UltimateSDUpscale/archive/refs/heads/master.zip",
            "global": "https://github.com/ssitu/ComfyUI_UltimateSDUpscale/archive/refs/heads/master.zip",
        },
        "target_root": "comfy",
    },
    {
        "id": "wai_v16",
        "group": "绘图大模型",
        "name": "二次元主模型：WAI-Illustrious SDXL v16",
        "size": "~6.46 GB",
        "default": True,
        "official_page": "https://www.modelscope.cn/models/QWQ114514123/WAI-illustrious-SDXL-v16",
        "note": "日系插画与角色立绘首选（放入 ComfyUI/models/checkpoints/）。",
        "action": "model_files",
        "files": [
            {
                "rel_dest": os.path.join("models", "checkpoints", "waiIllustriousSDXL_v160.safetensors"),
                "ms_repo": "QWQ114514123/WAI-illustrious-SDXL-v16",
                "ms_path": "waiIllustriousSDXL_v160.safetensors",
                "hf_url": "https://huggingface.co/WAI0731/WAI-NSFW-illustrious-SDXL/resolve/main/waiNSFWIllustrious_v160.safetensors",
                "hf_mirror": "https://hf-mirror.com/WAI0731/WAI-NSFW-illustrious-SDXL/resolve/main/waiNSFWIllustrious_v160.safetensors",
            }
        ],
    },
    {
        "id": "z_image_turbo",
        "group": "绘图大模型",
        "name": "写实 / 中文生字三件套：Z-Image-Turbo 6B (UNet + Qwen3-4B + VAE)",
        "size": "~14.2 GB",
        "default": False,
        "official_page": "https://www.modelscope.cn/models/Comfy-Org/z_image_turbo",
        "note": "原生中文理解、真实摄影与海报汉字生成，8 步极速出图（建议 16GB+ 显存勾选）。",
        "action": "model_files",
        "files": [
            {
                "rel_dest": os.path.join("models", "vae", "ae.safetensors"),
                "ms_repo": "Comfy-Org/z_image_turbo",
                "ms_path": "split_files/vae/ae.safetensors",
                "hf_url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors",
                "hf_mirror": "https://hf-mirror.com/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors",
            },
            {
                "rel_dest": os.path.join("models", "text_encoders", "qwen_3_4b.safetensors"),
                "ms_repo": "Comfy-Org/z_image_turbo",
                "ms_path": "split_files/text_encoders/qwen_3_4b.safetensors",
                "hf_url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors",
                "hf_mirror": "https://hf-mirror.com/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors",
            },
            {
                "rel_dest": os.path.join("models", "diffusion_models", "z_image_turbo_bf16.safetensors"),
                "ms_repo": "Comfy-Org/z_image_turbo",
                "ms_path": "split_files/diffusion_models/z_image_turbo_bf16.safetensors",
                "hf_url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/diffusion_models/z_image_turbo_bf16.safetensors",
                "hf_mirror": "https://hf-mirror.com/Comfy-Org/z_image_turbo/resolve/main/split_files/diffusion_models/z_image_turbo_bf16.safetensors",
            },
        ],
    },
    {
        "id": "upscalers",
        "group": "画质增强",
        "name": "4K 超分模型：RealESRGAN_x4plus_anime_6B + 4x-UltraSharp",
        "size": "~84 MB",
        "default": True,
        "official_page": "https://huggingface.co/Kim2091/UltraSharp",
        "note": "配合 4K 分块精绘消除糊线（放入 ComfyUI/models/upscale_models/）。",
        "action": "model_files",
        "files": [
            {
                "rel_dest": os.path.join("models", "upscale_models", "RealESRGAN_x4plus_anime_6B.pth"),
                "hf_url": "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
                "hf_mirror": "https://ghfast.top/https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.2.4/RealESRGAN_x4plus_anime_6B.pth",
            },
            {
                "rel_dest": os.path.join("models", "upscale_models", "4x-UltraSharp.pth"),
                "hf_url": "https://huggingface.co/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.pth",
                "hf_mirror": "https://hf-mirror.com/Kim2091/UltraSharp/resolve/main/4x-UltraSharp.pth",
            },
        ],
    },
    {
        "id": "yolo_detailers",
        "group": "画质增强",
        "name": "手部 / 脸部自动精修检测模型 (YOLO BBox)",
        "size": "~72 MB",
        "default": True,
        "official_page": "https://huggingface.co/Bingsu/adetailer",
        "note": "专修二次元多指与五官细节（放入 ComfyUI/models/ultralytics/bbox/）。",
        "action": "model_files",
        "files": [
            {
                "rel_dest": os.path.join("models", "ultralytics", "bbox", "hand_yolov8s.pt"),
                "hf_url": "https://huggingface.co/Bingsu/adetailer/resolve/main/hand_yolov8s.pt",
                "hf_mirror": "https://hf-mirror.com/Bingsu/adetailer/resolve/main/hand_yolov8s.pt",
            },
            {
                "rel_dest": os.path.join("models", "ultralytics", "bbox", "face_yolov8m.pt"),
                "hf_url": "https://huggingface.co/Bingsu/adetailer/resolve/main/face_yolov8m.pt",
                "hf_mirror": "https://hf-mirror.com/Bingsu/adetailer/resolve/main/face_yolov8m.pt",
            },
        ],
    },
    {
        "id": "gpt_sovits_repo",
        "group": "本地语音",
        "name": "GPT-SoVITS V2 源码 (RVC-Boss/GPT-SoVITS) + 自动写入英伟达 CUDA 配置",
        "size": "~12 MB (源码；整合包见官网)",
        "default": False,
        "official_page": "https://github.com/RVC-Boss/GPT-SoVITS/releases",
        "note": "推荐英伟达用户先从右侧【打开官网】下载官方 Windows 整合包解压至 ./GPT-SoVITS，或勾选此项拉源码并写入 NVIDIA 配置。",
        "action": "sovits_setup",
        "urls": {
            "cn": "https://ghfast.top/https://github.com/RVC-Boss/GPT-SoVITS/archive/refs/heads/main.zip",
            "global": "https://github.com/RVC-Boss/GPT-SoVITS/archive/refs/heads/main.zip",
        },
        "target_root": "sovits",
    },
    {
        "id": "gpt_sovits_v2_weights",
        "group": "本地语音",
        "name": "同款 GPT-SoVITS V2 预训练底模包 (本仓库 v1.0.0 Release 备份)",
        "size": "~1.15 GB",
        "default": False,
        "official_page": "https://github.com/TAMAYAX0X/Yachiuyo-Studio/releases/tag/v1.0.0",
        "note": "包含作者同款 V2 底模、RoBERTa、HuBERT 与语种识别权重，自动解压至 GPT-SoVITS/GPT_SoVITS/pretrained_models/。",
        "action": "sovits_weights_zip",
        "urls": {
            "cn": "https://ghfast.top/https://github.com/TAMAYAX0X/Yachiuyo-Studio/releases/download/v1.0.0/GPT-SoVITS-v2-pretrained-models.zip",
            "global": "https://github.com/TAMAYAX0X/Yachiuyo-Studio/releases/download/v1.0.0/GPT-SoVITS-v2-pretrained-models.zip",
        },
    },
]


def build_opener(use_direct_cn: bool):
    if use_direct_cn:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    else:
        opener = urllib.request.build_opener()
    opener.addheaders = [("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64)")]
    return opener


def resolve_modelscope_url(repo: str, repo_path: str) -> str:
    opener = build_opener(use_direct_cn=True)
    dl_url = (
        f"https://www.modelscope.cn/api/v1/models/{repo}/repo"
        f"?Revision=master&FilePath={urllib.parse.quote(repo_path)}"
    )
    req = urllib.request.Request(dl_url, headers={"Range": "bytes=0-0"})
    with opener.open(req, timeout=25) as r:
        return r.geturl()


class InstallerApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Yachiuyo Studio — 本地绘图与语音模型辅助安装程序")
        self.root.geometry("920x740")
        self.root.minsize(840, 660)
        self.root.configure(bg="#0f1013")

        self.stop_flag = threading.Event()
        self.is_running = False
        self.vars = {}

        self.gpu_var = tk.StringVar(value="nvidia")
        self.mirror_var = tk.StringVar(value="cn")
        default_comfy = r"D:\ComfyUI" if os.path.isdir(r"D:\ComfyUI") else os.path.join(BASE_DIR, "ComfyUI")
        self.comfy_dir_var = tk.StringVar(value=default_comfy)
        self.sovits_dir_var = tk.StringVar(value=os.path.join(BASE_DIR, "GPT-SoVITS"))

        self._build_ui()

    def _build_ui(self):
        bg = "#0f1013"
        card = "#16181d"
        fg = "#f4f4f6"
        muted = "#9498a6"
        accent = "#4c8df6"

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except Exception:
            pass
        style.configure("Dark.Horizontal.TProgressbar", troughcolor="#1e2028", background=accent, thickness=10)

        # 顶栏
        top = tk.Frame(self.root, bg=bg, padx=20, pady=14)
        top.pack(fill="x")
        tk.Label(top, text="Yachiuyo Studio 辅助安装程序", font=("Microsoft YaHei UI", 14, "bold"), bg=bg, fg=fg).pack(anchor="w")
        tk.Label(
            top,
            text="按需勾选本地绘图 (ComfyUI) 与本地语音 (GPT-SoVITS) 组件后点击一键下载；每一项均附带官方网址，脚本失效时可随时手动去官网获取。",
            font=("Microsoft YaHei UI", 9),
            bg=bg,
            fg=muted,
        ).pack(anchor="w", pady=(3, 0))

        # 参数配置区
        cfg = tk.Frame(self.root, bg=card, padx=14, pady=12, highlightbackground="#262934", highlightthickness=1)
        cfg.pack(fill="x", padx=20, pady=(0, 10))

        row1 = tk.Frame(cfg, bg=card)
        row1.pack(fill="x", pady=(0, 8))
        tk.Label(row1, text="显卡类型:", bg=card, fg=fg, font=("Microsoft YaHei UI", 9, "bold")).pack(side="left")
        for label, val in [("NVIDIA CUDA (推荐)", "nvidia"), ("AMD ROCm / DirectML", "amd"), ("纯 CPU", "cpu")]:
            tk.Radiobutton(
                row1, text=label, variable=self.gpu_var, value=val,
                bg=card, fg=fg, selectcolor="#1f222b", activebackground=card, activeforeground=fg,
                font=("Microsoft YaHei UI", 9),
            ).pack(side="left", padx=(10, 4))

        tk.Label(row1, text="   下载线路:", bg=card, fg=fg, font=("Microsoft YaHei UI", 9, "bold")).pack(side="left", padx=(14, 0))
        for label, val in [("国内高速镜像 (ModelScope / HF-Mirror)", "cn"), ("海外官方直连", "global")]:
            tk.Radiobutton(
                row1, text=label, variable=self.mirror_var, value=val,
                bg=card, fg=fg, selectcolor="#1f222b", activebackground=card, activeforeground=fg,
                font=("Microsoft YaHei UI", 9),
            ).pack(side="left", padx=(8, 2))

        for lbl, var in [("ComfyUI 目录:", self.comfy_dir_var), ("GPT-SoVITS 目录:", self.sovits_dir_var)]:
            r = tk.Frame(cfg, bg=card)
            r.pack(fill="x", pady=3)
            tk.Label(r, text=lbl, width=15, anchor="w", bg=card, fg=muted, font=("Microsoft YaHei UI", 9)).pack(side="left")
            tk.Entry(r, textvariable=var, bg="#101216", fg=fg, insertbackground=fg, relief="flat", font=("Consolas", 9)).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
            tk.Button(
                r, text="浏览...", command=lambda v=var: self._pick_dir(v),
                bg="#232630", fg=fg, relief="flat", padx=10, pady=2, cursor="hand2", font=("Microsoft YaHei UI", 9),
            ).pack(side="left")

        # 可勾选项列表
        list_card = tk.Frame(self.root, bg=card, padx=14, pady=10, highlightbackground="#262934", highlightthickness=1)
        list_card.pack(fill="both", expand=True, padx=20, pady=(0, 10))
        tk.Label(list_card, text="可下载组件与模型清单（右侧可直接访问官网手动下载）", bg=card, fg=fg, font=("Microsoft YaHei UI", 9, "bold")).pack(anchor="w", pady=(0, 6))

        for item in CATALOG:
            var = tk.BooleanVar(value=item["default"])
            self.vars[item["id"]] = var
            row = tk.Frame(list_card, bg="#121419", padx=10, pady=7, highlightbackground="#222530", highlightthickness=1)
            row.pack(fill="x", pady=3)

            head = tk.Frame(row, bg="#121419")
            head.pack(fill="x")
            tk.Checkbutton(
                head, text=f"[{item['group']}] {item['name']}", variable=var,
                bg="#121419", fg=fg, selectcolor="#1f222b", activebackground="#121419", activeforeground=fg,
                font=("Microsoft YaHei UI", 9, "bold"),
            ).pack(side="left")
            tk.Button(
                head, text="打开官网", command=lambda u=item["official_page"]: webbrowser.open(u),
                bg="#232630", fg="#93c5fd", relief="flat", padx=8, pady=1, cursor="hand2", font=("Microsoft YaHei UI", 8),
            ).pack(side="right")
            tk.Label(head, text=item["size"], bg="#121419", fg=muted, font=("Consolas", 8)).pack(side="right", padx=(0, 10))

            tk.Label(
                row,
                text=f"说明：{item['note']}  |  官网：{item['official_page']}",
                bg="#121419", fg=muted, font=("Microsoft YaHei UI", 8), anchor="w", justify="left",
            ).pack(fill="x", padx=(22, 0), pady=(2, 0))

        # 进度与操作区
        ctrl = tk.Frame(self.root, bg=bg, padx=20)
        ctrl.pack(fill="x", pady=(0, 8))
        self.status_lbl = tk.Label(ctrl, text="就绪：勾选所需组件后点击「一键下载并安装」。", bg=bg, fg=muted, font=("Microsoft YaHei UI", 9))
        self.status_lbl.pack(anchor="w", pady=(0, 4))
        self.pbar = ttk.Progressbar(ctrl, style="Dark.Horizontal.TProgressbar", mode="determinate", maximum=100)
        self.pbar.pack(fill="x", pady=(0, 8))

        btns = tk.Frame(ctrl, bg=bg)
        btns.pack(fill="x")
        self.btn_start = tk.Button(
            btns, text="一键下载并安装已勾选项", command=self.start_install,
            bg=accent, fg="#ffffff", relief="flat", padx=16, pady=6, cursor="hand2", font=("Microsoft YaHei UI", 9, "bold"),
        )
        self.btn_start.pack(side="left")
        self.btn_stop = tk.Button(
            btns, text="中止下载", command=self.stop_install, state="disabled",
            bg="#3b2024", fg="#f87171", relief="flat", padx=12, pady=6, cursor="hand2", font=("Microsoft YaHei UI", 9),
        )
        self.btn_stop.pack(side="left", padx=(8, 0))
        tk.Button(
            btns, text="同步脱敏工作流与精修节点", command=self.sync_local_assets_only,
            bg="#232630", fg=fg, relief="flat", padx=12, pady=6, cursor="hand2", font=("Microsoft YaHei UI", 9),
        ).pack(side="left", padx=(8, 0))
        tk.Button(
            btns, text="查看手动下载文档", command=self.open_docs,
            bg="#232630", fg=fg, relief="flat", padx=12, pady=6, cursor="hand2", font=("Microsoft YaHei UI", 9),
        ).pack(side="right")

        # 实时日志框
        self.log_box = scrolledtext.ScrolledText(
            self.root, height=8, bg="#0a0b0e", fg="#c8ccd6",
            insertbackground=fg, relief="flat", font=("Consolas", 9),
            highlightbackground="#222530", highlightthickness=1,
        )
        self.log_box.pack(fill="both", expand=False, padx=20, pady=(0, 14))

    def _pick_dir(self, var: tk.StringVar):
        chosen = filedialog.askdirectory(initialdir=var.get() or BASE_DIR)
        if chosen:
            var.set(chosen)

    def log(self, msg: str):
        ts = time.strftime("%H:%M:%S")
        def _append():
            self.log_box.insert("end", f"[{ts}] {msg}\n")
            self.log_box.see("end")
        self.root.after(0, _append)

    def set_status(self, msg: str, pct: float = None):
        def _upd():
            self.status_lbl.config(text=msg)
            if pct is not None:
                self.pbar["value"] = max(0, min(100, pct))
        self.root.after(0, _upd)

    def open_docs(self):
        doc = os.path.join(BASE_DIR, "docs", "COMFYUI_PAINT_GUIDE.md")
        if os.path.isfile(doc):
            os.startfile(doc)
        else:
            messagebox.showinfo("提示", "请查看仓库 docs/COMFYUI_PAINT_GUIDE.md 与 docs/GPT_SOVITS_NVIDIA_GUIDE.md。")

    def sync_local_assets_only(self):
        comfy_dir = self.comfy_dir_var.get().strip()
        if not comfy_dir:
            messagebox.showwarning("提示", "请先指定 ComfyUI 目录")
            return
        os.makedirs(comfy_dir, exist_ok=True)
        self._sync_workflows_and_detailer(comfy_dir)
        messagebox.showinfo("完成", f"已同步脱敏工作流与手脸精修节点到：\n{comfy_dir}")

    def _sync_workflows_and_detailer(self, comfy_dir: str):
        # 1. 复制自研手脸精修节点 yachiyo_detailer.py
        src_node = os.path.join(BASE_DIR, "custom_nodes", "yachiyo_detailer.py")
        dst_nodes = os.path.join(comfy_dir, "custom_nodes")
        if os.path.isfile(src_node):
            os.makedirs(dst_nodes, exist_ok=True)
            shutil.copy2(src_node, os.path.join(dst_nodes, "yachiyo_detailer.py"))
            self.log(f"已同步手脸精修节点 -> {os.path.join(dst_nodes, 'yachiyo_detailer.py')}")

        # 2. 复制脱敏工作流到 ComfyUI/user/default/workflows/
        src_wf = os.path.join(BASE_DIR, "workflows", "comfyui")
        dst_wf = os.path.join(comfy_dir, "user", "default", "workflows")
        if os.path.isdir(src_wf):
            os.makedirs(dst_wf, exist_ok=True)
            cnt = 0
            for fn in os.listdir(src_wf):
                if fn.endswith(".json"):
                    shutil.copy2(os.path.join(src_wf, fn), os.path.join(dst_wf, fn))
                    cnt += 1
            self.log(f"已同步 {cnt} 份脱敏工作流模板 -> {dst_wf}")

    def _download_file(self, url: str, dest: str, use_direct_cn: bool, label: str):
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        part = dest + ".part"
        existing = os.path.getsize(part) if os.path.isfile(part) else 0
        opener = build_opener(use_direct_cn=use_direct_cn)

        headers = {}
        if existing > 0:
            headers["Range"] = f"bytes={existing}-"
        req = urllib.request.Request(url, headers=headers)
        with opener.open(req, timeout=30) as resp:
            status = getattr(resp, "status", 200)
            if status == 200 and existing > 0:
                existing = 0
            cl = int(resp.headers.get("Content-Length") or 0)
            total = existing + cl if cl > 0 else 0
            mode = "ab" if existing > 0 else "wb"
            done = existing
            t0 = time.time()
            with open(part, mode) as f:
                while True:
                    if self.stop_flag.is_set():
                        raise RuntimeError("用户手动中止下载")
                    buf = resp.read(CHUNK_BYTES)
                    if not buf:
                        break
                    f.write(buf)
                    done += len(buf)
                    elapsed = max(0.1, time.time() - t0)
                    spd = (done - existing) / 1024 / 1024 / elapsed
                    if total > 0:
                        pct = done * 100.0 / total
                        self.set_status(
                            f"正在下载 {label}: {done/1024**2:.1f} / {total/1024**2:.1f} MB ({spd:.1f} MB/s)",
                            pct,
                        )
                    else:
                        self.set_status(f"正在下载 {label}: {done/1024**2:.1f} MB ({spd:.1f} MB/s)")
        os.replace(part, dest)
        self.log(f"下载完成：{dest}")

    def _extract_github_zip(self, zip_path: str, target_dir: str):
        os.makedirs(target_dir, exist_ok=True)
        with zipfile.ZipFile(zip_path, "r") as z:
            root_prefix = z.namelist()[0].split("/")[0]
            tmp_dir = target_dir + "_extract_tmp"
            shutil.rmtree(tmp_dir, ignore_errors=True)
            z.extractall(tmp_dir)
            inner = os.path.join(tmp_dir, root_prefix)
            for name in os.listdir(inner):
                s = os.path.join(inner, name)
                d = os.path.join(target_dir, name)
                if os.path.isdir(s):
                    shutil.copytree(s, d, dirs_exist_ok=True)
                else:
                    shutil.copy2(s, d)
            shutil.rmtree(tmp_dir, ignore_errors=True)
        try:
            os.remove(zip_path)
        except Exception:
            pass

    def start_install(self):
        if self.is_running:
            return
        selected = [it for it in CATALOG if self.vars[it["id"]].get()]
        if not selected:
            messagebox.showinfo("提示", "请至少勾选一项组件或模型。")
            return
        self.stop_flag.clear()
        self.is_running = True
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        threading.Thread(target=self._run_worker, args=(selected,), daemon=True).start()

    def stop_install(self):
        self.stop_flag.set()
        self.log("正在中止当前任务...")

    def _run_worker(self, selected):
        mirror = self.mirror_var.get()
        use_cn = mirror == "cn"
        gpu = self.gpu_var.get()
        comfy_dir = self.comfy_dir_var.get().strip()
        sovits_dir = self.sovits_dir_var.get().strip()

        try:
            for item in selected:
                if self.stop_flag.is_set():
                    break
                act = item["action"]
                self.log(f"=== 开始处理：{item['name']} ===")

                if act == "zip_repo":
                    if os.path.isfile(os.path.join(comfy_dir, "main.py")):
                        self.log(f"检测到 {comfy_dir} 已存在 ComfyUI，跳过源码覆盖。")
                    else:
                        zp = os.path.join(BASE_DIR, "data", "_tmp_comfy.zip")
                        url = item["urls"]["cn" if use_cn else "global"]
                        self._download_file(url, zp, use_cn, item["name"])
                        self._extract_github_zip(zp, comfy_dir)
                        self.log(f"ComfyUI 源码已解压至：{comfy_dir}")

                elif act == "nodes_and_workflows":
                    usdu_dir = os.path.join(comfy_dir, "custom_nodes", "ComfyUI_UltimateSDUpscale")
                    if not os.path.isdir(usdu_dir):
                        zp = os.path.join(BASE_DIR, "data", "_tmp_usdu.zip")
                        url = item["urls"]["cn" if use_cn else "global"]
                        self._download_file(url, zp, use_cn, "UltimateSDUpscale")
                        self._extract_github_zip(zp, usdu_dir)
                    else:
                        self.log("已存在 ComfyUI_UltimateSDUpscale，跳过重复下载。")
                    self._sync_workflows_and_detailer(comfy_dir)

                elif act == "model_files":
                    for fspec in item["files"]:
                        if self.stop_flag.is_set():
                            break
                        dest = os.path.join(comfy_dir, fspec["rel_dest"])
                        if os.path.isfile(dest) and os.path.getsize(dest) > 5 * 1024 * 1024:
                            self.log(f"已存在完整文件，跳过：{dest}")
                            continue
                        fname = os.path.basename(dest)
                        if use_cn and fspec.get("ms_repo"):
                            self.log(f"正在解析 ModelScope 国内高速直链：{fspec['ms_repo']}/{fspec['ms_path']}")
                            dl_url = resolve_modelscope_url(fspec["ms_repo"], fspec["ms_path"])
                            self._download_file(dl_url, dest, True, fname)
                        else:
                            dl_url = fspec["hf_mirror"] if (use_cn and fspec.get("hf_mirror")) else fspec["hf_url"]
                            self._download_file(dl_url, dest, use_cn, fname)

                elif act == "sovits_setup":
                    if not os.path.isfile(os.path.join(sovits_dir, "api_v2.py")):
                        zp = os.path.join(BASE_DIR, "data", "_tmp_sovits.zip")
                        url = item["urls"]["cn" if use_cn else "global"]
                        self._download_file(url, zp, use_cn, "GPT-SoVITS 源码")
                        self._extract_github_zip(zp, sovits_dir)
                    # 按显卡类型自动写入推理配置
                    cfg_dst = os.path.join(sovits_dir, "GPT_SoVITS", "configs", "tts_infer.yaml")
                    cfg_src = os.path.join(BASE_DIR, "configs", "tts_infer_nvidia.yaml")
                    if os.path.isfile(cfg_src):
                        os.makedirs(os.path.dirname(cfg_dst), exist_ok=True)
                        with open(cfg_src, "r", encoding="utf-8") as rf:
                            txt = rf.read()
                        if gpu != "nvidia":
                            txt = txt.replace("device: cuda", "device: cpu").replace("is_half: true", "is_half: false")
                        with open(cfg_dst, "w", encoding="utf-8") as wf:
                            wf.write(txt)
                        self.log(f"已写入适配 [{gpu.upper()}] 的 GPT-SoVITS 推理配置 -> {cfg_dst}")

                elif act == "sovits_weights_zip":
                    pm_dir = os.path.join(sovits_dir, "GPT_SoVITS", "pretrained_models")
                    marker = os.path.join(pm_dir, "gsv-v2final-pretrained", "s2G2333k.pth")
                    if os.path.isfile(marker) and os.path.getsize(marker) > 50 * 1024 * 1024:
                        self.log(f"检测到已存在完整 V2 底模权重，跳过重复下载：{marker}")
                    else:
                        zp = os.path.join(BASE_DIR, "data", "_tmp_sovits_v2_models.zip")
                        url = item["urls"]["cn" if use_cn else "global"]
                        self._download_file(url, zp, use_cn, "GPT-SoVITS V2 同款底模包")
                        os.makedirs(pm_dir, exist_ok=True)
                        self.log(f"正在解压 V2 底模包至：{pm_dir}")
                        with zipfile.ZipFile(zp, "r") as zf:
                            zf.extractall(pm_dir)
                        try:
                            os.remove(zp)
                        except Exception:
                            pass
                        self.log(f"同款 V2 底模包解压完成 -> {pm_dir}")

            # 同步 ComfyUI 目录写入本地 config.json（若存在）
            cfg_json = os.path.join(BASE_DIR, "config.json")
            if os.path.isfile(cfg_json):
                try:
                    with open(cfg_json, "r", encoding="utf-8") as cf:
                        c = json.load(cf)
                    c.setdefault("comfyui", {})["dir"] = comfy_dir
                    c["comfyui"]["enabled"] = True
                    with open(cfg_json, "w", encoding="utf-8") as cf:
                        json.dump(c, cf, ensure_ascii=False, indent=2)
                except Exception:
                    pass

            if not self.stop_flag.is_set():
                self.set_status("全部已勾选组件处理完成！请查阅 docs/ 文档按需启动。", 100)
                self.log("全部任务完成！")
                self.root.after(0, lambda: messagebox.showinfo("安装完成", "已勾选组件已下载并配置完成！\n请按 docs/ 指南启动对应服务。"))
            else:
                self.set_status("已中止下载（已下载的 .part 分片支持下次断点续传）。")
        except Exception as e:
            self.log(f"[错误] {e}")
            self.set_status(f"遇到错误：{e}（可点右侧【打开官网】手动下载）")
        finally:
            self.is_running = False
            self.root.after(0, lambda: (self.btn_start.config(state="normal"), self.btn_stop.config(state="disabled")))


def main():
    root = tk.Tk()
    InstallerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
