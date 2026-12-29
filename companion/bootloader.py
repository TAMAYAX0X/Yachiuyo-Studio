# -*- coding: utf-8 -*-
"""
Yachiuyo Studio Bootloader - 启动自检、服务编排与配置引导服务
-------------------------------------------------------------
功能：
1. 在 Management Software.pyw 启动瞬间于 127.0.0.1:18998 提供极速加载与自检页面
2. 逐项静态自检 + 真实拉起并等待所有核心服务就绪后，才放行进入 Studio (18999)
3. 发现模块文件/环境缺失或启动异常时暂停放行，弹出警告并提供「跳过」与「引导配置」
4. 内置 5 大核心模块的完整配置指南与一键重检接口（全程严格无 Emoji）
"""
import os
import sys
import json
import time
import socket
import threading
import urllib.request
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from typing import Dict, Any, List, Callable, Optional

_LOCAL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _is_port_open(port: int, timeout: float = 0.4) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            return s.connect_ex(("127.0.0.1", port)) == 0
    except Exception:
        return False


def _http_ok(url: str, timeout: float = 1.2) -> bool:
    try:
        req = urllib.request.Request(url)
        with _LOCAL_OPENER.open(req, timeout=timeout) as resp:
            return 200 <= resp.status < 500
    except Exception:
        return False


def _file_ok(path: str, min_bytes: int = 1) -> bool:
    try:
        return os.path.isfile(path) and os.path.getsize(path) >= min_bytes
    except Exception:
        return False


def _dir_has_any(folder: str, exts: tuple, min_bytes: int = 1024) -> List[str]:
    found = []
    if not os.path.isdir(folder):
        return found
    for fn in os.listdir(folder):
        if fn.lower().endswith(exts):
            fp = os.path.join(folder, fn)
            if _file_ok(fp, min_bytes):
                found.append(fn)
    return sorted(found)


def build_module_guides(base_dir: str, comfy_dir: str) -> Dict[str, Dict[str, Any]]:
    """生成每个模块的详细配置说明与操作步骤（严格无 Emoji，路径与本机架构 100% 对齐）"""
    return {
        "bridge": {
            "id": "bridge",
            "name": "伴侣核心网关",
            "en_name": "COMPANION BRIDGE",
            "port": "18999",
            "required": True,
            "summary": "负责承载 Yachiuyo Studio 桌面交互界面、多步自主 Agent 调度、长期记忆库与全部本地插件路由。",
            "requirements": [
                "Python 3.10 独立解释器（推荐安装路径：C:\\Users\\<用户名>\\AppData\\Local\\Programs\\Python\\Python310\\python.exe）",
                f"核心网关脚本：{os.path.join(base_dir, 'companion', 'bridge.py')}",
                f"前端工作台入口：{os.path.join(base_dir, 'studio', 'assets', 'index.html')}",
                f"全局配置文件：{os.path.join(base_dir, 'config.json')}",
            ],
            "steps": [
                {
                    "title": "确认 Python 3.10 环境",
                    "desc": "确保本机已安装 Python 3.10，并将其路径与 Management Software.pyw 顶部 TARGET_PY 保持一致。",
                    "cmd": "python --version",
                },
                {
                    "title": "校验核心依赖库",
                    "desc": "在项目根目录安装网关运行所需的基础依赖（websockets、Pillow、requests 等）。",
                    "cmd": f'cd /d "{base_dir}" && python -m pip install pillow websockets requests',
                },
                {
                    "title": "检查配置文件与目录完整性",
                    "desc": "确保 companion/bridge.py、studio/assets/index.html 与 config.json 均存在且语法正常。",
                    "cmd": f'python -m py_compile "{os.path.join(base_dir, "companion", "bridge.py")}"',
                },
                {
                    "title": "重新自检并拉起",
                    "desc": "修复完成后点击下方「重新自检」，启动器会自动在 127.0.0.1:18999 拉起网关并校验响应。",
                    "cmd": "",
                },
            ],
        },
        "llm_api": {
            "id": "llm_api",
            "name": "大语言模型路由",
            "en_name": "LLM API ROUTING",
            "port": "CONFIG",
            "required": False,
            "summary": "为八千代提供对话推理、多模态视觉识图（Gemini）与国内直连高速思考（DeepSeek）的模型通道配置。",
            "requirements": [
                f"配置文件路径：{os.path.join(base_dir, 'config.json')}",
                "在 apis 列表中至少配置一条包含有效 api_key 的模型通道（推荐 Gemini 3.5 Flash + DeepSeek-V3 双路由）",
            ],
            "steps": [
                {
                    "title": "准备模型 API Key",
                    "desc": "前往 Google AI Studio（Gemini）或 DeepSeek 开放平台申请 API Key，建议同时准备主备双通道。",
                    "cmd": "",
                },
                {
                    "title": "写入 config.json 或跳过后在设置页填写",
                    "desc": "可直接编辑 D:\\huoban\\config.json 中的 apis 节点，或先点击「跳过」进入 Studio 后，在左下角「引擎与 API 路由」可视化填写保存。",
                    "cmd": f'notepad "{os.path.join(base_dir, "config.json")}"',
                },
                {
                    "title": "配置字段参考",
                    "desc": "确保 apis 数组中至少有一项 enabled 为 true 且 api_key 非空，例如 Gemini 通道与 DeepSeek 通道。",
                    "cmd": '{"apis": [{"name": "DeepSeek", "api_key": "sk-你的密钥", "enabled": true}]}',
                },
                {
                    "title": "点击重新自检生效",
                    "desc": "保存 config.json 后点击下方「重新自检」，验证路由状态变为已就绪即可。",
                    "cmd": "",
                },
            ],
        },
        "sovits": {
            "id": "sovits",
            "name": "GPT-SoVITS 语音引擎",
            "en_name": "GPT-SOVITS V2 TTS",
            "port": "9880",
            "required": False,
            "summary": "本地高精度日文/中文声线合成引擎，驱动月见八千代的专属语音播报与实时情绪口型同步。",
            "requirements": [
                f"引擎主目录：{os.path.join(base_dir, 'GPT-SoVITS')}",
                f"API V2 启动脚本：{os.path.join(base_dir, 'GPT-SoVITS', 'api_v2.py')}",
                f"推理配置文件：{os.path.join(base_dir, 'GPT-SoVITS', 'GPT_SoVITS', 'configs', 'tts_infer.yaml')}",
                f"预训练底模权重：{os.path.join(base_dir, 'GPT-SoVITS', 'GPT_SoVITS', 'pretrained_models', 'gsv-v2final-pretrained')}",
                f"八千代参考音频：{os.path.join(base_dir, 'voice_samples', 'yachiyo_ref_sentence1.wav')}",
            ],
            "steps": [
                {
                    "title": "部署 GPT-SoVITS V2 源码目录",
                    "desc": "将 GPT-SoVITS 项目完整放置于 D:\\huoban\\GPT-SoVITS 目录，确保根目录下存在 api_v2.py。",
                    "cmd": f'dir "{os.path.join(base_dir, "GPT-SoVITS", "api_v2.py")}"',
                },
                {
                    "title": "放置预训练模型与参考音频",
                    "desc": "将 gsv-v2final-pretrained（s1bert25hz 与 s2G2333k.pth）、chinese-roberta-wwm-ext-large、chinese-hubert-base 放入 GPT_SoVITS/pretrained_models/，并确认参考音频存在于 voice_samples/。",
                    "cmd": f'dir "{os.path.join(base_dir, "GPT-SoVITS", "GPT_SoVITS", "pretrained_models")}"',
                },
                {
                    "title": "核对 tts_infer.yaml 推理配置",
                    "desc": "检查 GPT_SoVITS/configs/tts_infer.yaml 中 custom/v2 的权重路径与本机文件完全一致。",
                    "cmd": f'notepad "{os.path.join(base_dir, "GPT-SoVITS", "GPT_SoVITS", "configs", "tts_infer.yaml")}"',
                },
                {
                    "title": "手动测试拉起 9880 端口",
                    "desc": "如启动超时，可在终端运行下方指令排查依赖缺失，修复后点击「重新自检」。",
                    "cmd": f'cd /d "{os.path.join(base_dir, "GPT-SoVITS")}" && python api_v2.py -a 127.0.0.1 -p 9880 -c GPT_SoVITS/configs/tts_infer.yaml',
                },
            ],
        },
        "comfyui": {
            "id": "comfyui",
            "name": "ComfyUI 神经绘卷引擎",
            "en_name": "COMFYUI ROCM STUDIO",
            "port": "8188",
            "required": False,
            "summary": "基于 AMD ROCm 统一显存加速的本地绘图推理引擎，支持 WAI-Illustrious v16、Z-Image-Turbo 6B 与 4K 分块精绘修手工作流。",
            "requirements": [
                f"ComfyUI 主程序：{os.path.join(comfy_dir, 'main.py')}",
                f"独立虚拟环境 Python：{os.path.join(comfy_dir, '.venv', 'Scripts', 'python.exe')}",
                f"绘图大模型（至少一项）：{os.path.join(comfy_dir, 'models', 'checkpoints')} 或 {os.path.join(comfy_dir, 'models', 'diffusion_models')}",
                f"4K 分块与修手节点：{os.path.join(comfy_dir, 'custom_nodes', 'ComfyUI_UltimateSDUpscale')} 与 yachiyo_detailer.py",
                f"YOLO 手/脸检测权重：{os.path.join(comfy_dir, 'models', 'ultralytics', 'bbox')}（hand_yolov8s.pt / face_yolov8m.pt）",
            ],
            "steps": [
                {
                    "title": "准备 ComfyUI 主目录与独立 .venv",
                    "desc": "将 ComfyUI 安装在 D:\\ComfyUI，并确认 .venv\\Scripts\\python.exe 已正确安装适配显卡的 PyTorch（AMD ROCm 或 CUDA）。",
                    "cmd": f'"{os.path.join(comfy_dir, ".venv", "Scripts", "python.exe")}" -c "import torch; print(torch.__version__, torch.cuda.is_available())"',
                },
                {
                    "title": "落盘绘图模型文件",
                    "desc": "二次元推荐 waiIllustriousSDXL_v160.safetensors 放入 models/checkpoints/；写实中文推荐 z_image_turbo_bf16.safetensors + qwen_3_4b.safetensors + ae.safetensors 分别放入对应目录。",
                    "cmd": f'dir "{os.path.join(comfy_dir, "models", "checkpoints")}"',
                },
                {
                    "title": "校验 4K 分块与 YOLO 修手扩展",
                    "desc": "确保 custom_nodes/ComfyUI_UltimateSDUpscale、custom_nodes/yachiyo_detailer.py 以及 models/ultralytics/bbox/ 下两枚 .pt 权重已就位。",
                    "cmd": f'dir "{os.path.join(comfy_dir, "models", "ultralytics", "bbox")}"',
                },
                {
                    "title": "验证 8188 服务启动",
                    "desc": "若端口未就绪，可查看 D:\\ComfyUI\\comfyui_service.log 定位具体报错，修复后点击「重新自检」。",
                    "cmd": f'"{os.path.join(comfy_dir, ".venv", "Scripts", "python.exe")}" "{os.path.join(comfy_dir, "main.py")}" --listen 127.0.0.1 --port 8188 --disable-auto-launch',
                },
            ],
        },
        "clash": {
            "id": "clash",
            "name": "内嵌隔离代理沙盒",
            "en_name": "MIHOMO SANDBOX",
            "port": "17899",
            "required": False,
            "summary": "专为八千代独立运行的外网代理内核副本（仅绑定 17899/19099），零干扰本机系统代理与其它桌面应用。",
            "requirements": [
                f"Mihomo 独立内核：{os.path.join(base_dir, 'runtime', 'clash', 'yachiyo_mihomo.exe')}",
                f"地理规则数据库：{os.path.join(base_dir, 'runtime', 'clash', 'Country.mmdb')} / geoip.dat / geosite.dat",
            ],
            "steps": [
                {
                    "title": "准备 Mihomo 内核可执行文件",
                    "desc": "下载 Mihomo (Clash Meta) Windows amd64 二进制文件，重命名为 yachiyo_mihomo.exe 并放入 D:\\huoban\\runtime\\clash\\。",
                    "cmd": f'dir "{os.path.join(base_dir, "runtime", "clash")}"',
                },
                {
                    "title": "补齐 GeoIP 与 GeoSite 数据库",
                    "desc": "将 Country.mmdb、geoip.dat、geosite.dat 三个规则文件一并放置于 D:\\huoban\\runtime\\clash\\ 目录下。",
                    "cmd": "",
                },
                {
                    "title": "进入 Studio 导入订阅链接",
                    "desc": "文件就绪后，可在 Studio 的「引擎与 API 路由 → 内嵌独立代理沙盒」中粘贴机场订阅 URL 一键启动，若使用本机系统代理也可直接跳过此模块。",
                    "cmd": "",
                },
            ],
        },
    }


class BootCoordinator:
    """管理所有服务的自检、错峰拉起、实时状态广播、跳过与重新自检"""

    MODULE_ORDER = ["bridge", "llm_api", "sovits", "comfyui", "clash"]

    def __init__(
        self,
        base_dir: str,
        comfy_dir: str = r"D:\ComfyUI",
        starters: Optional[Dict[str, Callable[[], None]]] = None,
        logger: Optional[Callable[[str], None]] = None,
    ):
        self.base_dir = os.path.abspath(base_dir)
        self.comfy_dir = os.path.abspath(comfy_dir)
        self.starters = starters or {}
        self.log = logger or (lambda msg: None)
        self.guides = build_module_guides(self.base_dir, self.comfy_dir)

        self._lock = threading.RLock()
        self._stop_event = threading.Event()
        self._skipped_ids = set()
        self._worker_started = False
        self._recheck_requested = False

        self.phase = "initializing"  # initializing | checking | starting | attention | ready
        self.headline = "正在初始化启动自检序列..."
        self.progress = 4
        self.all_ready = False
        self.target_url = "http://127.0.0.1:18999/"

        self.modules: Dict[str, Dict[str, Any]] = {}
        for mid in self.MODULE_ORDER:
            g = self.guides[mid]
            self.modules[mid] = {
                "id": mid,
                "name": g["name"],
                "en_name": g["en_name"],
                "port": g["port"],
                "required": g["required"],
                "status": "pending",  # pending | checking | starting | ready | missing | failed | skipped
                "detail": "等待自检",
                "checks": [],
                "missing_items": [],
            }

    # ------------------------------------------------------------------
    # 各模块静态完整性自检
    # ------------------------------------------------------------------
    def _inspect_bridge(self) -> List[Dict[str, Any]]:
        py310 = sys.executable
        bridge_py = os.path.join(self.base_dir, "companion", "bridge.py")
        index_html = os.path.join(self.base_dir, "studio", "assets", "index.html")
        cfg_json = os.path.join(self.base_dir, "config.json")
        return [
            {"label": "Python 3.10 运行时", "path": py310, "ok": _file_ok(py310) or _file_ok(sys.executable)},
            {"label": "核心网关脚本 bridge.py", "path": bridge_py, "ok": _file_ok(bridge_py, 100)},
            {"label": "Studio 前端入口 index.html", "path": index_html, "ok": _file_ok(index_html, 100)},
            {"label": "主配置文件 config.json", "path": cfg_json, "ok": _file_ok(cfg_json, 2)},
        ]

    def _inspect_llm_api(self) -> List[Dict[str, Any]]:
        cfg_json = os.path.join(self.base_dir, "config.json")
        has_cfg = _file_ok(cfg_json, 2)
        valid_channels = []
        if has_cfg:
            try:
                with open(cfg_json, "r", encoding="utf-8") as f:
                    data = json.load(f)
                apis = data.get("apis")
                if isinstance(apis, list):
                    for item in apis:
                        if isinstance(item, dict) and item.get("enabled", True):
                            k = str(item.get("api_key") or item.get("key") or "").strip()
                            if len(k) >= 8:
                                valid_channels.append(str(item.get("name") or "未命名通道"))
                elif isinstance(apis, dict):
                    for name, item in apis.items():
                        if isinstance(item, dict) and str(item.get("api_key") or "").strip():
                            valid_channels.append(name)
            except Exception:
                pass
        return [
            {"label": "配置文件 config.json 可读取", "path": cfg_json, "ok": has_cfg},
            {
                "label": f"至少配置一个有效对话模型通道（当前有效：{len(valid_channels)} 个）",
                "path": "config.json -> apis[].api_key",
                "ok": len(valid_channels) > 0,
            },
        ]

    def _inspect_sovits(self) -> List[Dict[str, Any]]:
        gpt_root = os.path.join(self.base_dir, "GPT-SoVITS")
        api_v2 = os.path.join(gpt_root, "api_v2.py")
        yaml_cfg = os.path.join(gpt_root, "GPT_SoVITS", "configs", "tts_infer.yaml")
        pre_dir = os.path.join(gpt_root, "GPT_SoVITS", "pretrained_models", "gsv-v2final-pretrained")
        has_weights = len(_dir_has_any(pre_dir, (".ckpt", ".pth"), min_bytes=1024 * 1024)) >= 2

        ref_wav = os.path.join(self.base_dir, "voice_samples", "yachiyo_ref_sentence1.wav")
        try:
            cfg_json = os.path.join(self.base_dir, "config.json")
            if _file_ok(cfg_json):
                with open(cfg_json, "r", encoding="utf-8") as f:
                    sc = (json.load(f).get("sovits") or {})
                if sc.get("refer_wav_path"):
                    ref_wav = os.path.normpath(sc["refer_wav_path"])
        except Exception:
            pass

        return [
            {"label": "GPT-SoVITS V2 主服务脚本", "path": api_v2, "ok": _file_ok(api_v2, 100)},
            {"label": "推理配置文件 tts_infer.yaml", "path": yaml_cfg, "ok": _file_ok(yaml_cfg, 50)},
            {"label": "V2 预训练底模权重 (.ckpt / .pth)", "path": pre_dir, "ok": has_weights},
            {"label": "角色参考声线音频 (.wav)", "path": ref_wav, "ok": _file_ok(ref_wav, 1024)},
        ]

    def _inspect_comfyui(self) -> List[Dict[str, Any]]:
        main_py = os.path.join(self.comfy_dir, "main.py")
        venv_py = os.path.join(self.comfy_dir, ".venv", "Scripts", "python.exe")
        ckpts = _dir_has_any(os.path.join(self.comfy_dir, "models", "checkpoints"), (".safetensors", ".ckpt"), 50 * 1024 * 1024)
        diffs = _dir_has_any(os.path.join(self.comfy_dir, "models", "diffusion_models"), (".safetensors", ".gguf"), 50 * 1024 * 1024)
        usdu = os.path.join(self.comfy_dir, "custom_nodes", "ComfyUI_UltimateSDUpscale", "usdu_nodes.py")
        detailer = os.path.join(self.comfy_dir, "custom_nodes", "yachiyo_detailer.py")
        hand_pt = os.path.join(self.comfy_dir, "models", "ultralytics", "bbox", "hand_yolov8s.pt")
        face_pt = os.path.join(self.comfy_dir, "models", "ultralytics", "bbox", "face_yolov8m.pt")
        return [
            {"label": "ComfyUI 主入口 main.py", "path": main_py, "ok": _file_ok(main_py, 100)},
            {"label": "ROCm/CUDA 独立虚拟环境 (.venv)", "path": venv_py, "ok": _file_ok(venv_py, 1000)},
            {
                "label": f"本地绘图大模型（检测到 {len(ckpts) + len(diffs)} 个）",
                "path": os.path.join(self.comfy_dir, "models"),
                "ok": (len(ckpts) + len(diffs)) > 0,
            },
            {
                "label": "4K 分块与 YOLO 修手修脸扩展",
                "path": os.path.join(self.comfy_dir, "custom_nodes"),
                "ok": _file_ok(usdu) and _file_ok(detailer) and _file_ok(hand_pt, 1024 * 1024) and _file_ok(face_pt, 1024 * 1024),
            },
        ]

    def _inspect_clash(self) -> List[Dict[str, Any]]:
        clash_dir = os.path.join(self.base_dir, "runtime", "clash")
        exe_p = os.path.join(clash_dir, "yachiyo_mihomo.exe")
        mmdb = os.path.join(clash_dir, "Country.mmdb")
        geoip = os.path.join(clash_dir, "geoip.dat")
        geosite = os.path.join(clash_dir, "geosite.dat")
        return [
            {"label": "Mihomo 隔离内核可执行文件", "path": exe_p, "ok": _file_ok(exe_p, 1024 * 1024)},
            {
                "label": "GeoIP / GeoSite 路由规则库",
                "path": clash_dir,
                "ok": _file_ok(mmdb, 1024) and _file_ok(geoip, 1024) and _file_ok(geosite, 1024),
            },
        ]

    def _run_static_check(self, mid: str) -> bool:
        fn_map = {
            "bridge": self._inspect_bridge,
            "llm_api": self._inspect_llm_api,
            "sovits": self._inspect_sovits,
            "comfyui": self._inspect_comfyui,
            "clash": self._inspect_clash,
        }
        checks = fn_map[mid]()
        missing = [c["label"] for c in checks if not c["ok"]]
        with self._lock:
            m = self.modules[mid]
            m["checks"] = checks
            m["missing_items"] = missing
            if missing and mid not in self._skipped_ids:
                m["status"] = "missing"
                m["detail"] = f"缺失 {len(missing)} 项必要组件"
                return False
        return True

    # ------------------------------------------------------------------
    # 启动主协程：自检 -> 拉起 -> 等待就绪 -> 全部完成后放行
    # ------------------------------------------------------------------
    def start_sequence(self):
        with self._lock:
            if self._worker_started:
                return
            self._worker_started = True
        threading.Thread(target=self._run_loop, daemon=True).start()

    def _recalc_progress(self):
        with self._lock:
            weights = {
                "pending": 0.0,
                "checking": 0.2,
                "starting": 0.55,
                "missing": 0.35,
                "failed": 0.35,
                "skipped": 1.0,
                "ready": 1.0,
            }
            total = sum(weights.get(self.modules[mid]["status"], 0.0) for mid in self.MODULE_ORDER)
            pct = int(round((total / len(self.MODULE_ORDER)) * 100))
            self.progress = max(5, min(100, pct))

            unresolved = [
                mid for mid in self.MODULE_ORDER
                if self.modules[mid]["status"] in ("missing", "failed") and mid not in self._skipped_ids
            ]
            done_all = all(
                self.modules[mid]["status"] in ("ready", "skipped")
                for mid in self.MODULE_ORDER
            )
            if done_all and self.modules["bridge"]["status"] == "ready":
                self.all_ready = True
                self.phase = "ready"
                self.progress = 100
                self.headline = "全部核心服务已就绪，正在进入 Yachiuyo Studio"
            elif unresolved:
                self.phase = "attention"
                names = "、".join(self.modules[mid]["name"] for mid in unresolved)
                self.headline = f"自检发现异常项：{names}"

    def _wait_service_ready(self, mid: str, checker: Callable[[], bool], timeout: float, starting_text: str) -> bool:
        t0 = time.time()
        while not self._stop_event.is_set() and (time.time() - t0 < timeout):
            if mid in self._skipped_ids:
                return False
            if checker():
                return True
            elapsed = int(time.time() - t0)
            with self._lock:
                self.modules[mid]["detail"] = f"{starting_text}（已耗时 {elapsed}s）"
            self._recalc_progress()
            time.sleep(0.6)
        return checker()

    def _run_one_pass(self):
        # 1. 全量静态环境自检
        with self._lock:
            self.phase = "checking"
            self.headline = "正在执行运行环境与核心组件自检..."
        for mid in self.MODULE_ORDER:
            if mid in self._skipped_ids:
                with self._lock:
                    self.modules[mid]["status"] = "skipped"
                    self.modules[mid]["detail"] = "已由用户跳过"
                continue
            with self._lock:
                self.modules[mid]["status"] = "checking"
                self.modules[mid]["detail"] = "正在校验本地组件..."
            self._recalc_progress()
            ok = self._run_static_check(mid)
            if ok and mid in ("llm_api", "clash"):
                with self._lock:
                    self.modules[mid]["status"] = "ready"
                    self.modules[mid]["detail"] = "配置完整" if mid == "llm_api" else "沙盒内核就绪"
            time.sleep(0.18)

        self._recalc_progress()

        # 2. 并行/错峰拉起所有静态检测通过的服务，且等待其真实端口就绪
        service_specs = [
            (
                "bridge",
                lambda: _http_ok("http://127.0.0.1:18999/api/status", 1.0),
                35.0,
                "正在拉起伴侣核心网关 (18999)...",
                "初始化网关监听",
            ),
            (
                "sovits",
                lambda: _is_port_open(9880, 0.5),
                95.0,
                "正在拉起 GPT-SoVITS V2 语音合成引擎 (9880)...",
                "加载声线与模型权重",
            ),
            (
                "comfyui",
                lambda: _http_ok("http://127.0.0.1:8188/system_stats", 1.2),
                95.0,
                "正在拉起 ComfyUI 神经绘卷引擎 (8188)...",
                "初始化 ROCm 显存与自定义节点",
            ),
        ]

        # 先把 bridge 拉起并等待就绪，再并发拉起 sovits 和 comfyui（缩短总冷启动耗时）
        def _launch_and_wait(mid, probe, timeout, headline, sub_text):
            with self._lock:
                if self.modules[mid]["status"] in ("missing", "skipped", "ready"):
                    return
                self.modules[mid]["status"] = "starting"
                self.modules[mid]["detail"] = sub_text
                self.phase = "starting"
                self.headline = headline
            self._recalc_progress()

            if not probe():
                starter = self.starters.get(mid)
                if starter:
                    try:
                        starter()
                    except Exception as e:
                        self.log(f"[Bootloader] 启动 {mid} 异常: {e}")

            ok = self._wait_service_ready(mid, probe, timeout, sub_text)
            with self._lock:
                if mid in self._skipped_ids:
                    self.modules[mid]["status"] = "skipped"
                    self.modules[mid]["detail"] = "已由用户跳过"
                elif ok:
                    self.modules[mid]["status"] = "ready"
                    self.modules[mid]["detail"] = "服务在线"
                else:
                    self.modules[mid]["status"] = "failed"
                    self.modules[mid]["detail"] = "服务启动超时或进程异常退出"
                    if "端口未能按时就绪" not in self.modules[mid]["missing_items"]:
                        self.modules[mid]["missing_items"].append("服务进程启动超时或端口无响应")
            self._recalc_progress()

        # 第一优先级：Bridge 必须先起
        _launch_and_wait(*service_specs[0])

        # 第二优先级：SoVITS 与 ComfyUI 轻微错峰并行启动（既避免瞬时 I/O 争抢又节省一半等待时间）
        threads = []
        for idx, spec in enumerate(service_specs[1:]):
            if idx > 0:
                time.sleep(1.2)
            t = threading.Thread(target=_launch_and_wait, args=spec, daemon=True)
            t.start()
            threads.append(t)

        # 动态更新主提示文案，让用户看到正在拉起哪几个服务
        while any(t.is_alive() for t in threads) and not self._stop_event.is_set():
            with self._lock:
                starting_names = [
                    f"{self.modules[m]['name']} ({self.modules[m]['port']})"
                    for m in ("sovits", "comfyui")
                    if self.modules[m]["status"] == "starting"
                ]
                if starting_names:
                    self.phase = "starting"
                    self.headline = "正在拉起 " + "、".join(starting_names)
            self._recalc_progress()
            time.sleep(0.4)

        for t in threads:
            t.join(timeout=2)

        self._recalc_progress()

    def _run_loop(self):
        self._run_one_pass()
        while not self._stop_event.is_set() and not self.all_ready:
            if self._recheck_requested:
                with self._lock:
                    self._recheck_requested = False
                self._run_one_pass()
            else:
                self._recalc_progress()
                time.sleep(0.4)

    # ------------------------------------------------------------------
    # 用户交互控制：跳过 / 重新自检 / 快照读取（含只读演示模式）
    # ------------------------------------------------------------------
    def skip_module(self, module_id: str) -> Dict[str, Any]:
        with self._lock:
            if module_id == "all_missing":
                for mid in self.MODULE_ORDER:
                    if self.modules[mid]["status"] in ("missing", "failed") and not self.modules[mid]["required"]:
                        self._skipped_ids.add(mid)
                        self.modules[mid]["status"] = "skipped"
                        self.modules[mid]["detail"] = "已由用户跳过"
            elif module_id in self.modules:
                self._skipped_ids.add(module_id)
                self.modules[module_id]["status"] = "skipped"
                self.modules[module_id]["detail"] = "已由用户跳过"
        self._recalc_progress()
        return self.get_snapshot()

    def trigger_recheck(self, module_id: Optional[str] = None) -> Dict[str, Any]:
        with self._lock:
            if module_id and module_id in self._skipped_ids:
                self._skipped_ids.discard(module_id)
            elif not module_id:
                self._skipped_ids.clear()
            for mid in self.MODULE_ORDER:
                if (not module_id or mid == module_id) and self.modules[mid]["status"] in ("missing", "failed", "skipped"):
                    self.modules[mid]["status"] = "pending"
                    self.modules[mid]["detail"] = "准备重新自检"
            self.all_ready = False
            self._recheck_requested = True
        return self.get_snapshot()

    def get_snapshot(self, demo_missing: str = "") -> Dict[str, Any]:
        """返回实时启动状态快照；支持只读 demo_missing 演示参数以预览各模块警告与引导页"""
        if demo_missing:
            return self._build_demo_snapshot(demo_missing)
        with self._lock:
            ordered = [dict(self.modules[mid]) for mid in self.MODULE_ORDER]
            missing_list = [
                m for m in ordered if m["status"] in ("missing", "failed")
            ]
            return {
                "phase": self.phase,
                "headline": self.headline,
                "progress": self.progress,
                "all_ready": self.all_ready,
                "target_url": self.target_url,
                "modules": ordered,
                "missing_modules": missing_list,
                "guides": self.guides,
            }

    def _build_demo_snapshot(self, demo_missing: str) -> Dict[str, Any]:
        """纯内存只读演示快照：不改动任何本机文件与服务，用于测试验证缺失弹窗与每项引导配置页"""
        req_ids = set(self.MODULE_ORDER) if demo_missing == "all" else {
            x.strip() for x in demo_missing.split(",") if x.strip() in self.guides
        }
        if not req_ids:
            req_ids = {"sovits", "comfyui"}

        demo_missing_checks = {
            "bridge": [
                {"label": "Python 3.10+ 运行时", "path": sys.executable, "ok": True},
                {"label": "核心网关脚本 bridge.py", "path": os.path.join(self.base_dir, "companion", "bridge.py"), "ok": False},
                {"label": "Studio 前端入口 index.html", "path": os.path.join(self.base_dir, "studio", "assets", "index.html"), "ok": True},
                {"label": "主配置文件 config.json", "path": os.path.join(self.base_dir, "config.json"), "ok": False},
            ],
            "llm_api": [
                {"label": "配置文件 config.json 可读取", "path": os.path.join(self.base_dir, "config.json"), "ok": True},
                {"label": "至少配置一个有效对话模型通道（当前有效：0 个）", "path": "config.json -> apis[].api_key", "ok": False},
            ],
            "sovits": [
                {"label": "GPT-SoVITS V2 主服务脚本", "path": os.path.join(self.base_dir, "GPT-SoVITS", "api_v2.py"), "ok": True},
                {"label": "推理配置文件 tts_infer.yaml", "path": os.path.join(self.base_dir, "GPT-SoVITS", "GPT_SoVITS", "configs", "tts_infer.yaml"), "ok": True},
                {"label": "V2 预训练底模权重 (.ckpt / .pth)", "path": os.path.join(self.base_dir, "GPT-SoVITS", "GPT_SoVITS", "pretrained_models", "gsv-v2final-pretrained"), "ok": False},
                {"label": "角色参考声线音频 (.wav)", "path": os.path.join(self.base_dir, "voice_samples", "yachiyo_ref_sentence1.wav"), "ok": False},
            ],
            "comfyui": [
                {"label": "ComfyUI 主入口 main.py", "path": os.path.join(self.comfy_dir, "main.py"), "ok": True},
                {"label": "ROCm/CUDA 独立虚拟环境 (.venv)", "path": os.path.join(self.comfy_dir, ".venv", "Scripts", "python.exe"), "ok": False},
                {"label": "本地绘图大模型（检测到 0 个）", "path": os.path.join(self.comfy_dir, "models"), "ok": False},
                {"label": "4K 分块与 YOLO 修手修脸扩展", "path": os.path.join(self.comfy_dir, "custom_nodes"), "ok": False},
            ],
            "clash": [
                {"label": "Mihomo 隔离内核可执行文件", "path": os.path.join(self.base_dir, "runtime", "clash", "yachiyo_mihomo.exe"), "ok": False},
                {"label": "GeoIP / GeoSite 路由规则库", "path": os.path.join(self.base_dir, "runtime", "clash"), "ok": False},
            ],
        }

        mods = []
        missing_list = []
        for mid in self.MODULE_ORDER:
            g = self.guides[mid]
            if mid in req_ids:
                checks = demo_missing_checks[mid]
                miss_labels = [c["label"] for c in checks if not c["ok"]]
                m = {
                    "id": mid,
                    "name": g["name"],
                    "en_name": g["en_name"],
                    "port": g["port"],
                    "required": g["required"],
                    "status": "missing",
                    "detail": f"缺失 {len(miss_labels)} 项必要组件",
                    "checks": checks,
                    "missing_items": miss_labels,
                }
                missing_list.append(m)
            else:
                m = {
                    "id": mid,
                    "name": g["name"],
                    "en_name": g["en_name"],
                    "port": g["port"],
                    "required": g["required"],
                    "status": "ready",
                    "detail": "服务在线",
                    "checks": [{"label": "模块核心文件与服务状态", "path": g["port"], "ok": True}],
                    "missing_items": [],
                }
            mods.append(m)

        return {
            "phase": "attention",
            "headline": f"自检发现 {len(missing_list)} 个模块缺失必要组件",
            "progress": max(20, int(round((len(self.MODULE_ORDER) - len(missing_list)) / len(self.MODULE_ORDER) * 100))),
            "all_ready": False,
            "target_url": self.target_url,
            "modules": mods,
            "missing_modules": missing_list,
            "guides": self.guides,
            "demo_mode": True,
        }

    def stop(self):
        self._stop_event.set()


class BootloaderServer:
    """运行在 127.0.0.1:18998 的超轻量加载页 HTTP 服务"""

    def __init__(self, coordinator: BootCoordinator, boot_html_path: str, port: int = 18998):
        self.coordinator = coordinator
        self.boot_html_path = boot_html_path
        self.port = port
        self._httpd: Optional[ThreadingHTTPServer] = None
        self._thread: Optional[threading.Thread] = None

    def start(self) -> int:
        coord = self.coordinator
        html_path = self.boot_html_path

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                return

            def _send_json(self, obj: Dict[str, Any], code: int = 200):
                raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def do_GET(self):
                from urllib.parse import urlparse, parse_qs
                u = urlparse(self.path)
                if u.path in ("/", "/boot", "/index.html"):
                    try:
                        with open(html_path, "rb") as f:
                            data = f.read()
                        self.send_response(200)
                        self.send_header("Content-Type", "text/html; charset=utf-8")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Content-Length", str(len(data)))
                        self.end_headers()
                        self.wfile.write(data)
                    except Exception as e:
                        self._send_json({"ok": False, "error": str(e)}, 500)
                    return

                if u.path == "/api/boot/status":
                    qs = parse_qs(u.query)
                    demo = (qs.get("demo_missing") or [""])[0]
                    self._send_json(coord.get_snapshot(demo_missing=demo))
                    return

                if u.path == "/favicon.ico":
                    self.send_response(204)
                    self.end_headers()
                    return

                self.send_response(404)
                self.end_headers()

            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0) or 0)
                body = {}
                if length > 0:
                    try:
                        body = json.loads(self.rfile.read(length).decode("utf-8"))
                    except Exception:
                        body = {}

                if self.path == "/api/boot/skip":
                    mid = str(body.get("module_id") or "all_missing")
                    self._send_json(coord.skip_module(mid))
                    return

                if self.path == "/api/boot/recheck":
                    mid = body.get("module_id")
                    self._send_json(coord.trigger_recheck(str(mid) if mid else None))
                    return

                self.send_response(404)
                self.end_headers()

        # 若默认 18998 被占用则顺延寻找空闲端口
        for p in range(self.port, self.port + 10):
            try:
                self._httpd = ThreadingHTTPServer(("127.0.0.1", p), Handler)
                self.port = p
                break
            except OSError:
                continue
        if not self._httpd:
            raise RuntimeError("无法为 Bootloader 分配本地监听端口")

        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()
        return self.port

    def shutdown(self):
        self.coordinator.stop()
        if self._httpd:
            try:
                self._httpd.shutdown()
                self._httpd.server_close()
            except Exception:
                pass
            self._httpd = None
