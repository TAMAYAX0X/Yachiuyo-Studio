# -*- coding: utf-8 -*-
"""
ComfyBridge - ComfyUI 多架构双引擎桌面伴侣桥接管理模块
支持：
1. WAI-Illustrious v16 (SDXL 二次元画质巅峰，带 CLIP Skip -2 与专属画质优化)
2. Z-Image-Turbo 6B (阿里通义全能写实 + 原生中文理解/汉字渲染，8步极速)
3. SDXL Base 1.0 (经典兜底模型)
"""
import os
import re
import json
import time
import shutil
import subprocess
import urllib.request
import urllib.parse
from typing import Dict, Any, List, Optional

CREATE_NO_WINDOW = 0x08000000
_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DOWNLOAD_STATUS_FILE = os.path.join(_PROJECT_ROOT, "data", "model_download_status.json")
PREFS_FILE = os.path.join(_PROJECT_ROOT, "data", "comfy_prefs.json")

# 常用中文关键词到高质量二次元 Danbooru 提示词的智能对照映射
PROMPT_CN_EN_MAP = [
    ("八千代", "1girl, tsukimi yachiyo, long pink hair, pink hair ribbons, beautiful kimono, soft smile"),
    ("普瑞塞斯", "1girl, priestess (arknights), black hair, dark eyes, coat, mysterious atmosphere"),
    ("樱花", "cherry blossoms, sakura petals floating in air"),
    ("赛博朋克", "cyberpunk aesthetic, neon glow, futuristic city, reflections"),
    ("猫耳", "cat ears, cute feline features"),
    ("女仆", "maid outfit, cute apron, frills"),
    ("海边", "beach, ocean waves, blue summer sky, sparkling water"),
    ("雨", "rainy day, raindrops, wet reflections, cinematic lighting"),
    ("咖啡", "coffee cup, cozy cafe atmosphere, warm sunlight"),
    ("夜景", "night sky, starry sky, glowing city lights"),
    ("微笑", "sweet smile, gentle expression, looking at viewer"),
    ("眼睛", "detailed beautiful anime eyes, sparkling eyes"),
    ("和服", "traditional japanese kimono, floral pattern, obi"),
    ("星空", "starry night sky, milky way, dreamy lighting"),
    ("森林", "sunlit forest, dappled sunlight, lush greenery"),
]

# 识别写实 / 中文海报生字意图的关键词（用于聊天自动绘图智能选模）
REALISTIC_OR_CN_TEXT_KEYWORDS = [
    "写实", "真实", "照片", "摄影", "实拍", "胶片", "人像摄影", "风景照",
    "海报", "文字", "写着", "写上", "汉字", "中文", "标题", "标语", "logo",
    "招牌", "霓虹字", "书法", "电影质感", "电影截图", "产品图", "3d", "建筑摄影",
]


class ComfyBridge:
    def __init__(self, comfy_dir: Optional[str] = None, host: str = "127.0.0.1", port: int = 8188):
        if not comfy_dir:
            comfy_dir = os.environ.get("COMFYUI_DIR") or (r"D:\ComfyUI" if os.path.isdir(r"D:\ComfyUI") else os.path.join(_PROJECT_ROOT, "ComfyUI"))
        self.comfy_dir = os.path.abspath(comfy_dir)
        self.host = host
        self.port = port
        self.base_url = f"http://{host}:{port}"
        self.output_dir = os.path.join(self.comfy_dir, "output")
        self.models_dir = os.path.join(self.comfy_dir, "models")
        os.makedirs(self.output_dir, exist_ok=True)
        self._proc = None
        self._last_loaded_model_id = None
        prefs = self._load_prefs()
        self.selected_model_id = prefs["selected_model_id"]
        self.selected_quality = prefs["selected_quality"]
        self.progress = {
            "running": False,
            "value": 0,
            "max": 0,
            "queue": 0,
            "ws_online": False,
            "last_finished_at": 0,
        }
        import threading
        threading.Thread(target=self._progress_listener, daemon=True).start()

    # ------------------------------------------------------------------
    # 偏好存储与多模型实时探测
    # ------------------------------------------------------------------
    def _load_prefs(self) -> Dict[str, str]:
        res = {"selected_model_id": "anime_wai", "selected_quality": "2k_hires"}
        try:
            if os.path.exists(PREFS_FILE):
                with open(PREFS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                m = str(data.get("selected_model_id", "")).strip()
                if m in ("anime_wai", "z_image_turbo", "sdxl_base"):
                    res["selected_model_id"] = m
                q = str(data.get("selected_quality", "")).strip()
                if q in ("1k", "2k_hires", "4k_upscale", "4k_supersample"):
                    res["selected_quality"] = q
        except Exception:
            pass
        return res

    def _save_prefs(self):
        try:
            os.makedirs(os.path.dirname(PREFS_FILE), exist_ok=True)
            with open(PREFS_FILE, "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "selected_model_id": self.selected_model_id,
                        "selected_quality": self.selected_quality,
                    },
                    f,
                    ensure_ascii=False,
                    indent=2,
                )
        except Exception:
            pass

    def set_selected_model(self, model_id: str) -> Dict[str, Any]:
        if model_id not in ("anime_wai", "z_image_turbo", "sdxl_base"):
            return {"ok": False, "error": f"不支持的模型 ID: {model_id}"}
        self.selected_model_id = model_id
        self._save_prefs()
        return {"ok": True, "selected_model_id": model_id}

    def set_selected_quality(self, quality: str) -> Dict[str, Any]:
        if quality not in ("1k", "2k_hires", "4k_upscale", "4k_supersample"):
            return {"ok": False, "error": f"不支持的画质档位: {quality}"}
        self.selected_quality = quality
        self._save_prefs()
        return {"ok": True, "selected_quality": quality}

    def _pick_upscale_model(self, arch: str) -> Optional[str]:
        """根据生成架构自动挑选最匹配的 4x AI 超分模型"""
        if arch == "z_image_turbo":
            candidates = ["4x-UltraSharp.pth", "RealESRGAN_x4plus_anime_6B.pth"]
        else:
            candidates = ["RealESRGAN_x4plus_anime_6B.pth", "4x-UltraSharp.pth"]
        return self._find_first_file("upscale_models", candidates)

    def _find_first_file(self, subdir: str, candidates: List[str]) -> Optional[str]:
        """在 ComfyUI models 子目录中按优先级查找已完整落盘的模型文件名"""
        folder = os.path.join(self.models_dir, subdir)
        if not os.path.isdir(folder):
            return None
        for name in candidates:
            fp = os.path.join(folder, name)
            if os.path.isfile(fp) and os.path.getsize(fp) > 10 * 1024 * 1024:
                return name
        return None

    def get_download_status(self) -> Dict[str, Any]:
        """读取国内直连下载器的实时状态"""
        if not os.path.exists(DOWNLOAD_STATUS_FILE):
            return {"running": False}
        try:
            with open(DOWNLOAD_STATUS_FILE, "r", encoding="utf-8") as f:
                st = json.load(f)
            # 超过 45 秒未刷新说明后台下载器已停止
            if st.get("running") and (time.time() - float(st.get("updated_at", 0)) > 45):
                st["running"] = False
                st["stale"] = True
            return st
        except Exception:
            return {"running": False}

    def get_models_catalog(self) -> List[Dict[str, Any]]:
        """动态检测所有内置双模型档位的就绪状态与精确文件名"""
        wai_ckpt = self._find_first_file(
            "checkpoints",
            [
                "waiIllustriousSDXL_v160.safetensors",
                "WAI_NSFW-illustrious-SDXL_v14.safetensors",
                "animagine-xl-4.0-opt.safetensors",
            ],
        )
        z_unet = self._find_first_file(
            "diffusion_models",
            [
                "z_image_turbo_bf16.safetensors",
                "z_image_turbo_int8_convrot.safetensors",
                "z_image_turbo_nvfp4.safetensors",
            ],
        )
        z_clip = self._find_first_file(
            "text_encoders",
            [
                "qwen_3_4b.safetensors",
                "qwen_3_4b_fp8_mixed.safetensors",
                "qwen_3_4b_fp4_mixed.safetensors",
            ],
        )
        z_vae = self._find_first_file("vae", ["ae.safetensors"])
        sdxl_ckpt = self._find_first_file("checkpoints", ["sd_xl_base_1.0.safetensors"])

        catalog = [
            {
                "id": "anime_wai",
                "name": "WAI-Illustrious v16",
                "badge": "二次元巅峰",
                "desc": "日系插画/八千代角色/光影通透细节极强 · 推荐 20-24 步",
                "arch": "sdxl_illustrious",
                "ready": bool(wai_ckpt),
                "files": {"ckpt": wai_ckpt or "waiIllustriousSDXL_v160.safetensors"},
                "default_steps": 22,
                "default_cfg": 5.5,
                "step_options": [
                    {"value": 16, "label": "16步 (极速 ~9秒)"},
                    {"value": 22, "label": "22步 (推荐 ~13秒)"},
                    {"value": 28, "label": "28步 (超精 ~17秒)"},
                ],
                "native_chinese": False,
            },
            {
                "id": "z_image_turbo",
                "name": "Z-Image-Turbo 6B",
                "badge": "写实 · 中文生字",
                "desc": "阿里通义 Qwen3-4B 驱动 · 原生中文/真实摄影/精准写汉字 · 8步极速",
                "arch": "z_image_turbo",
                "ready": bool(z_unet and z_clip and z_vae),
                "files": {
                    "unet": z_unet or "z_image_turbo_bf16.safetensors",
                    "clip": z_clip or "qwen_3_4b.safetensors",
                    "vae": z_vae or "ae.safetensors",
                },
                "missing_parts": [
                    p
                    for p, ok in [("主模型", z_unet), ("Qwen3编码器", z_clip), ("VAE", z_vae)]
                    if not ok
                ],
                "default_steps": 8,
                "default_cfg": 1.0,
                "step_options": [
                    {"value": 6, "label": "6步 (疾速 ~12秒)"},
                    {"value": 8, "label": "8步 (官方推荐 ~16秒)"},
                    {"value": 12, "label": "12步 (高精 ~24秒)"},
                ],
                "native_chinese": True,
            },
            {
                "id": "sdxl_base",
                "name": "SDXL Base 1.0",
                "badge": "经典通用",
                "desc": "基础 SDXL 1.0 兼容底模 · 15 步快速出图",
                "arch": "sdxl_base",
                "ready": bool(sdxl_ckpt),
                "files": {"ckpt": sdxl_ckpt or "sd_xl_base_1.0.safetensors"},
                "default_steps": 15,
                "default_cfg": 6.5,
                "step_options": [
                    {"value": 12, "label": "12步 (极速 ~6秒)"},
                    {"value": 15, "label": "15步 (推荐 ~8秒)"},
                    {"value": 20, "label": "20步 (精细 ~11秒)"},
                ],
                "native_chinese": False,
            },
        ]
        return catalog

    def resolve_effective_model(self, requested_model_id: Optional[str] = None) -> Dict[str, Any]:
        """解析实际可用的模型配置；若所选模型尚未下载完成则自动安全回退"""
        catalog = self.get_models_catalog()
        by_id = {m["id"]: m for m in catalog}
        want = requested_model_id or self.selected_model_id

        if want in by_id and by_id[want]["ready"]:
            return by_id[want]
        # 按画质优先级自动回退到已就绪的模型
        for fallback_id in ("anime_wai", "z_image_turbo", "sdxl_base"):
            if by_id[fallback_id]["ready"]:
                return by_id[fallback_id]
        return by_id["sdxl_base"]

    def pick_model_for_chat(self, prompt: str) -> str:
        """聊天窗自然语言绘图智能选模"""
        catalog = {m["id"]: m for m in self.get_models_catalog()}
        low = (prompt or "").lower()
        wants_real_or_text = any(k in low for k in REALISTIC_OR_CN_TEXT_KEYWORDS)
        if wants_real_or_text and catalog["z_image_turbo"]["ready"]:
            return "z_image_turbo"
        if self.selected_model_id in catalog and catalog[self.selected_model_id]["ready"]:
            return self.selected_model_id
        for mid in ("anime_wai", "z_image_turbo", "sdxl_base"):
            if catalog[mid]["ready"]:
                return mid
        return "sdxl_base"

    # ------------------------------------------------------------------
    # 服务健康探测与进程管理
    # ------------------------------------------------------------------
    def is_running(self) -> bool:
        try:
            req = urllib.request.Request(f"{self.base_url}/system_stats")
            with _LOCAL_OPENER.open(req, timeout=1.5) as resp:
                return resp.status == 200
        except Exception:
            return False

    def ensure_service_started(self) -> bool:
        if self.is_running():
            return True
        if self._proc is not None and self._proc.poll() is None:
            for _ in range(30):
                time.sleep(1)
                if self.is_running():
                    return True
            return False

        main_py = os.path.join(self.comfy_dir, "main.py")
        venv_py = os.path.join(self.comfy_dir, ".venv", "Scripts", "python.exe")
        if not os.path.exists(venv_py):
            venv_py = "python"

        cmd = [
            venv_py,
            main_py,
            "--listen",
            self.host,
            "--port",
            str(self.port),
            "--disable-auto-launch",
            "--preview-method",
            "auto",
        ]

        env = os.environ.copy()
        env["UV_LINK_MODE"] = "copy"
        # 防止多核 APU 上 OpenBLAS/OMP 默认拉起 32 线程缓冲区吃爆 Windows 虚拟提交内存
        env["OPENBLAS_NUM_THREADS"] = "1"
        env["OMP_NUM_THREADS"] = "2"
        env["MKL_NUM_THREADS"] = "1"

        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE

        log_file = os.path.join(self.comfy_dir, "comfyui_service.log")
        with open(log_file, "a", encoding="utf-8") as out_f:
            self._proc = subprocess.Popen(
                cmd,
                cwd=self.comfy_dir,
                env=env,
                creationflags=CREATE_NO_WINDOW,
                startupinfo=startupinfo,
                stdout=out_f,
                stderr=out_f,
            )

        for _ in range(35):
            time.sleep(1)
            if self.is_running():
                return True
        return False

    def _progress_listener(self):
        """服务器端内部订阅 ComfyUI WebSocket 广播"""
        import uuid
        try:
            from websockets.sync.client import connect
        except ImportError:
            return
        while True:
            try:
                url = f"ws://{self.host}:{self.port}/ws?clientId=yachiyo-bridge-{uuid.uuid4().hex[:8]}"
                with connect(url, open_timeout=2, max_size=None) as ws:
                    self.progress["ws_online"] = True
                    for raw in ws:
                        if not isinstance(raw, str):
                            continue
                        try:
                            msg = json.loads(raw)
                        except Exception:
                            continue
                        t, d = msg.get("type"), msg.get("data") or {}
                        p = self.progress
                        if t == "status":
                            q = ((d.get("status") or {}).get("exec_info") or {}).get("queue_remaining", 0)
                            p["queue"] = q
                            if q == 0 and p["running"]:
                                self._mark_finished()
                        elif t == "execution_start":
                            p.update(running=True, value=0, max=0)
                        elif t == "progress":
                            p.update(running=True, value=int(d.get("value", 0)), max=int(d.get("max", 0)))
                        elif t == "executing" and d.get("node") is None:
                            self._mark_finished()
                        elif t in ("execution_error", "execution_interrupted"):
                            p.update(running=False)
            except Exception:
                pass
            self.progress.update(ws_online=False, running=False)
            time.sleep(5)

    def _mark_finished(self):
        p = self.progress
        if p["running"]:
            p.update(running=False, value=p["max"] or p["value"], last_finished_at=time.time())

    def get_status(self) -> Dict[str, Any]:
        running = self.is_running()
        catalog = self.get_models_catalog()
        effective = self.resolve_effective_model()
        dl_status = self.get_download_status()

        res = {
            "online": running,
            "url": self.base_url,
            "gpu_name": "AMD Radeon(TM) 8060S Graphics",
            "vram_total_gb": 39.7,
            "vram_free_gb": 38.0,
            "active_model": effective["name"],
            "active_model_id": effective["id"],
            "selected_model_id": self.selected_model_id,
            "selected_quality": self.selected_quality,
            "upscale_ready": bool(self._pick_upscale_model(effective["arch"])),
            "models": catalog,
            "download": dl_status,
            "queue_remaining": 0,
            "is_generating": False,
            "current_step": 0,
            "total_steps": effective["default_steps"],
            "progress_pct": 0,
            "last_prompt_id": "",
        }
        p = self.progress
        res.update(
            is_generating=p["running"],
            current_step=p["value"],
            total_steps=p["max"],
            progress_pct=(round(p["value"] * 100 / p["max"]) if p["max"] else 0),
            queue_remaining=p["queue"],
            last_finished_at=p["last_finished_at"],
        )
        if not running:
            return res

        try:
            with _LOCAL_OPENER.open(f"{self.base_url}/system_stats", timeout=2) as resp:
                stats = json.loads(resp.read().decode("utf-8"))
                devices = stats.get("devices", [])
                if devices:
                    dev = devices[0]
                    res["gpu_name"] = dev.get("name", res["gpu_name"])
                    res["vram_total_gb"] = round(dev.get("vram_total", 0) / (1024**3), 1)
                    res["vram_free_gb"] = round(dev.get("vram_free", 0) / (1024**3), 1)
        except Exception:
            pass

        try:
            with _LOCAL_OPENER.open(f"{self.base_url}/queue", timeout=2) as resp:
                q = json.loads(resp.read().decode("utf-8"))
                running_tasks = q.get("queue_running", [])
                pending_tasks = q.get("queue_pending", [])
                res["queue_remaining"] = max(res["queue_remaining"], len(running_tasks) + len(pending_tasks))
                if running_tasks:
                    task = running_tasks[0]
                    res["last_prompt_id"] = task[1] if len(task) > 1 else ""
        except Exception:
            pass

        return res

    def open_client_window(self) -> Dict[str, Any]:
        """以独立客户端 App 模式唤起 ComfyUI 独立桌面窗口"""
        self.ensure_service_started()
        edge_path = shutil.which("msedge") or r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
        if not os.path.exists(edge_path):
            edge_path = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"

        url = self.base_url
        if os.path.exists(edge_path):
            profile_dir = os.path.abspath(os.path.join(self.comfy_dir, "cache", "edge_client_profile"))
            os.makedirs(profile_dir, exist_ok=True)
            cmd = [
                edge_path,
                f"--app={url}",
                f"--user-data-dir={profile_dir}",
                "--no-first-run",
                "--no-default-browser-check",
                "--window-size=1440,900",
            ]
            subprocess.Popen(cmd)
            return {"ok": True, "mode": "standalone_app", "exe": edge_path}
        else:
            import webbrowser
            webbrowser.open(url)
            return {"ok": True, "mode": "browser"}

    def open_output_folder(self) -> bool:
        """在 Windows 资源管理器中打开生图结果文件夹"""
        p = os.path.abspath(self.output_dir)
        os.makedirs(p, exist_ok=True)
        try:
            subprocess.Popen(f'explorer "{p}"', shell=True)
            return True
        except Exception:
            try:
                os.startfile(p)
                return True
            except Exception:
                return False

    # ------------------------------------------------------------------
    # 提示词优化与多架构工作流构建
    # ------------------------------------------------------------------
    def _optimize_prompt(self, raw_prompt: str, arch: str) -> str:
        prompt = (raw_prompt or "").strip()

        # Z-Image-Turbo 采用 Qwen3-4B 中文原生编码器，直接保留自然语言效果最佳
        if arch == "z_image_turbo":
            if not prompt:
                return "温暖午后的阳光洒在精致咖啡馆的木桌上，一杯拉花拿铁冒着热气，窗外樱花飘落，电影级光影，8k超高清摄影"
            return prompt

        if not prompt:
            prompt = "1girl, tsukimi yachiyo, beautiful smile, sakura blossoms"

        has_chinese = bool(re.search(r"[\u4e00-\u9fa5]", prompt))
        translated_tags = []
        if has_chinese:
            for cn, en in PROMPT_CN_EN_MAP:
                if cn in prompt:
                    translated_tags.append(en)
            if not translated_tags:
                translated_tags.append("1girl, anime illustration, exquisite lighting, vibrant colors")

        final_tags = []
        if arch == "sdxl_illustrious":
            # Illustrious 系把高质量前缀放最前面出图质量提升最明显
            if not any(k in prompt.lower() for k in ["masterpiece", "amazing quality", "best quality"]):
                final_tags.append("masterpiece, best quality, amazing quality, very aesthetic, absurdres")
            if translated_tags:
                final_tags.extend(translated_tags)
            final_tags.append(prompt)
        else:
            final_tags.append(prompt)
            if translated_tags:
                final_tags.extend(translated_tags)
            if not any(k in prompt.lower() for k in ["masterpiece", "high quality", "detailed"]):
                final_tags.append("masterpiece, best quality, ultra-detailed, sharp focus")

        return ", ".join(final_tags)

    def _has_bbox_model(self, model_name: str) -> bool:
        fp = os.path.join(self.models_dir, "ultralytics", "bbox", model_name)
        return os.path.isfile(fp) and os.path.getsize(fp) > 1024 * 1024

    def _has_usdu_installed(self) -> bool:
        return os.path.isfile(
            os.path.join(self.comfy_dir, "custom_nodes", "ComfyUI_UltimateSDUpscale", "usdu_nodes.py")
        )

    def _has_detailer_installed(self) -> bool:
        return os.path.isfile(
            os.path.join(self.comfy_dir, "custom_nodes", "yachiyo_detailer.py")
        )

    def _attach_detailer_pass(
        self,
        wf: Dict[str, Any],
        node_prefix: str,
        image_ref: list,
        model_ref: list,
        vae_ref: list,
        pos_ref: list,
        neg_ref: list,
        yolo_model: str,
        seed: int,
        steps: int,
        cfg: float,
        sampler_name: str,
        scheduler: str,
        denoise: float,
        confidence: float = 0.25,
        padding_ratio: float = 0.45,
        target_size: int = 1024,
        merge_all: bool = True,
        feather_px: int = 28,
    ) -> list:
        """
        挂载专业级 YOLO 局部裁切 -> SetLatentNoiseMask 锁边防重影 -> 高分辨率 KSampler 精绘 -> 无缝羽化贴回。
        若未安装对应节点或 YOLO 权重则无损透传 image_ref。
        """
        if not (self._has_detailer_installed() and self._has_bbox_model(yolo_model)):
            return image_ref

        n_crop = f"{node_prefix}1"
        n_enc = f"{node_prefix}2"
        n_mask = f"{node_prefix}3"
        n_ks = f"{node_prefix}4"
        n_dec = f"{node_prefix}5"
        n_paste = f"{node_prefix}6"

        wf[n_crop] = {
            "inputs": {
                "image": image_ref,
                "model_name": yolo_model,
                "confidence": float(confidence),
                "padding_ratio": float(padding_ratio),
                "target_size": int(target_size),
                "merge_all": bool(merge_all),
            },
            "class_type": "YachiyoBBoxCrop",
        }
        wf[n_enc] = {
            "inputs": {"pixels": [n_crop, 0], "vae": vae_ref},
            "class_type": "VAEEncode",
        }
        wf[n_mask] = {
            "inputs": {"samples": [n_enc, 0], "mask": [n_crop, 1]},
            "class_type": "SetLatentNoiseMask",
        }
        wf[n_ks] = {
            "inputs": {
                "seed": int(seed) % 1000000007,
                "steps": int(steps),
                "cfg": float(cfg),
                "sampler_name": sampler_name,
                "scheduler": scheduler,
                "denoise": float(denoise),
                "model": model_ref,
                "positive": pos_ref,
                "negative": neg_ref,
                "latent_image": [n_mask, 0],
            },
            "class_type": "KSampler",
        }
        wf[n_dec] = {
            "inputs": {"samples": [n_ks, 0], "vae": vae_ref},
            "class_type": "VAEDecode",
        }
        wf[n_paste] = {
            "inputs": {
                "base_image": image_ref,
                "refined_crop": [n_dec, 0],
                "crop_info": [n_crop, 2],
                "feather_px": int(feather_px),
            },
            "class_type": "YachiyoBBoxPasteBack",
        }
        return [n_paste, 0]

    def _attach_tiled_4k_pass(
        self,
        wf: Dict[str, Any],
        node_prefix: str,
        image_ref: list,
        model_ref: list,
        pos_ref: list,
        neg_ref: list,
        vae_ref: list,
        target_w: int,
        target_h: int,
        seed: int,
        steps: int,
        cfg: float,
        sampler_name: str,
        scheduler: str,
        denoise: float = 0.28,
        tile_size: int = 1408,
    ) -> list:
        """
        真 4K 分块逐瓦片精绘（UltimateSDUpscaleNoUpscale）：
        先零显存 Lanczos 升至精准真 4K 分辨率，再用大模型逐个 1408x1408 瓦片重绘（3x3=9 块高羽化重叠零接缝），
        彻底告别 AI 超分塑料糊线与发梢粘连，兼顾 8060S 极速出图与低显存峰值！
        """
        n_scale = f"{node_prefix}1"
        n_usdu = f"{node_prefix}2"

        wf[n_scale] = {
            "inputs": {
                "image": image_ref,
                "upscale_method": "lanczos",
                "width": int(target_w),
                "height": int(target_h),
                "crop": "disabled",
            },
            "class_type": "ImageScale",
        }
        wf[n_usdu] = {
            "inputs": {
                "upscaled_image": [n_scale, 0],
                "model": model_ref,
                "positive": pos_ref,
                "negative": neg_ref,
                "vae": vae_ref,
                "seed": int(seed) % 1000000007,
                "steps": int(steps),
                "cfg": float(cfg),
                "sampler_name": sampler_name,
                "scheduler": scheduler,
                "denoise": float(denoise),
                "mode_type": "Linear",
                "tile_width": int(tile_size),
                "tile_height": int(tile_size),
                "mask_blur": 24,
                "tile_padding": 80,
                "seam_fix_mode": "None",
                "seam_fix_denoise": 0.2,
                "seam_fix_width": 64,
                "seam_fix_mask_blur": 16,
                "seam_fix_padding": 32,
                "force_uniform_tiles": True,
                "tiled_decode": True,
                "batch_size": 1,
            },
            "class_type": "UltimateSDUpscaleNoUpscale",
        }
        return [n_usdu, 0]

    def _attach_hires_and_supersample(
        self,
        wf: Dict[str, Any],
        arch: str,
        quality: str,
        base_w: int,
        base_h: int,
        seed: int,
        cfg: float,
        model_ref: list,
        pos_ref: list,
        neg_ref: list,
        vae_ref: list,
        pass1_latent_ref: list,
        pass1_image_ref: list,
        save_node_id: str,
        prefix: str,
        clip_ref: Optional[list] = None,
    ):
        """
        挂载专业级高清精绘、YOLO 手/脸自动精修与真 4K 分块逐瓦片精绘流水线：
        - 1k: 原生 1K 直出
        - 2k_hires: 1K 构图 -> 2K 细节精绘 -> YOLO 自动修手 (2048px)
        - 4k_upscale: 1K 构图 -> 4x AI 超分极速出 4K
        - 4k_supersample: 1K 构图 -> 2K 细节精绘 -> YOLO 修手+修脸 -> UltimateSDUpscale 真 4K 逐瓦片精绘（零粘连零糊线）
        """
        upscaler_name = self._pick_upscale_model(arch)
        if quality == "1k":
            wf[save_node_id]["inputs"]["images"] = pass1_image_ref
            wf[save_node_id]["inputs"]["filename_prefix"] = prefix
            return

        # 若缺少超分模型且选了 4k_upscale，优雅降级为 2k_hires 潜空间精绘
        if quality == "4k_upscale" and not upscaler_name:
            quality = "2k_hires"

        if quality == "4k_upscale":
            wf["20"] = {"inputs": {"model_name": upscaler_name}, "class_type": "UpscaleModelLoader"}
            wf["21"] = {
                "inputs": {"upscale_model": ["20", 0], "image": pass1_image_ref},
                "class_type": "ImageUpscaleWithModel",
            }
            wf[save_node_id]["inputs"]["images"] = ["21", 0]
            wf[save_node_id]["inputs"]["filename_prefix"] = f"{prefix}_4K"
            return

        # 2k_hires 与 4k_supersample 先做真 2K 细节精绘 (Pass 2) — 直接用零显存 Lanczos 放大避免与 RRDBNet 争抢 APU 内存
        w2 = (int(base_w * 2) // 16) * 16
        h2 = (int(base_h * 2) // 16) * 16

        wf["22"] = {
            "inputs": {
                "image": pass1_image_ref,
                "upscale_method": "lanczos",
                "width": w2,
                "height": h2,
                "crop": "disabled",
            },
            "class_type": "ImageScale",
        }
        wf["23"] = {
            "inputs": {"pixels": ["22", 0], "vae": vae_ref},
            "class_type": "VAEEncode",
        }
        pass2_latent_in = ["23", 0]

        if arch == "z_image_turbo":
            p2_steps, p2_cfg, p2_sampler, p2_sched, p2_denoise = 6, 1.0, "res_multistep", "simple", 0.40
            hand_steps, hand_denoise = 8, 0.62
            face_steps, face_denoise = 6, 0.34
            tile_steps, tile_denoise = 5, 0.26
        elif arch == "sdxl_illustrious":
            p2_steps, p2_cfg, p2_sampler, p2_sched, p2_denoise = 14, cfg, "euler_ancestral", "normal", 0.40
            hand_steps, hand_denoise = 22, 0.68
            face_steps, face_denoise = 14, 0.36
            tile_steps, tile_denoise = 8, 0.28
        else:
            p2_steps, p2_cfg, p2_sampler, p2_sched, p2_denoise = 12, cfg, "euler", "normal", 0.42
            hand_steps, hand_denoise = 18, 0.65
            face_steps, face_denoise = 12, 0.36
            tile_steps, tile_denoise = 10, 0.28

        wf["24"] = {
            "inputs": {
                "seed": (seed + 1337) % 1000000007,
                "steps": p2_steps,
                "cfg": p2_cfg,
                "sampler_name": p2_sampler,
                "scheduler": p2_sched,
                "denoise": p2_denoise,
                "model": model_ref,
                "positive": pos_ref,
                "negative": neg_ref,
                "latent_image": pass2_latent_in,
            },
            "class_type": "KSampler",
        }
        wf["25"] = {
            "inputs": {
                "samples": ["24", 0],
                "vae": vae_ref,
                "tile_size": 512,
                "overlap": 64,
                "temporal_size": 64,
                "temporal_overlap": 8,
            },
            "class_type": "VAEDecodeTiled",
        }
        cur_img = ["25", 0]

        # 局部手部精修提示词（若传入 clip_ref 则启用专用完美五指词条）
        hand_pos_ref, hand_neg_ref = pos_ref, neg_ref
        if clip_ref is not None and arch != "z_image_turbo":
            wf["38"] = {
                "inputs": {
                    "text": "masterpiece, best quality, absurdres, beautiful delicate anime hands, anatomically accurate five fingers on each hand, slender graceful fingers, natural palm, crisp clean lineart, soft lighting",
                    "clip": clip_ref,
                },
                "class_type": "CLIPTextEncode",
            }
            wf["39"] = {
                "inputs": {
                    "text": "six fingers, 6 fingers, extra fingers, extra digits, fused fingers, mutated hands, deformed hands, bad hands, poorly drawn hands, malformed limbs, polydactyly, missing fingers, bad anatomy, blurry, messy lineart",
                    "clip": clip_ref,
                },
                "class_type": "CLIPTextEncode",
            }
            hand_pos_ref, hand_neg_ref = ["38", 0], ["39", 0]

        # 挂载 YOLO 自动修手
        cur_img = self._attach_detailer_pass(
            wf, "40", cur_img, model_ref, vae_ref, hand_pos_ref, hand_neg_ref,
            yolo_model="hand_yolov8s.pt",
            seed=seed + 2441, steps=hand_steps, cfg=p2_cfg,
            sampler_name=p2_sampler, scheduler=p2_sched, denoise=hand_denoise,
            confidence=0.22, padding_ratio=0.48, target_size=1024, merge_all=True, feather_px=28,
        )

        if quality == "2k_hires":
            wf[save_node_id]["inputs"]["images"] = cur_img
            wf[save_node_id]["inputs"]["filename_prefix"] = f"{prefix}_2K"
            return

        # 4k_supersample：再补一次面部眼眸精修 + UltimateSDUpscaleNoUpscale 真 4K 逐瓦片精绘
        cur_img = self._attach_detailer_pass(
            wf, "50", cur_img, model_ref, vae_ref, pos_ref, neg_ref,
            yolo_model="face_yolov8m.pt",
            seed=seed + 3557, steps=face_steps, cfg=p2_cfg,
            sampler_name=p2_sampler, scheduler=p2_sched, denoise=face_denoise,
            confidence=0.28, padding_ratio=0.38, target_size=896, merge_all=False, feather_px=24,
        )

        w4 = (int(base_w * 4) // 16) * 16
        h4 = (int(base_h * 4) // 16) * 16
        if self._has_usdu_installed():
            cur_img = self._attach_tiled_4k_pass(
                wf, "60", cur_img, model_ref, pos_ref, neg_ref, vae_ref,
                target_w=w4, target_h=h4, seed=seed + 4679,
                steps=tile_steps, cfg=p2_cfg, sampler_name=p2_sampler, scheduler=p2_sched,
                denoise=tile_denoise, tile_size=1408,
            )
            wf[save_node_id]["inputs"]["images"] = cur_img
            wf[save_node_id]["inputs"]["filename_prefix"] = f"{prefix}_4K_Tiled"
        elif upscaler_name:
            wf["20"] = {"inputs": {"model_name": upscaler_name}, "class_type": "UpscaleModelLoader"}
            wf["26"] = {"inputs": {"upscale_model": ["20", 0], "image": cur_img}, "class_type": "ImageUpscaleWithModel"}
            wf["27"] = {
                "inputs": {"image": ["26", 0], "upscale_method": "lanczos", "width": w4, "height": h4, "crop": "disabled"},
                "class_type": "ImageScale",
            }
            wf[save_node_id]["inputs"]["images"] = ["27", 0]
            wf[save_node_id]["inputs"]["filename_prefix"] = f"{prefix}_4K_SS"
        else:
            wf[save_node_id]["inputs"]["images"] = cur_img
            wf[save_node_id]["inputs"]["filename_prefix"] = f"{prefix}_2K"

    def _build_workflow(
        self,
        profile: Dict[str, Any],
        pos: str,
        neg: str,
        steps: int,
        cfg: Optional[float],
        width: int,
        height: int,
        seed: int,
        quality: str = "2k_hires",
    ) -> Dict[str, Any]:
        arch = profile["arch"]
        files = profile["files"]
        # 尺寸必须为 16 的倍数
        w = max(512, min(1536, (int(width) // 16) * 16))
        h = max(512, min(1536, (int(height) // 16) * 16))

        if arch == "z_image_turbo":
            eff_steps = max(4, min(int(steps or 8), 16))
            eff_cfg = 1.0  # Z-Image-Turbo 蒸馏模型官方固定 CFG=1.0
            wf = {
                "1": {
                    "inputs": {"unet_name": files["unet"], "weight_dtype": "default"},
                    "class_type": "UNETLoader",
                },
                "2": {
                    "inputs": {"clip_name": files["clip"], "type": "lumina2", "device": "default"},
                    "class_type": "CLIPLoader",
                },
                "3": {
                    "inputs": {"vae_name": files["vae"]},
                    "class_type": "VAELoader",
                },
                "4": {
                    "inputs": {"model": ["1", 0], "shift": 3.0},
                    "class_type": "ModelSamplingAuraFlow",
                },
                "5": {
                    "inputs": {"width": w, "height": h, "batch_size": 1},
                    "class_type": "EmptySD3LatentImage",
                },
                "6": {
                    "inputs": {"text": pos, "clip": ["2", 0]},
                    "class_type": "CLIPTextEncode",
                },
                "7": {
                    "inputs": {"conditioning": ["6", 0]},
                    "class_type": "ConditioningZeroOut",
                },
                "8": {
                    "inputs": {
                        "seed": seed,
                        "steps": eff_steps,
                        "cfg": eff_cfg,
                        "sampler_name": "res_multistep",
                        "scheduler": "simple",
                        "denoise": 1.0,
                        "model": ["4", 0],
                        "positive": ["6", 0],
                        "negative": ["7", 0],
                        "latent_image": ["5", 0],
                    },
                    "class_type": "KSampler",
                },
                "9": {
                    "inputs": {"samples": ["8", 0], "vae": ["3", 0]},
                    "class_type": "VAEDecode",
                },
                "10": {
                    "inputs": {"filename_prefix": "Yachiyo_ZImg", "images": ["9", 0]},
                    "class_type": "SaveImage",
                },
            }
            self._attach_hires_and_supersample(
                wf, arch, quality, w, h, seed, eff_cfg,
                model_ref=["4", 0], pos_ref=["6", 0], neg_ref=["7", 0], vae_ref=["3", 0],
                pass1_latent_ref=["8", 0], pass1_image_ref=["9", 0],
                save_node_id="10", prefix="Yachiyo_ZImg",
            )
            return wf

        if arch == "sdxl_illustrious":
            eff_steps = max(12, min(int(steps or 22), 40))
            eff_cfg = float(cfg) if cfg is not None else 5.5
            clean_neg = neg or (
                "bad quality, worst quality, worst detail, sketch, censor, watermark, text, "
                "signature, username, bad anatomy, bad hands, extra digits, missing fingers, blurry"
            )
            wf = {
                "4": {"inputs": {"ckpt_name": files["ckpt"]}, "class_type": "CheckpointLoaderSimple"},
                "10": {"inputs": {"clip": ["4", 1], "stop_at_clip_layer": -2}, "class_type": "CLIPSetLastLayer"},
                "5": {"inputs": {"width": w, "height": h, "batch_size": 1}, "class_type": "EmptyLatentImage"},
                "6": {"inputs": {"text": pos, "clip": ["10", 0]}, "class_type": "CLIPTextEncode"},
                "7": {"inputs": {"text": clean_neg, "clip": ["10", 0]}, "class_type": "CLIPTextEncode"},
                "3": {
                    "inputs": {
                        "seed": seed,
                        "steps": eff_steps,
                        "cfg": eff_cfg,
                        "sampler_name": "euler_ancestral",
                        "scheduler": "normal",
                        "denoise": 1.0,
                        "model": ["4", 0],
                        "positive": ["6", 0],
                        "negative": ["7", 0],
                        "latent_image": ["5", 0],
                    },
                    "class_type": "KSampler",
                },
                "8": {"inputs": {"samples": ["3", 0], "vae": ["4", 2]}, "class_type": "VAEDecode"},
                "9": {"inputs": {"filename_prefix": "Yachiyo_WAI", "images": ["8", 0]}, "class_type": "SaveImage"},
            }
            self._attach_hires_and_supersample(
                wf, arch, quality, w, h, seed, eff_cfg,
                model_ref=["4", 0], pos_ref=["6", 0], neg_ref=["7", 0], vae_ref=["4", 2],
                pass1_latent_ref=["3", 0], pass1_image_ref=["8", 0],
                save_node_id="9", prefix="Yachiyo_WAI", clip_ref=["10", 0],
            )
            return wf

        # 经典 SDXL Base 1.0 兜底
        eff_steps = max(8, min(int(steps or 15), 40))
        eff_cfg = float(cfg) if cfg is not None else 6.5
        clean_neg = neg or (
            "ugly, deformed, bad anatomy, bad hands, missing fingers, extra limbs, low quality, blurry, text, watermark"
        )
        wf = {
            "3": {
                "inputs": {
                    "seed": seed,
                    "steps": eff_steps,
                    "cfg": eff_cfg,
                    "sampler_name": "euler",
                    "scheduler": "normal",
                    "denoise": 1.0,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0],
                },
                "class_type": "KSampler",
            },
            "4": {"inputs": {"ckpt_name": files["ckpt"]}, "class_type": "CheckpointLoaderSimple"},
            "5": {"inputs": {"width": w, "height": h, "batch_size": 1}, "class_type": "EmptyLatentImage"},
            "6": {"inputs": {"text": pos, "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
            "7": {"inputs": {"text": clean_neg, "clip": ["4", 1]}, "class_type": "CLIPTextEncode"},
            "8": {"inputs": {"samples": ["3", 0], "vae": ["4", 2]}, "class_type": "VAEDecode"},
            "9": {"inputs": {"filename_prefix": "Yachiyo_SDXL", "images": ["8", 0]}, "class_type": "SaveImage"},
        }
        self._attach_hires_and_supersample(
            wf, arch, quality, w, h, seed, eff_cfg,
            model_ref=["4", 0], pos_ref=["6", 0], neg_ref=["7", 0], vae_ref=["4", 2],
            pass1_latent_ref=["3", 0], pass1_image_ref=["8", 0],
            save_node_id="9", prefix="Yachiyo_SDXL", clip_ref=["4", 1],
        )
        return wf

    def _kill_comfy_port(self):
        """安全结束当前占用 ComfyUI 端口的进程，让 Windows 瞬间 0 拷贝归零 19GB 统一内存"""
        if self._proc is not None and self._proc.poll() is None:
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(self._proc.pid)],
                    creationflags=CREATE_NO_WINDOW,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
            except Exception:
                pass
            self._proc = None
        try:
            out = subprocess.check_output(
                ["netstat", "-ano", "-p", "TCP"],
                creationflags=CREATE_NO_WINDOW,
                text=True,
                errors="ignore",
                timeout=5,
            )
            pids = set()
            for line in out.splitlines():
                if f":{self.port} " in line and "LISTENING" in line:
                    parts = line.split()
                    if parts and parts[-1].isdigit():
                        pids.add(parts[-1])
            for pid in pids:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", pid],
                    creationflags=CREATE_NO_WINDOW,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                )
        except Exception:
            pass

    def restart_service_cleanly(self) -> bool:
        """
        跨架构大模型切换专用：绕过 ComfyUI unload_models 的 GPU->CPU 拷贝，
        通过 6 秒级干净重启让系统 0 拷贝归零 19GB 统一显存，彻底杜绝 APU 内存提交溢出！
        """
        self._kill_comfy_port()
        for _ in range(10):
            if not self.is_running():
                break
            time.sleep(0.3)
        return self.ensure_service_started()

    def generate(
        self,
        prompt: str,
        negative: str = "",
        steps: Optional[int] = None,
        cfg: Optional[float] = None,
        width: int = 1024,
        height: int = 1024,
        model_id: Optional[str] = None,
        quality: Optional[str] = None,
    ) -> Dict[str, Any]:
        """向 ComfyUI 派发多模型多画质生图任务"""
        profile = self.resolve_effective_model(model_id)
        eff_quality = quality if quality in ("1k", "2k_hires", "4k_upscale", "4k_supersample") else self.selected_quality
        # 跨架构大模型切换时，通过干净重启 0 拷贝归零统一内存；同模型连续绘图则常驻显存秒出
        if self._last_loaded_model_id and self._last_loaded_model_id != profile["id"]:
            self.restart_service_cleanly()
        else:
            self.ensure_service_started()
        self._last_loaded_model_id = profile["id"]
        arch = profile["arch"]
        clean_pos = self._optimize_prompt(prompt, arch)
        clean_neg = (negative or "").strip()
        eff_steps = steps if (steps is not None and int(steps) > 0) else profile["default_steps"]
        eff_cfg = cfg if cfg is not None else profile["default_cfg"]

        seed = int(time.time() * 1000) % 1000000007
        workflow = self._build_workflow(
            profile=profile,
            pos=clean_pos,
            neg=clean_neg,
            steps=eff_steps,
            cfg=eff_cfg,
            width=width,
            height=height,
            seed=seed,
            quality=eff_quality,
        )

        data = json.dumps({"prompt": workflow}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/prompt",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        with _LOCAL_OPENER.open(req, timeout=15) as resp:
            res = json.loads(resp.read().decode("utf-8"))

        return {
            "ok": True,
            "prompt_id": res.get("prompt_id"),
            "seed": seed,
            "pos": clean_pos,
            "model_id": profile["id"],
            "model_name": profile["name"],
            "steps": eff_steps,
            "quality": eff_quality,
        }

    def wait_for_prompt_image(self, prompt_id: str, timeout: float = 240.0) -> Optional[Dict[str, Any]]:
        """轮询 ComfyUI /history/<prompt_id> 精准等待某次任务生成的图片信息（含队列丢失快速感知）"""
        if not prompt_id:
            return None
        t0 = time.time()
        empty_queue_streak = 0
        while time.time() - t0 < timeout:
            try:
                with _LOCAL_OPENER.open(f"{self.base_url}/history/{prompt_id}", timeout=5) as resp:
                    hist = json.loads(resp.read().decode("utf-8"))
                if prompt_id in hist:
                    rec = hist[prompt_id]
                    if (rec.get("status") or {}).get("status_str") == "error":
                        return None
                    for _nid, out in (rec.get("outputs") or {}).items():
                        imgs = out.get("images") or []
                        if imgs:
                            fn = imgs[0].get("filename")
                            if fn:
                                full = os.path.join(self.output_dir, fn)
                                size_kb = round(os.path.getsize(full) / 1024, 1) if os.path.exists(full) else 0
                                dims = ""
                                try:
                                    from PIL import Image
                                    with Image.open(full) as im:
                                        dims = f"{im.size[0]}×{im.size[1]}"
                                except Exception:
                                    pass
                                return {
                                    "name": fn,
                                    "path": full,
                                    "url": f"/api/comfy/image?file={urllib.parse.quote(fn)}",
                                    "size_kb": size_kb,
                                    "dims": dims,
                                }
                # 检查队列是否已空但 history 没有该任务（说明 ComfyUI 中途意外重启过，避免傻等超时）
                if time.time() - t0 > 6.0:
                    with _LOCAL_OPENER.open(f"{self.base_url}/queue", timeout=3) as qr:
                        q = json.loads(qr.read().decode("utf-8"))
                    if not (q.get("queue_running") or q.get("queue_pending")):
                        empty_queue_streak += 1
                        if empty_queue_streak >= 4:
                            return None
                    else:
                        empty_queue_streak = 0
            except Exception:
                pass
            time.sleep(0.8)
        return None

    def inspect_capabilities(self) -> Dict[str, Any]:
        """供八千代 Agent 实时巡检本地 ComfyUI 的已装模型、YOLO 检测器与高级自定义节点"""
        def _ls(sub: str) -> List[str]:
            d = os.path.join(self.models_dir, sub)
            if not os.path.isdir(d):
                return []
            return sorted(
                f for f in os.listdir(d)
                if os.path.isfile(os.path.join(d, f)) and not f.startswith(".")
            )

        online = self.is_running()
        node_checks = [
            "UltimateSDUpscale",
            "UltimateSDUpscaleNoUpscale",
            "YachiyoBBoxCrop",
            "YachiyoBBoxPasteBack",
            "SetLatentNoiseMask",
            "UNETLoader",
            "CLIPLoader",
            "ModelSamplingAuraFlow",
        ]
        nodes_ready: Dict[str, bool] = {}
        if online:
            for n in node_checks:
                try:
                    with _LOCAL_OPENER.open(f"{self.base_url}/object_info/{n}", timeout=2.5) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    nodes_ready[n] = (n in data)
                except Exception:
                    nodes_ready[n] = False
        else:
            for n in node_checks:
                nodes_ready[n] = False

        return {
            "online": online,
            "base_url": self.base_url,
            "output_dir": self.output_dir,
            "input_dir": os.path.join(self.comfy_dir, "input"),
            "active_model_id": self.selected_model_id,
            "active_quality": self.selected_quality,
            "assets": {
                "checkpoints": _ls("checkpoints"),
                "diffusion_models": _ls("diffusion_models"),
                "text_encoders": _ls("text_encoders"),
                "vae": _ls("vae"),
                "upscale_models": _ls("upscale_models"),
                "ultralytics_bbox": _ls(os.path.join("ultralytics", "bbox")),
            },
            "advanced_nodes_ready": nodes_ready,
            "workflow_tips": (
                "你可以用 comfy_run_workflow 直接派发任意 ComfyUI API JSON 工作流；"
                "若要 4K 精修+修手修脸，推荐直接调用 upscale_image(fix_hands=True, fix_face=True)，"
                "或自行编排 LoadImage -> YachiyoBBoxCrop(hand_yolov8s.pt) -> VAEEncode -> SetLatentNoiseMask -> KSampler(denoise=0.70) -> VAEDecode -> YachiyoBBoxPasteBack -> ImageScale(4K) -> UltimateSDUpscaleNoUpscale。"
            ),
        }

    def run_custom_workflow(self, workflow: Dict[str, Any], timeout: float = 240.0) -> Dict[str, Any]:
        """支持八千代自主编写并直接向 ComfyUI 提交任意 API JSON 工作流"""
        if not isinstance(workflow, dict) or not workflow:
            return {"ok": False, "error": "workflow 必须是非空字典"}

        # 检测是否跨架构大模型切换，避免 AMD 统一显存拷贝崩
        detected_model = None
        for node in workflow.values():
            if isinstance(node, dict):
                ct = node.get("class_type", "")
                if ct == "UNETLoader":
                    detected_model = "z_image_turbo"
                    break
                if ct == "CheckpointLoaderSimple":
                    ckpt = str((node.get("inputs") or {}).get("ckpt_name", "")).lower()
                    detected_model = "anime_wai" if "wai" in ckpt or "illustrious" in ckpt else "sdxl_base"

        if detected_model and self._last_loaded_model_id and self._last_loaded_model_id != detected_model:
            self.restart_service_cleanly()
        else:
            self.ensure_service_started()
        if detected_model:
            self._last_loaded_model_id = detected_model

        data = json.dumps({"prompt": workflow}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/prompt",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            with _LOCAL_OPENER.open(req, timeout=20) as resp:
                res = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as he:
            detail = ""
            try:
                detail = he.read().decode("utf-8", errors="ignore")[:800]
            except Exception:
                pass
            return {"ok": False, "error": f"ComfyUI 拒绝了工作流 (HTTP {he.code}): {detail}"}
        except Exception as e:
            return {"ok": False, "error": f"提交 ComfyUI 工作流失败: {e}"}

        pid = res.get("prompt_id")
        img = self.wait_for_prompt_image(pid, timeout=timeout)
        if not img:
            return {"ok": False, "prompt_id": pid, "error": "工作流执行失败或等待超时（未产出 SaveImage 输出），请检查节点连接或 ComfyUI 日志"}
        return {"ok": True, "prompt_id": pid, **img}

    def upscale_image_file(
        self,
        image_path: str,
        style: str = "anime",
        prompt: str = "",
        denoise: float = 0.45,
        target_max_side: int = 4608,
        fix_hands: bool = True,
        fix_face: bool = True,
    ) -> Dict[str, Any]:
        """
        专业级 4K 四阶段分块精绘重构（根治六根手指外星人 + 根治 400% 发丝糊线粘连！）：
        - Stage 1: LoadImage -> 2K 画布整体重绘 (消除低清噪点与模糊脏块)
        - Stage 2: YOLO 手部检测 (hand_yolov8s.pt) -> 1024 局部特写 + SetLatentNoiseMask 锁边 + 高 denoise=0.72 彻底抹掉六指重长完美五指 -> 无缝羽化贴回
        - Stage 3: YOLO 脸部检测 (face_yolov8m.pt) -> 896 局部特写精修瞳孔与面部神态 -> 无缝贴回
        - Stage 4: Lanczos 升至精准真 4K -> UltimateSDUpscaleNoUpscale (1024x1024 逐瓦片真重绘 + Band Pass 消缝) -> 400% 发梢零粘连商业级 4K 成品！
        """
        if not image_path or not os.path.isfile(image_path):
            return {"ok": False, "error": f"找不到待高清重绘的原图: {image_path}"}

        model_id = "z_image_turbo" if style in ("photo", "realistic", "real") else "anime_wai"
        profile = self.resolve_effective_model(model_id)
        if self._last_loaded_model_id and self._last_loaded_model_id != profile["id"]:
            self.restart_service_cleanly()
        else:
            self.ensure_service_started()
        self._last_loaded_model_id = profile["id"]

        arch = profile["arch"]
        files = profile["files"]

        # 复制到 ComfyUI/input/ 供 LoadImage 读取
        input_dir = os.path.join(self.comfy_dir, "input")
        os.makedirs(input_dir, exist_ok=True)
        ext = os.path.splitext(image_path)[1] or ".png"
        in_name = f"yachiyo_ref_{int(time.time() * 1000)}{ext}"
        in_path = os.path.join(input_dir, in_name)
        shutil.copy2(image_path, in_path)

        orig_w, orig_h = 1024, 1024
        try:
            from PIL import Image
            with Image.open(in_path) as im:
                orig_w, orig_h = im.size
        except Exception:
            pass

        # 黄金 2K 中间画布（长边 1920，严格 16 倍数）
        long_2k = 1920
        ratio = long_2k / float(max(orig_w, orig_h))
        w2 = max(1024, int(round(orig_w * ratio / 16) * 16))
        h2 = max(1024, int(round(orig_h * ratio / 16) * 16))

        # 目标真 4K 最终尺寸（长边 4096~4608，严格 16 倍数）
        ratio_4k = target_max_side / float(max(orig_w, orig_h))
        w4 = max(w2, int(round(orig_w * ratio_4k / 16) * 16))
        h4 = max(h2, int(round(orig_h * ratio_4k / 16) * 16))

        eff_denoise = max(0.25, min(0.65, float(denoise)))
        seed = int(time.time() * 1000) % 1000000007

        wf: Dict[str, Any] = {
            "1": {"inputs": {"image": in_name}, "class_type": "LoadImage"},
            "22": {
                "inputs": {"image": ["1", 0], "upscale_method": "lanczos", "width": w2, "height": h2, "crop": "disabled"},
                "class_type": "ImageScale",
            },
        }

        if arch == "z_image_turbo":
            pos_text = (prompt or "").strip() or "极高清精修重绘，锐利清晰的细节与自然光影，正常五指手部结构，8k超高清摄影质感"
            wf["2"] = {"inputs": {"unet_name": files["unet"], "weight_dtype": "default"}, "class_type": "UNETLoader"}
            wf["3"] = {"inputs": {"clip_name": files["clip"], "type": "lumina2", "device": "default"}, "class_type": "CLIPLoader"}
            wf["4"] = {"inputs": {"vae_name": files["vae"]}, "class_type": "VAELoader"}
            wf["5"] = {"inputs": {"model": ["2", 0], "shift": 3.0}, "class_type": "ModelSamplingAuraFlow"}
            wf["6"] = {"inputs": {"text": pos_text, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"}
            wf["7"] = {"inputs": {"conditioning": ["6", 0]}, "class_type": "ConditioningZeroOut"}
            model_ref, vae_ref, pos_ref, neg_ref = ["5", 0], ["4", 0], ["6", 0], ["7", 0]
            hand_pos_ref, hand_neg_ref = pos_ref, neg_ref
            p1_steps, p1_cfg, sampler_name, scheduler = 8, 1.0, "res_multistep", "simple"
            hand_steps, hand_denoise = 9, 0.65
            face_steps, face_denoise = 6, 0.34
            tile_steps, tile_denoise = 5, 0.25
        else:
            base_pos = self._optimize_prompt(prompt or "anime illustration, intricate details", arch)
            refine_pos = (
                f"{base_pos}, crisp clean lineart, ultra sharp hair strands, sharp focus, "
                "perfect anatomy, delicate detailed hands, five fingers, refined eyes, high-resolution commercial anime key visual"
            )
            refine_neg = (
                "bad quality, worst quality, lowres, blurry, messy lineart, smudged, muddy details, painterly blur, "
                "extra fingers, six fingers, 6 fingers, fused fingers, deformed hands, bad hands, mutated hands, missing fingers, "
                "bad anatomy, garbled text, distorted emblem, artifacts, jpeg artifacts, watermark, signature"
            )
            hand_pos = (
                "masterpiece, best quality, absurdres, beautiful delicate anime hands cupping warm glowing light, "
                "anatomically correct hands, strictly five fingers on each hand, slender graceful fingers, natural thumb and four fingers, "
                "crisp clean lineart, soft warm light on palms"
            )
            hand_neg = (
                "six fingers, 6 fingers, seven fingers, extra fingers, extra digits, fused fingers, webbed fingers, "
                "mutated hands, deformed hands, bad hands, poorly drawn hands, malformed fingers, polydactyly, missing fingers, "
                "blurry, messy lineart, bad anatomy, worst quality, lowres"
            )
            wf["2"] = {"inputs": {"ckpt_name": files["ckpt"]}, "class_type": "CheckpointLoaderSimple"}
            wf["3"] = {"inputs": {"clip": ["2", 1], "stop_at_clip_layer": -2}, "class_type": "CLIPSetLastLayer"}
            wf["6"] = {"inputs": {"text": refine_pos, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"}
            wf["7"] = {"inputs": {"text": refine_neg, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"}
            wf["8"] = {"inputs": {"text": hand_pos, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"}
            wf["9"] = {"inputs": {"text": hand_neg, "clip": ["3", 0]}, "class_type": "CLIPTextEncode"}
            model_ref, vae_ref, pos_ref, neg_ref = ["2", 0], ["2", 2], ["6", 0], ["7", 0]
            hand_pos_ref, hand_neg_ref = ["8", 0], ["9", 0]
            p1_steps, p1_cfg, sampler_name, scheduler = 18, 5.8, "euler_ancestral", "normal"
            hand_steps, hand_denoise = 26, 0.72
            face_steps, face_denoise = 16, 0.36
            tile_steps, tile_denoise = 8, 0.28

        # Stage 1: 2K 整体线稿重画
        wf["23"] = {"inputs": {"pixels": ["22", 0], "vae": vae_ref}, "class_type": "VAEEncode"}
        wf["24"] = {
            "inputs": {
                "seed": seed,
                "steps": p1_steps,
                "cfg": p1_cfg,
                "sampler_name": sampler_name,
                "scheduler": scheduler,
                "denoise": eff_denoise,
                "model": model_ref,
                "positive": pos_ref,
                "negative": neg_ref,
                "latent_image": ["23", 0],
            },
            "class_type": "KSampler",
        }
        wf["25"] = {
            "inputs": {
                "samples": ["24", 0],
                "vae": vae_ref,
                "tile_size": 512,
                "overlap": 64,
                "temporal_size": 64,
                "temporal_overlap": 8,
            },
            "class_type": "VAEDecodeTiled",
        }
        cur_img = ["25", 0]

        stages_used = ["2K精绘重画"]

        # Stage 2: YOLO 手部自动检测 + 1024 局部高重绘修手（根治六指）
        if fix_hands and self._has_detailer_installed() and self._has_bbox_model("hand_yolov8s.pt"):
            cur_img = self._attach_detailer_pass(
                wf, "40", cur_img, model_ref, vae_ref, hand_pos_ref, hand_neg_ref,
                yolo_model="hand_yolov8s.pt",
                seed=seed + 2441, steps=hand_steps, cfg=p1_cfg + (0.4 if arch != "z_image_turbo" else 0.0),
                sampler_name=sampler_name, scheduler=scheduler, denoise=hand_denoise,
                confidence=0.22, padding_ratio=0.48, target_size=1024, merge_all=True, feather_px=30,
            )
            stages_used.append(f"YOLO修手(denoise={hand_denoise})")

        # Stage 3: YOLO 脸部自动检测 + 896 局部精修眼眸
        if fix_face and self._has_detailer_installed() and self._has_bbox_model("face_yolov8m.pt"):
            cur_img = self._attach_detailer_pass(
                wf, "50", cur_img, model_ref, vae_ref, pos_ref, neg_ref,
                yolo_model="face_yolov8m.pt",
                seed=seed + 3557, steps=face_steps, cfg=p1_cfg,
                sampler_name=sampler_name, scheduler=scheduler, denoise=face_denoise,
                confidence=0.28, padding_ratio=0.38, target_size=896, merge_all=False, feather_px=24,
            )
            stages_used.append("YOLO修脸")

        # Stage 4: UltimateSDUpscaleNoUpscale 真 4K 分块逐瓦片精绘（根治发梢粘连！）
        used_tiled_4k = False
        if self._has_usdu_installed():
            cur_img = self._attach_tiled_4k_pass(
                wf, "60", cur_img, model_ref, pos_ref, neg_ref, vae_ref,
                target_w=w4, target_h=h4, seed=seed + 4679,
                steps=tile_steps, cfg=p1_cfg, sampler_name=sampler_name, scheduler=scheduler,
                denoise=tile_denoise, tile_size=1408,
            )
            used_tiled_4k = True
            stages_used.append("真4K分块瓦片精绘(1408px/tile)")

        wf["99"] = {
            "inputs": {
                "filename_prefix": "Yachiyo_Refine_4K_Tiled" if used_tiled_4k else "Yachiyo_Refine_2K",
                "images": cur_img,
            },
            "class_type": "SaveImage",
        }

        data = json.dumps({"prompt": wf}).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}/prompt",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        try:
            with _LOCAL_OPENER.open(req, timeout=20) as resp:
                res1 = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as he:
            detail = ""
            try:
                detail = he.read().decode("utf-8", errors="ignore")[:600]
            except Exception:
                pass
            return {"ok": False, "error": f"ComfyUI 拒绝工作流 (HTTP {he.code}): {detail}"}

        pid1 = res1.get("prompt_id")
        final_info = self.wait_for_prompt_image(pid1, timeout=600.0)
        if not final_info or not os.path.isfile(final_info.get("path", "")):
            return {"ok": False, "error": "ComfyUI 4K 分块精绘管线执行失败或超时，请检查 ComfyUI 日志"}

        # 若未装 USDU，兜底用 Lanczos 升至 4K
        if not used_tiled_4k:
            try:
                from PIL import Image, ImageFilter
                with Image.open(final_info["path"]) as im2:
                    im4 = im2.resize((w4, h4), Image.Resampling.LANCZOS)
                    im4 = im4.filter(ImageFilter.UnsharpMask(radius=1.0, percent=55, threshold=2))
                    out4_name = f"Yachiyo_Refine_4K_{int(time.time()) % 100000:05d}.png"
                    out4_path = os.path.join(self.output_dir, out4_name)
                    im4.save(out4_path, format="PNG", compress_level=4)
                    final_info = {
                        "name": out4_name,
                        "path": out4_path,
                        "url": f"/api/comfy/image?file={urllib.parse.quote(out4_name)}",
                        "size_kb": round(os.path.getsize(out4_path) / 1024, 1),
                        "dims": f"{w4}×{h4}",
                    }
                    stages_used.append("4K Lanczos兜底")
            except Exception:
                pass

        return {
            "ok": True,
            "prompt_id": pid1,
            "model_name": profile["name"],
            "upscaler": " + ".join(stages_used),
            "denoise": eff_denoise,
            "orig_dims": f"{orig_w}×{orig_h}",
            "refine_dims": f"{w2}×{h2}",
            **final_info,
        }

    def get_history_images(self, limit: int = 24) -> List[Dict[str, Any]]:
        """获取输出目录下的历史生成图像列表"""
        if not os.path.exists(self.output_dir):
            return []

        files = []
        for f in os.listdir(self.output_dir):
            if f.lower().endswith((".png", ".jpg", ".webp")) and not f.startswith("."):
                full = os.path.join(self.output_dir, f)
                try:
                    stat = os.stat(full)
                    files.append(
                        {
                            "name": f,
                            "size_kb": round(stat.st_size / 1024, 1),
                            "mtime": stat.st_mtime,
                            "time_str": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(stat.st_mtime)),
                            "url": f"/api/comfy/image?file={urllib.parse.quote(f)}",
                        }
                    )
                except Exception:
                    pass
        files.sort(key=lambda x: x["mtime"], reverse=True)
        return files[:limit]

    def get_live_log(self, max_lines: int = 38) -> Dict[str, Any]:
        """实时读取并解析 ComfyUI 推理控制台日志（对齐 GPT-SoVITS 监控面板格式）"""
        log_file = os.path.join(self.comfy_dir, "comfyui_service.log")
        lines: List[str] = []
        if os.path.exists(log_file):
            try:
                with open(log_file, "rb") as f:
                    f.seek(0, os.SEEK_END)
                    sz = f.tell()
                    f.seek(max(0, sz - 28000))
                    raw = f.read().decode("utf-8", errors="ignore")
                # 剥离 ComfyUI 控制台 ANSI 颜色转义码，保证前端终端干净整洁
                raw = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", raw)
                # 处理 tqdm 的 \r 覆盖行，保留最新有效帧
                raw_lines = []
                for chunk in raw.splitlines():
                    if "\r" in chunk:
                        sub = [s.strip() for s in chunk.split("\r") if s.strip()]
                        if sub:
                            raw_lines.append(sub[-1])
                    elif chunk.strip():
                        raw_lines.append(chunk.rstrip())
                lines = raw_lines[-max_lines:]
            except Exception as e:
                lines = [f"[Log Error] {e}"]

        speed = "--"
        step = "--"
        last_time = "--"
        progress = 0
        running = bool(self.progress.get("running"))

        for ln in reversed(lines):
            if speed == "--":
                m_spd = re.search(r"(\d+\.?\d*\s*(?:it/s|s/it))", ln)
                if m_spd:
                    speed = m_spd.group(1)
            if step == "--":
                m_st = re.search(r"\|\s*(\d+/\d+)\s*\[", ln)
                if m_st:
                    step = m_st.group(1)
            if last_time == "--":
                m_tm = re.search(r"Prompt executed in\s+([0-9.]+\s*seconds?|\d+:\d+:\d+)", ln)
                if m_tm:
                    last_time = m_tm.group(1).replace(" seconds", "s").replace(" second", "s")
            if progress == 0:
                m_pct = re.search(r"(\d{1,3})%\|", ln)
                if m_pct:
                    progress = int(m_pct.group(1))

        if self.progress.get("max"):
            step = f"{self.progress.get('value', 0)}/{self.progress.get('max', 0)}"
            progress = round(self.progress.get("value", 0) * 100 / max(1, self.progress.get("max", 1)))

        online = self.is_running()
        status_text = "GPU 采样推理中..." if running else ("待命就绪" if online else "ComfyUI 未启动")
        return {
            "ok": True,
            "online": online,
            "running": running,
            "speed": speed,
            "step": step,
            "last_time": last_time,
            "progress": progress if running else (100 if online else 0),
            "status_text": status_text,
            "lines": lines,
        }


comfy_bridge = ComfyBridge()
