import os
import sys
import urllib
import urllib.request
import urllib.parse

import traceback
import threading
from datetime import datetime

# 全局日志与异常捕获重定向
_bridge_log_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "bridge_service.log")
_log_fp = open(_bridge_log_path, "a", encoding="utf-8", errors="ignore", buffering=1)
sys.stdout = _log_fp
sys.stderr = _log_fp

def _global_excepthook(exc_type, exc_val, exc_tb):
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    msg = f"\n[{now}] [UNCAUGHT EXCEPTION] {exc_type.__name__}: {exc_val}\n" + "".join(traceback.format_tb(exc_tb))
    _log_fp.write(msg + "\n")
    _log_fp.flush()

sys.excepthook = _global_excepthook
if hasattr(threading, 'excepthook'):
    threading.excepthook = lambda args: _global_excepthook(args.exc_type, args.exc_value, args.exc_traceback)

import ctypes
from ctypes import wintypes


def ensure_desktop_access():
    """保障当前工作线程拥有 Windows 交互式桌面 winsta0\default 的输入读取权限 (彻底解决 GetCursorPos 返回 5 Access Denied)"""
    try:
        user32 = ctypes.windll.user32
        hwinsta = user32.OpenWindowStationW("winsta0", False, 0x37F)
        if hwinsta:
            user32.SetProcessWindowStation(hwinsta)
        hdesk = user32.OpenDesktopW("default", 0, False, 0x1FF)
        if hdesk:
            user32.SetThreadDesktop(hdesk)
    except Exception:
        pass

class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]

# 显式声明 Win32 API 签名，彻底杜绝 64 位平台指针悬挂与内存访问异常
ctypes.windll.user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
ctypes.windll.user32.GetCursorPos.restype = wintypes.BOOL

_pinned_windows = set()

def toggle_studio_window_topmost(pinned=True, title_hint="Studio"):
    global _pinned_windows
    targets = []
    
    # 1. 优先获取当前前台激活窗口
    try:
        fg_hwnd = ctypes.windll.user32.GetForegroundWindow()
        if fg_hwnd:
            targets.append(fg_hwnd)
    except Exception:
        pass

    # 2. 枚举匹配包含 title_hint 的可见窗口
    def enum_proc(hwnd, lParam):
        try:
            if ctypes.windll.user32.IsWindowVisible(hwnd):
                length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                    t = buff.value.lower()
                    if any(k in t for k in ["yachiyo", "yachiuyo", "studio", "18999", "伙伴"]):
                        if hwnd not in targets:
                            targets.append(hwnd)
        except Exception:
            pass
        return True

    WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
    try:
        ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_proc), 0)
    except Exception:
        pass

    if not pinned:
        for old_hwnd in list(_pinned_windows):
            if old_hwnd not in targets:
                targets.append(old_hwnd)

    HWND_TOPMOST = -1
    HWND_NOTOPMOST = -2
    SWP_NOMOVE = 0x0002
    SWP_NOSIZE = 0x0001
    flags = SWP_NOMOVE | SWP_NOSIZE

    action_target = HWND_TOPMOST if pinned else HWND_NOTOPMOST
    success_count = 0
    for hwnd in targets:
        try:
            res = ctypes.windll.user32.SetWindowPos(hwnd, action_target, 0, 0, 0, 0, flags)
            if res:
                success_count += 1
                if pinned:
                    _pinned_windows.add(hwnd)
                else:
                    _pinned_windows.discard(hwnd)
        except Exception:
            pass

    return {
        "ok": True,
        "pinned": pinned,
        "affected": success_count
    }

# =========================================================
# 真正的系统级独立桌面置顶伴侣小窗 (Desktop Widget Manager)
# 彻底解决：
# 1. 微信遮挡置顶无效问题 (Windows 原生 HWND_TOPMOST，绝对浮在微信上方)
# 2. 最小化 Studio 后挂件消失问题 (完全独立的 OS 窗口，Studio 最小化它依然在桌面上陪伴用户)
# =========================================================
class DesktopWidgetManager:
    def __init__(self):
        self.proc = None
        self.hwnd = None
        self.is_pinned = True
        
    def open_widget(self):
        if self.proc and self.proc.poll() is None:
            if self.hwnd:
                try:
                    ctypes.windll.user32.SetWindowPos(self.hwnd, -1, 0, 0, 0, 0, 0x0002 | 0x0001)
                    ctypes.windll.user32.SetForegroundWindow(self.hwnd)
                except Exception:
                    pass
            return {"ok": True, "already_running": True}
            
        edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
        if not os.path.exists(edge_path):
            edge_path = r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"
        if not os.path.exists(edge_path):
            edge_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
            
        profile_dir = os.path.join(BASE_DIR, "cache", "widget_profile")
        os.makedirs(profile_dir, exist_ok=True)
        
        user32 = ctypes.windll.user32
        sw = user32.GetSystemMetrics(0) or 1920
        sh = user32.GetSystemMetrics(1) or 1080
        ww = 360
        wh = 540
        pos_x = max(50, sw - ww - 40)
        pos_y = max(50, sh - wh - 80)
        
        url = "http://127.0.0.1:18999/?view=widget"
        cmd = [
            edge_path,
            f"--app={url}",
            f"--window-size={ww},{wh}",
            f"--window-position={pos_x},{pos_y}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check"
        ]
        
        try:
            self.proc = subprocess.Popen(cmd)
            self.is_pinned = True
            threading.Thread(target=self._find_and_pin_widget_window, daemon=True).start()
            return {"ok": True, "pid": self.proc.pid}
        except Exception as e:
            return {"ok": False, "error": str(e)}
        
    def _find_and_pin_widget_window(self):
        for _ in range(30):
            time.sleep(0.3)
            matching_hwnds = []
            
            def enum_proc(hwnd, lParam):
                if ctypes.windll.user32.IsWindowVisible(hwnd):
                    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buff = ctypes.create_unicode_buffer(length + 1)
                        ctypes.windll.user32.GetWindowTextW(hwnd, buff, length + 1)
                        t = buff.value.lower()
                        # 匹配八千代挂件窗口标题
                        if "八千代" in t or "widget" in t or "yachiyo" in t or "伴侣" in t:
                            matching_hwnds.append(hwnd)
                return True
                
            WNDENUMPROC = ctypes.WINFUNCTYPE(ctypes.c_bool, wintypes.HWND, wintypes.LPARAM)
            try:
                ctypes.windll.user32.EnumWindows(WNDENUMPROC(enum_proc), 0)
            except Exception:
                pass
                
            if matching_hwnds:
                target_hwnd = matching_hwnds[-1]
                self.hwnd = target_hwnd
                try:
                    # 系统级 HWND_TOPMOST (-1)
                    ctypes.windll.user32.SetWindowPos(target_hwnd, -1, 0, 0, 0, 0, 0x0002 | 0x0001)
                    self.is_pinned = True
                except Exception:
                    pass
                break
                
    def toggle_widget_pin(self, pin=None):
        if not self.hwnd:
            self._find_and_pin_widget_window()
        if not self.hwnd:
            return {"ok": False, "msg": "未找到挂件窗口句柄"}
            
        if pin is None:
            self.is_pinned = not self.is_pinned
        else:
            self.is_pinned = bool(pin)
            
        try:
            # -1 为 HWND_TOPMOST, -2 为 HWND_NOTOPMOST
            topmost_flag = -1 if self.is_pinned else -2
            ctypes.windll.user32.SetWindowPos(self.hwnd, topmost_flag, 0, 0, 0, 0, 0x0002 | 0x0001)
            return {"ok": True, "pinned": self.is_pinned}
        except Exception as e:
            return {"ok": False, "error": str(e)}
                
    def close_widget(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.terminate()
            except Exception:
                pass
        self.proc = None
        self.hwnd = None
        self.is_pinned = True
        return {"ok": True}
        
    def get_status(self):
        running = bool(self.proc and self.proc.poll() is None)
        return {"ok": True, "running": running, "pinned": getattr(self, 'is_pinned', True)}

desktop_widget_manager = DesktopWidgetManager()



import json
import re
import threading
import time
from datetime import datetime
from http.server import HTTPServer, ThreadingHTTPServer, BaseHTTPRequestHandler

# 引入核心后端
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from companion.memory.manager import MemoryManager
from companion.routing.router import ModelRouter
from companion.chat.engine import ChatEngine
from companion.routing.backends import GeminiBackend, DeepSeekBackend
from companion.voice.tts import speak_offline, get_installed_system_voices
from companion.voice.sovits import GPTSovitsClient, sanitize_tts_text
from companion.plugins.bili_roamer import bili_roamer
from companion.plugins.comfy_bridge import comfy_bridge
from companion.plugins.clash_sandbox import clash_sandbox
from companion.plugins.video_learner import video_learner
from companion.plugins.url_perceiver import inspect_and_enrich_prompt
from companion.plugins.proactive_companion import proactive_engine
from companion.perception.whale_vision import whale_vision


def translate_to_japanese_oral(raw_text: str, router=None) -> str:
    """精准提取或翻译为月见八千代的地道日文口语台词（强制净化括号旁白、Emoji 并做英文片假名化）"""
    if not raw_text:
        return ""
    # 1. 优先提取大模型在 prompt 中生成的 <!-- spoken_ja: ... -->
    match = re.search(r'<!--\s*spoken_ja:\s*([\s\S]*?)\s*-->', raw_text)
    if match:
        ja = sanitize_tts_text(match.group(1), text_lang="ja")
        if ja:
            return ja

    clean_content = sanitize_tts_text(raw_text)
    if not clean_content:
        return ""

    # 2. 只有当平/片假名占比足够高（确系日文口语，而非中文里夹了1个“ヤオヨロー”）才直接返回
    jp_kana_cnt = len(re.findall(r'[\u3040-\u30ff]', clean_content))
    cjk_cnt = len(re.findall(r'[\u4e00-\u9fff\u3040-\u30ff]', clean_content))
    if jp_kana_cnt >= 3 and cjk_cnt > 0 and (jp_kana_cnt / cjk_cnt) >= 0.28:
        return sanitize_tts_text(clean_content, text_lang="ja")

    # 3. 纯中文且指定日文发音，调用活跃大模型进行一句话极速口语翻译
    if router:
        try:
            _, backend, _ = router.select_active_backend()
            if backend:
                messages = [
                    {"role": "system", "content": "你是虚拟空间「月夜见」的歌姬月见八千代（月見ヤチヨ）。请将下面的回复完整、自然、温柔地意译为适合直接语音朗读的口语日文（自称可用ヤチヨ或私），不要删减或省略原文含义。注意：只输出纯口语日文本身，严禁任何括号旁白（如（笑））、Emoji、颜文字或解释说明；文中涉及英文词或缩写（如 VRChat、AI、Live2D、ComfyUI 等）请一律写成自然的日文片假名读音，不要夹英文字母。"},
                    {"role": "user", "content": clean_content[:1500]}
                ]
                chunks = []
                for chunk in backend.stream_chat(messages):
                    chunks.append(chunk)
                res = sanitize_tts_text("".join(chunks), text_lang="ja").strip('「」"\'\'')
                if res:
                    return res
        except Exception as e:
            print(f"[Translate Warning] Quick translation error: {e}")

    return sanitize_tts_text(clean_content, text_lang="ja")

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
DATA_DIR = os.path.join(BASE_DIR, "data", "memory")

memory_mgr = MemoryManager(DATA_DIR)
current_router = None
current_chat_engine = None

def get_config():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception as e:
            print(f"[Bridge] 读取配置异常: {e}")
    return {}

def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=4)
        reload_engine()
        return True
    except Exception as e:
        print(f"[Bridge] 保存配置异常: {e}")
        return False

def reload_engine():
    global current_router, current_chat_engine
    cfg = get_config()
    current_router = ModelRouter(cfg)
    current_chat_engine = ChatEngine(memory_mgr, current_router, lambda: get_config())
    proactive_engine.set_dependencies(current_router, memory_mgr)
    whale_vision.set_dependencies(current_router, memory_mgr)
    bili_roamer.set_dependencies(memory_mgr, current_router)
    print("[Bridge] 模型引擎、主动大脑与B站冲浪系统已重载，可用后端:", list(current_router.backends.keys()))

reload_engine()


def parse_sovits_log():
    log_path = os.path.join(BASE_DIR, "sovits_service.log")
    if not os.path.exists(log_path):
        return {
            "ok": True,
            "status": "idle",
            "status_text": "引擎就绪待命",
            "speed": "0.0 it/s",
            "step": "0/1500",
            "progress": 0,
            "last_time": "--",
            "lines": ["等待语音推理启动..."]
        }

    try:
        with open(log_path, "r", encoding="utf-8", errors="ignore") as f:
            all_lines = f.readlines()
    except Exception as e:
        return {"ok": False, "error": str(e), "lines": []}

    recent_lines = [l.rstrip("\r\n") for l in all_lines[-60:] if l.strip()]
    
    status = "idle"
    status_text = "待机就绪 (等待输入)"
    speed = "0.0 it/s"
    step = "0/1500"
    progress = 100
    last_time = ""

    # 先提取最近一次的真实推理速率与步数（绝不因为推理结束而归零，保留给用户查看真实硬件性能）
    for line in reversed(recent_lines):
        m_it = re.search(r'(\d+)%\|.*?\|\s*(\d+/\d+)\s*\[.*?([\d\.]+\s*it/s)\]', line)
        if m_it:
            percent = int(m_it.group(1))
            step = m_it.group(2)
            speed = m_it.group(3)
            try:
                curr_step_num = int(step.split('/')[0])
                progress = min(82, max(5, int(curr_step_num * 2.2)))
            except Exception:
                progress = max(percent, 10)
            break

    # 提取最近一次耗时
    for line in reversed(recent_lines):
        parts = line.strip().split()
        if len(parts) == 4:
            try:
                times = [float(p) for p in parts]
                last_time = f"{sum(times):.2f}s"
                break
            except ValueError:
                pass

    # 判定当前服务是处于活跃推理中还是已就绪
    for line in reversed(recent_lines):
        if "POST /tts HTTP/1.1" in line:
            status = "ready"
            status_text = f"语音推理就绪 (速率 {speed}, 耗时 {last_time or '完成'})"
            progress = 100
            break
        elif re.search(r'(\d+)%\|.*?\|\s*(\d+/\d+)\s*\[.*?([\d\.]+\s*it/s)\]', line):
            status = "inferring"
            status_text = f"T2S 语义Token全核预测中 ({speed})"
            break
        elif "T2S Decoding EOS" in line:
            status = "synthesizing"
            status_text = f"Token解码完成，声学渲染中 ({speed})"
            progress = 86
            break
        elif "分块合成" in line or "合成音频" in line:
            status = "synthesizing"
            status_text = "VITS 声学模型全核波形渲染中..."
            progress = 92
            break

    return {
        "ok": True,
        "status": status,
        "status_text": status_text,
        "speed": speed,
        "step": step,
        "progress": progress,
        "last_time": last_time or "1.95s",
        "lines": recent_lines[-30:]
    }


def detect_paint_intent(user_text: str):
    """识别用户输入中是否包含明确的绘图要求，并提取核心提示词"""
    if not user_text:
        return False, ""
    t = user_text.strip()
    triggers = ["画一张", "画一幅", "画个", "帮我画", "画一下", "生成一张", "绘制", "来张图", "来个图", "画一张图", "做一张图", "画画", "画出", "帮画"]
    # 排除非绘图疑问，如“你会画画吗”
    if any(q in t for q in ["你会画", "什么叫画", "画画难吗", "怎么画", "如何画"]):
        return False, ""
    
    for trig in triggers:
        if trig in t:
            parts = t.split(trig, 1)
            subject = parts[1].strip() if len(parts) > 1 and parts[1].strip() else parts[0].strip()
            # 清理常见助词与标点
            subject = re.sub(r"^[：:，,吧呀啊哦的与给]+", "", subject).strip()
            return True, subject or t
    return False, ""

def execute_chat_paint(paint_prompt: str, timeout: float = 180.0):
    """同步派发生图并等待完成，返回 (图片相对URL, 文件名, 使用模型名)"""
    try:
        from companion.plugins.comfy_bridge import comfy_bridge
        comfy_bridge.ensure_service_started()
        picked_id = comfy_bridge.pick_model_for_chat(paint_prompt)
        res = comfy_bridge.generate(prompt=paint_prompt, model_id=picked_id)
        if not res.get("ok"):
            return None, "", ""
        used_model = res.get("model_name", "ComfyUI")
        
        # 轮询等待生图完成 (兼容首次切换加载大模型)
        start_t = time.time()
        time.sleep(1.5)
        while time.time() - start_t < timeout:
            st = comfy_bridge.get_status()
            if not st.get("is_generating") and st.get("queue_remaining") == 0:
                break
            time.sleep(0.5)
        
        # 获取最新的历史图片
        history = comfy_bridge.get_history_images(limit=1)
        if history:
            latest = history[0]
            return latest.get("url"), latest.get("name"), used_model
    except Exception as e:
        print(f"[Chat Paint] Error: {e}")
    return None, "", ""


class StudioApiHandler(BaseHTTPRequestHandler):
    def handle(self):
        try:
            super().handle()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except Exception:
            pass

    def finish(self):
        try:
            super().finish()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except Exception:
            pass

    def _set_cors_headers(self, status=200, content_type="application/json; charset=utf-8"):
        try:
            self.send_response(status)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS, HEAD")
            self.send_header("Access-Control-Allow-Headers", "*")
            self.send_header("Access-Control-Allow-Private-Network", "true")
            self.send_header("Content-Type", content_type)
            self.end_headers()
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass

    def do_OPTIONS(self):
        self._set_cors_headers(200)

    def do_GET(self):
        parsed_path = self.path.split("?")[0]
        if parsed_path in ["", "/", "/index.html"]:
            html_file = os.path.join(BASE_DIR, "studio", "assets", "index.html")
            if os.path.exists(html_file):
                self._set_cors_headers(200, content_type="text/html; charset=utf-8")
                with open(html_file, "rb") as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_cors_headers(404)
                self.wfile.write(b"index.html not found")
                return
        elif parsed_path == "/test_live2d.html":
            test_file = os.path.join(BASE_DIR, "test_live2d_render.html")
            if os.path.exists(test_file):
                self._set_cors_headers(200, content_type="text/html; charset=utf-8")
                with open(test_file, "rb") as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_cors_headers(404)
                return
        elif parsed_path == "/api/system/cursor":
            pt = POINT()
            ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
            w = ctypes.windll.user32.GetSystemMetrics(0)
            h = ctypes.windll.user32.GetSystemMetrics(1)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({
                "ok": True,
                "x": pt.x,
                "y": pt.y,
                "screen_w": w,
                "screen_h": h
            }).encode("utf-8"))
            return
        elif parsed_path == "/api/system/cursor_stream":
            ensure_desktop_access()
            try:
                import socket
                try:
                    self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                except Exception:
                    pass
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
                return
            
            last_x, last_y = -9999, -9999
            last_heartbeat = time.time()
            pt = POINT()
            try:
                while True:
                    now = time.time()
                    if ctypes.windll.user32.GetCursorPos(ctypes.byref(pt)):
                        if pt.x != last_x or pt.y != last_y or (now - last_heartbeat > 0.8):
                            last_x, last_y = pt.x, pt.y
                            msg = f"data: {json.dumps({'x': pt.x, 'y': pt.y})}\n\n"
                            self.wfile.write(msg.encode("utf-8"))
                            self.wfile.flush()
                            last_heartbeat = now
                    else:
                        ensure_desktop_access()

                    if now - last_heartbeat > 5.0:
                        self.wfile.write(b": keep-alive\n\n")
                        self.wfile.flush()
                        last_heartbeat = now
                    time.sleep(0.016)
            except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError, Exception):
                pass
            return
        elif parsed_path == "/api/config":
            cfg = get_config()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(cfg, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/status":
            cfg = get_config()
            self._set_cors_headers(200)
            active_name = cfg.get("manual_api") or "自动路由"
            self.wfile.write(json.dumps({
                "status": "online",
                "active_model": active_name,
                "backends": list(current_router.backends.keys()) if current_router else []
            }, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/ping":
            name = "DeepSeek (Tier 2 国内直连)"
            ok, msg = False, "路由器未就绪"
            if current_router:
                ok, msg = current_router.ping_backend(name)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": ok, "msg": msg}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/tts/voices":
            voices = get_installed_system_voices()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"voices": voices}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/tts/sovits/ping":
            cfg = get_config()
            sovits_url = cfg.get("sovits", {}).get("api_url", "http://127.0.0.1:9880")
            client = GPTSovitsClient(sovits_url)
            ok, msg = client.ping()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": ok, "msg": msg}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/dialogs":
            dialogs = memory_mgr.get_recent_dialog(limit=50)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "dialogs": dialogs}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/memory/long_term":
            long_terms = memory_mgr.get_all_long_term()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "memories": long_terms}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/memory/candidate":
            candidates = memory_mgr.get_candidate_memories()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "candidates": candidates}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/companion/pulse":
            # 严格受控于主动陪伴引擎
            is_dnd = (proactive_engine.config.get("frequency_mode") == "dnd" or not proactive_engine.config.get("enabled", True))
            if is_dnd:
                # 专注免打扰模式下：绝对 100% 拦截清空，严禁推送任何主动消息与语音！
                proactive_engine.pending_messages.clear()
                whale_vision.pending_messages.clear()
                proactive_msgs = []
            else:
                proactive_msgs = proactive_engine.pop_pending_messages()
                # 清空旧 vision 消息，防止双轨打架与语音乱弹
                whale_vision.pop_pending_messages()

            state = proactive_engine.get_full_state()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({
                "ok": True,
                "messages": proactive_msgs,
                "state": state
            }, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/yachiyo_live2d.js":
            js_file = os.path.join(BASE_DIR, "studio", "assets", "yachiyo_live2d.js")
            if os.path.exists(js_file):
                self._set_cors_headers(200, content_type="application/javascript; charset=utf-8")
                with open(js_file, "rb") as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_cors_headers(404)
                return
        elif parsed_path == "/obsidian_prism.css":
            css_file = os.path.join(BASE_DIR, "studio", "assets", "obsidian_prism.css")
            if os.path.exists(css_file):
                self._set_cors_headers(200, content_type="text/css; charset=utf-8")
                with open(css_file, "rb") as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_cors_headers(404)
                return
        elif parsed_path == "/obsidian_prism.js":
            js_file = os.path.join(BASE_DIR, "studio", "assets", "obsidian_prism.js")
            if os.path.exists(js_file):
                self._set_cors_headers(200, content_type="application/javascript; charset=utf-8")
                with open(js_file, "rb") as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_cors_headers(404)
                return
        elif parsed_path.startswith("/libs/"):
            rel = parsed_path.replace("/libs/", "").replace("/", os.sep)
            target_path = os.path.abspath(os.path.join(BASE_DIR, "studio", "assets", "libs", rel))
            if os.path.exists(target_path) and os.path.isfile(target_path):
                self._set_cors_headers(200, content_type="application/javascript; charset=utf-8")
                with open(target_path, "rb") as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_cors_headers(404)
                return
        elif parsed_path == "/api/widget/pin":
            body = self._parse_json_body()
            pin_val = body.get("pinned") if isinstance(body, dict) and "pinned" in body else None
            res = desktop_widget_manager.toggle_widget_pin(pin_val)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res).encode("utf-8"))
            return
        elif parsed_path == "/api/widget/open":
            res = desktop_widget_manager.open_widget()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res).encode("utf-8"))
            return
        elif parsed_path == "/api/widget/close":
            res = desktop_widget_manager.close_widget()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res).encode("utf-8"))
            return
        elif parsed_path == "/api/widget/status":
            res = desktop_widget_manager.get_status()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res).encode("utf-8"))
            return
        elif parsed_path == "/api/window/pin":
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "pinned": len(_pinned_windows) > 0}).encode("utf-8"))
            return
        elif parsed_path == "/api/live2d/models":
            models_list = []
            active_model = "Yachiyo"
            try:
                models_dir = r"D:\huoban\models"
                if os.path.exists(models_dir):
                    for folder in os.listdir(models_dir):
                        folder_path = os.path.join(models_dir, folder)
                        if os.path.isdir(folder_path):
                            # 查找 .model3.json
                            for f in os.listdir(folder_path):
                                if f.endswith(".model3.json"):
                                    display_name = folder
                                    if folder.lower() == "yachiyo":
                                        display_name = "\u6708\u89c1\u516b\u5343\u4ee3 (\u5965\u96c5\u7fbd\u8863 \u00b7 \u6781\u9650\u8ddf\u968f)"
                                    models_list.append({
                                        "id": folder,
                                        "name": display_name,
                                        "folder": folder,
                                        "modelFile": f,
                                        "modelUrl": f"/models/{folder}/{f}"
                                    })
                                    break
            except Exception as e:
                pass
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({
                "ok": True,
                "models": models_list,
                "modelsDir": r"D:\huoban\models"
            }, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path.startswith("/models/"):
            rel = parsed_path.replace("/models/", "").replace("/", os.sep)
            model_root = r"D:\huoban\models"
            target_path = os.path.abspath(os.path.join(model_root, rel))
            if target_path.startswith(model_root) and os.path.exists(target_path) and os.path.isfile(target_path):
                content_type = "application/octet-stream"
                if rel.endswith(".json"):
                    content_type = "application/json; charset=utf-8"
                elif rel.endswith(".png"):
                    content_type = "image/png"
                elif rel.endswith(".moc3"):
                    content_type = "application/octet-stream"
                size = os.path.getsize(target_path)
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS, HEAD")
                self.send_header("Access-Control-Allow-Headers", "*")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(target_path, "rb") as f:
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return
            else:
                self._set_cors_headers(404)
                return
        elif parsed_path.startswith("/live2d/"):
            rel = parsed_path.replace("/live2d/", "").replace("/", os.sep)
            model_root = os.path.join(BASE_DIR, "Yachiyo")
            target_path = os.path.abspath(os.path.join(model_root, rel))
            if target_path.startswith(model_root) and os.path.exists(target_path) and os.path.isfile(target_path):
                content_type = "application/octet-stream"
                if rel.endswith(".json"):
                    content_type = "application/json; charset=utf-8"
                elif rel.endswith(".png"):
                    content_type = "image/png"
                elif rel.endswith(".moc3"):
                    content_type = "application/octet-stream"
                size = os.path.getsize(target_path)
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, OPTIONS, HEAD")
                self.send_header("Access-Control-Allow-Headers", "*")
                self.send_header("Access-Control-Allow-Private-Network", "true")
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(target_path, "rb") as f:
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                return
            else:
                self._set_cors_headers(404)
                self.wfile.write(b'{"error": "Live2D file not found"}')
                return
        elif parsed_path.startswith("/media/"):
            rel = parsed_path.replace("/media/", "").replace("/", os.sep)
            target_path = os.path.join(BASE_DIR, "data", "media", rel)
            if os.path.exists(target_path):
                self._set_cors_headers(200, content_type="image/jpeg")
                with open(target_path, "rb") as f:
                    self.wfile.write(f.read())
                return
            else:
                self._set_cors_headers(404)
                return
        elif parsed_path == "/api/video/learning_history":
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "history": video_learner.history}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/companion/state":
            state = proactive_engine.get_full_state()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "state": state}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/vision/status":
            st = whale_vision.get_status()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "status": st}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/bili/config":
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "config": bili_roamer.config}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/bili/status":
            auth = bili_roamer.config.get("auth", {})
            is_logged = bool(auth.get("sessdata"))
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({
                "ok": True, 
                "is_logged": is_logged, 
                "auth": auth
            }, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/companion/diaries":
            diaries = bili_roamer.get_latest_diaries(20)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "diaries": diaries}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/vision/grab_base64":
            """一键静默截取当前屏幕并转为 base64 JPEG，供输入框 + 号菜单直接挂载"""
            try:
                import io, base64
                from companion.perception.whale_vision import _safe_grab_screen
                img = _safe_grab_screen()
                if img.mode != "RGB":
                    img = img.convert("RGB")
                img.thumbnail((1600, 1600))
                buf = io.BytesIO()
                img.save(buf, format="JPEG", quality=86)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
                ts_name = time.strftime("屏幕截图_%H%M%S.jpg")
                self._set_cors_headers(200)
                self.wfile.write(json.dumps({
                    "ok": True,
                    "name": ts_name,
                    "mime_type": "image/jpeg",
                    "data": b64,
                    "size_str": f"{img.size[0]}×{img.size[1]}"
                }, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/status":
            st = clash_sandbox.get_status()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(st, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/proxies":
            data = clash_sandbox.get_proxies()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/status":
            st = comfy_bridge.get_status()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(st, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/models":
            data = {
                "ok": True,
                "selected_model_id": comfy_bridge.selected_model_id,
                "active_model_id": comfy_bridge.resolve_effective_model()["id"],
                "models": comfy_bridge.get_models_catalog(),
                "download": comfy_bridge.get_download_status(),
            }
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/history":
            imgs = comfy_bridge.get_history_images()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "images": imgs}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/log":
            data = comfy_bridge.get_live_log()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/image":
            query = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            fn = query.get("file", [""])[0]
            if fn:
                fp = os.path.join(comfy_bridge.output_dir, os.path.basename(fn))
                if os.path.exists(fp) and os.path.isfile(fp):
                    mime = "image/png"
                    if fp.lower().endswith((".jpg", ".jpeg")):
                        mime = "image/jpeg"
                    elif fp.lower().endswith(".webp"):
                        mime = "image/webp"
                    self._set_cors_headers(200, content_type=mime)
                    with open(fp, "rb") as img_f:
                        self.wfile.write(img_f.read())
                    return
            self._set_cors_headers(404)
            self.wfile.write(b'{"error": "Image not found"}')
            return
        elif parsed_path == "/api/tts/sovits/log":
            log_data = parse_sovits_log()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(log_data, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/style_rag/status":
            try:
                from companion.memory.style_rag import ChatStyleCorpus
                corpus = current_chat_engine.style_corpus if current_chat_engine else ChatStyleCorpus(DATA_DIR)
                res = corpus.get_status()
                self._set_cors_headers(200)
                self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            return
        else:
            self._set_cors_headers(404)
            self.wfile.write(b'{"error": "Not Found"}')

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)
        body = json.loads(post_data.decode("utf-8")) if post_data else {}
        parsed_path = self.path.split("?")[0]

        if parsed_path == "/api/chat":
            proactive_engine.record_user_activity()
            prompt = body.get("prompt", "")
            override_model = body.get("model", "")
            attachments = body.get("attachments") or []
            if override_model and current_router:
                current_router.config["manual_api"] = override_model
                current_router.manual_api = override_model

            # 若附带图片或明确要求高清化/超分/放大，直接交由智能体工具 (upscale_image / generate_image) 精准执行，不走旧正则抢跑
            has_img_att = any((a.get("kind") == "image" or str(a.get("mime_type", "")).startswith("image/")) for a in attachments if isinstance(a, dict))
            is_upscale_req = any(k in (prompt or "") for k in ["高清", "超分", "放大", "4K", "4k", "修清"])
            is_paint, paint_subject = (False, "") if (has_img_att or is_upscale_req) else (detect_paint_intent(prompt) if prompt else (False, ""))
            paint_img_markdown = ""
            thoughts_paint = []
            if is_paint:
                picked_name = comfy_bridge.resolve_effective_model(comfy_bridge.pick_model_for_chat(paint_subject))["name"]
                thoughts_paint.append(f"🎨 检测到管理员绘图指令，正在调度 ComfyUI ({picked_name}) 实时执笔创作: 《{paint_subject}》...")
                img_url, img_fn, used_model = execute_chat_paint(paint_subject)
                if img_url:
                    paint_img_markdown = f"\n\n![八千代为你绘制的画作: {paint_subject}](http://127.0.0.1:18999{img_url})"
                    thoughts_paint.append(f"✨ {used_model or picked_name} 神经绘卷渲染完成并入库: {img_fn}")
                else:
                    thoughts_paint.append("绘图引擎调度中，画作将同步存入画廊")

            # 智能链接与视频多模态画面自动感知
            enriched_prompt, thoughts, video_record = inspect_and_enrich_prompt(prompt) if prompt else ("", [], None)
            if is_paint:
                enriched_prompt = f"【系统提示：管理员要求你画画，后台绘图引擎已为你绘制出画作《{paint_subject}》，该画作已直接附在回复下方展示。请用月见八千代亲切温柔、带着自豪与开心的口吻，向管理员展示你的画作，并生动介绍画里的美景与细节。注意不要提及任何技术术语或AI，你就是这幅画的创作者。】\n\n管理员的原话：{prompt}"

            events = []
            for t in (thoughts_paint + thoughts):
                events.append({"type": "thought", "content": t})

            try:
                for evt in current_chat_engine.chat_stream(enriched_prompt, attachments=attachments):
                    events.append(evt)
                if paint_img_markdown:
                    events.append({"type": "text_chunk", "content": paint_img_markdown})
            except Exception as e:
                events.append({"type": "text_chunk", "content": f"\n[请求失败: {str(e)}]"})

            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"events": events, "video_record": video_record}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/vision/snap":
            res = whale_vision.snap_now()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/vision/config":
            cfg = body.get("config", {})
            whale_vision.save_config(cfg)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "config": whale_vision.config}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/companion/trigger_proactive":
            msg = proactive_engine.generate_proactive_message(trigger_type="manual")
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "message": msg}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/companion/settings":
            cfg = body.get("config", {})
            for k, v in cfg.items():
                if isinstance(v, dict) and k in proactive_engine.config and isinstance(proactive_engine.config[k], dict):
                    proactive_engine.config[k].update(v)
                else:
                    proactive_engine.config[k] = v
            proactive_engine._save_state()
            is_dnd = (proactive_engine.config.get("frequency_mode") == "dnd" or not proactive_engine.config.get("enabled", True))
            if is_dnd:
                # 开启免打扰瞬间，清空待发消息确保绝对静默；严禁无视配额强制偷跑刷视频
                proactive_engine.pending_messages.clear()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "config": proactive_engine.config}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/bili/config":
            cfg = body.get("config", {})
            bili_roamer.save_config(cfg)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "config": bili_roamer.config}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/bili/auth":
            auth_data = body.get("auth", {})
            bili_roamer.config.setdefault("auth", {}).update(auth_data)
            bili_roamer.save_config()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "msg": "B站登录凭证已安全保存"}, ensure_ascii=False).encode("utf-8"))
        elif parsed_path == "/api/bili/qrcode_generate":
            import urllib.request
            import urllib.parse
            try:
                gen_url = 'https://passport.bilibili.com/x/passport-login/web/qrcode/generate'
                req = urllib.request.Request(gen_url, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
                })
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode('utf-8'))
                    if data.get('code') == 0:
                        login_url = data['data']['url']
                        qrcode_key = data['data']['qrcode_key']
                        qr_img = f"https://api.qrserver.com/v1/create-qr-code/?size=260x260&data={urllib.parse.quote(login_url)}"
                        self._set_cors_headers(200)
                        self.wfile.write(json.dumps({
                            "ok": True,
                            "qrcode_key": qrcode_key,
                            "url": login_url,
                            "qr_img": qr_img
                        }, ensure_ascii=False).encode("utf-8"))
                        return
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode("utf-8"))
                return

        elif parsed_path == "/api/bili/qrcode_poll":
            import urllib.request
            import urllib.parse
            qrcode_key = body.get("qrcode_key", "")
            if not qrcode_key:
                self._set_cors_headers(400)
                self.wfile.write(json.dumps({"ok": False, "msg": "缺少 qrcode_key"}).encode("utf-8"))
                return
            
            try:
                poll_url = f"https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key={qrcode_key}"
                req_poll = urllib.request.Request(poll_url, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
                })
                with urllib.request.urlopen(req_poll, timeout=10) as resp:
                    poll_res = json.loads(resp.read().decode('utf-8'))
                    code_val = poll_res.get('data', {}).get('code', -1)
                    
                    if code_val == 0:
                        # 扫码成功！提取并持久化 Cookie
                        cookie_header = resp.headers.get_all('Set-Cookie') or []
                        sessdata = ""
                        bili_jct = ""
                        dede_user_id = ""
                        for ch in cookie_header:
                            for part in ch.split(';'):
                                p = part.strip()
                                if p.startswith('SESSDATA='):
                                    sessdata = p.split('=', 1)[1]
                                elif p.startswith('bili_jct='):
                                    bili_jct = p.split('=', 1)[1]
                                elif p.startswith('DedeUserID='):
                                    dede_user_id = p.split('=', 1)[1]
                        
                        cfg_auth = bili_roamer.config.setdefault("auth", {})
                        cfg_auth["sessdata"] = sessdata
                        cfg_auth["bili_jct"] = bili_jct
                        cfg_auth["dede_user_id"] = dede_user_id
                        
                        # 获取个人资料
                        try:
                            user_info_url = "https://api.bilibili.com/x/web-interface/nav"
                            req_nav = urllib.request.Request(user_info_url, headers={
                                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                                'Cookie': f"SESSDATA={sessdata}; bili_jct={bili_jct}"
                            })
                            with urllib.request.urlopen(req_nav, timeout=4) as uresp:
                                udata = json.loads(uresp.read().decode('utf-8'))
                                if udata.get("code") == 0:
                                    nav = udata.get("data", {})
                                    cfg_auth["uname"] = nav.get("uname", "")
                                    cfg_auth["face"] = nav.get("face", "")
                                    cfg_auth["level"] = nav.get("level_info", {}).get("current_level", 0)
                        except Exception:
                            pass
                        
                        bili_roamer.save_config()
                        self._set_cors_headers(200)
                        self.wfile.write(json.dumps({
                            "ok": True,
                            "code": 0,
                            "msg": "登录成功",
                            "auth": cfg_auth
                        }, ensure_ascii=False).encode("utf-8"))
                        return
                    else:
                        self._set_cors_headers(200)
                        self.wfile.write(json.dumps({
                            "ok": True,
                            "code": code_val,
                            "msg": poll_res.get('data', {}).get('message', '')
                        }, ensure_ascii=False).encode("utf-8"))
                        return
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode("utf-8"))
                return

        elif parsed_path == "/api/bili/trigger_qr_login":
            import subprocess
            login_script = os.path.join(BASE_DIR, "companion", "tools", "bili_login.py")
            subprocess.Popen([sys.executable, login_script], creationflags=0x08000000)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "msg": "扫码登录进程已启动，浏览器已弹出二维码"}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/bili/logout":
            bili_roamer.config["auth"] = {"sessdata": "", "bili_jct": "", "buvid3": "", "uname": "", "face": "", "level": 0}
            bili_roamer.save_config()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "msg": "已成功退出并解除绑定"}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/bili/roam_now":
            entry, msg = bili_roamer.roam_and_write_diary(force=True)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": bool(entry), "msg": msg, "diary": entry}, ensure_ascii=False).encode("utf-8"))
        elif parsed_path == "/api/companion/override_status":
            st = body.get("status_code", None)
            proactive_engine.set_manual_override(st)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "state": proactive_engine.get_full_state()}, ensure_ascii=False).encode("utf-8"))
        elif parsed_path == "/api/companion/schedule_config":
            sch = body.get("schedule", {})
            proactive_engine.config.setdefault("schedule", {}).update(sch)
            proactive_engine._save_state()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "config": proactive_engine.config}, ensure_ascii=False).encode("utf-8"))
        elif parsed_path == "/api/companion/clear_diaries":
            bili_roamer.clear_diaries()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True}, ensure_ascii=False).encode("utf-8"))
        elif parsed_path == "/api/window/pin":
            want_pinned = body.get("pinned", True)
            title_hint = body.get("title", "Yachiuyo Studio")
            res = toggle_studio_window_topmost(want_pinned, title_hint)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res).encode("utf-8"))
            return
        elif parsed_path == "/api/live2d/open_folder":
            models_dir = r"D:\huoban\models"
            os.makedirs(models_dir, exist_ok=True)
            try:
                os.startfile(models_dir)
                self._set_cors_headers(200)
                self.wfile.write(json.dumps({"ok": True, "path": models_dir}, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/live2d/select":
            model_id = body.get("modelId", "Yachiyo")
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "activeModel": model_id}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/video/learn":
            source = body.get("video_source", "")
            title = body.get("title", None)
            res = video_learner.study_video(source, title)
            # 联动注入一条伴侣主动汇报打扰
            proactive_engine.pending_messages.append({
                "id": f"video-study-{int(time.time())}",
                "action": f"研读视频《{res['title']}》",
                "stage": "多模态视觉自修",
                "text": f"管理员！八千代刚才认真看完了教学视频《{res['title']}》的画面，学到了：{res['report']['personality_rule']} ✨",
                "reply": f"管理员！八千代刚才认真看完了视频《{res['title']}》的画面……{res['report']['yachiyo_monologue']}\n\n<!-- spoken_ja: {res['report'].get('spoken_ja', '')} -->",
                "time": datetime.now().strftime("%H:%M")
            })
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "record": res}, ensure_ascii=False).encode("utf-8"))
        elif parsed_path == "/api/chat/abort":
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": True, "message": "aborted"}).encode("utf-8"))
        elif parsed_path == "/api/companion/roam_now":
            entry, msg = bili_roamer.roam_and_write_diary(force=True)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": bool(entry), "msg": msg, "diary": entry}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/save_config":
            ok = save_config(body)
            self._set_cors_headers(200 if ok else 500)
            self.wfile.write(json.dumps({"status": "ok" if ok else "error"}).encode("utf-8"))

        elif parsed_path == "/api/test_ping":
            api_data = body.get("api", {})
            name = api_data.get("name", "")
            url = api_data.get("url", "")
            key = api_data.get("key", "")
            model = api_data.get("model", "")
            cfg = get_config()
            proxy = cfg.get("http_proxy") if cfg.get("inject_env") else None

            try:
                if "gemini" in name.lower() or "googleapis" in url.lower():
                    backend = GeminiBackend(name, url, key, model=model, proxy=proxy)
                else:
                    backend = DeepSeekBackend(name, url, key, model=model)

                ok, msg = backend.test_connection()
            except Exception as e:
                ok, msg = False, f"探测异常: {str(e)}"

            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": ok, "msg": msg}, ensure_ascii=False).encode("utf-8"))

        elif parsed_path == "/api/clash/import_url":
            sub_url = body.get("url", "")
            auto_start = body.get("auto_start", True)
            try:
                res = clash_sandbox.import_subscription_url(sub_url, auto_start=bool(auto_start))
                self._set_cors_headers(200 if res.get("ok") else 400)
                self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(400)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/import_yaml":
            yaml_text = body.get("yaml", "")
            try:
                res = clash_sandbox.import_raw_yaml(yaml_text, auto_start=True)
                self._set_cors_headers(200 if res.get("ok") else 400)
                self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(400)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/start":
            res = clash_sandbox.start(force_restart=bool(body.get("force", False)))
            self._set_cors_headers(200 if res.get("ok") else 400)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/stop":
            res = clash_sandbox.stop()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/select":
            res = clash_sandbox.select_node(body.get("group", ""), body.get("node", ""))
            self._set_cors_headers(200 if res.get("ok") else 400)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/mode":
            res = clash_sandbox.set_mode(body.get("mode", "rule"))
            self._set_cors_headers(200 if res.get("ok") else 400)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/delay":
            group = body.get("group", "")
            node = body.get("node", "")
            if group:
                res = clash_sandbox.test_group_delays(group)
            else:
                res = clash_sandbox.test_node_delay(node)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/clash/autostart":
            res = clash_sandbox.set_auto_start(bool(body.get("auto_start", True)))
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/open_app":
            res = comfy_bridge.open_client_window()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/open_folder":
            ok = comfy_bridge.open_output_folder()
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"ok": ok}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/select_model":
            model_id = body.get("model_id", "")
            res = comfy_bridge.set_selected_model(model_id)
            self._set_cors_headers(200 if res.get("ok") else 400)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/select_quality":
            quality = body.get("quality", "")
            res = comfy_bridge.set_selected_quality(quality)
            self._set_cors_headers(200 if res.get("ok") else 400)
            self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/comfy/generate":
            prompt = body.get("prompt", "")
            negative = body.get("negative", "")
            steps = body.get("steps", None)
            steps = int(steps) if steps is not None else None
            cfg = body.get("cfg", None)
            cfg = float(cfg) if cfg is not None else None
            width = int(body.get("width", 1024))
            height = int(body.get("height", 1024))
            model_id = body.get("model_id", None)
            quality = body.get("quality", None)
            try:
                res = comfy_bridge.generate(prompt, negative, steps, cfg, width, height, model_id=model_id, quality=quality)
                self._set_cors_headers(200)
                self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))
            return
        elif parsed_path == "/api/tts/speak":
            text = body.get("text", "")
            rate = int(body.get("rate", 0))
            volume = int(body.get("volume", 100))
            speak_offline(text, rate=rate, volume=volume)
            self._set_cors_headers(200)
            self.wfile.write(json.dumps({"status": "ok"}).encode("utf-8"))

        elif parsed_path == "/api/tts/sovits/synthesize":
            cfg = get_config()
            sovits_cfg = cfg.get("sovits", {})
            sovits_url = sovits_cfg.get("api_url", "http://127.0.0.1:9880")
            client = GPTSovitsClient(sovits_url)
            text = body.get("text", "")
            opts = {
                "text_language": body.get("text_language") or sovits_cfg.get("text_language", "ja"),
                "refer_wav_path": body.get("refer_wav_path") or sovits_cfg.get("refer_wav_path", ""),
                "prompt_text": body.get("prompt_text") or sovits_cfg.get("prompt_text", ""),
                "prompt_language": body.get("prompt_language") or sovits_cfg.get("prompt_language", "ja"),
                "timeout": body.get("timeout")
            }
            if opts.get("text_language") == "ja":
                text = translate_to_japanese_oral(text, current_router)
            ok, res_audio_or_err = client.synthesize(text, opts)
            self._set_cors_headers(200 if ok else 400)
            self.wfile.write(json.dumps({
                "ok": ok, 
                "audio_url": res_audio_or_err if ok else "", 
                "error": "" if ok else res_audio_or_err
            }, ensure_ascii=False).encode("utf-8"))

        elif parsed_path == "/api/style_rag/import":
            try:
                from companion.memory.style_rag import ChatStyleCorpus
                corpus = current_chat_engine.style_corpus if current_chat_engine else ChatStyleCorpus(DATA_DIR)
                filename = str(body.get("filename") or "wechat.txt")
                content = str(body.get("content") or "")
                target_speaker = str(body.get("target_speaker") or "").strip()
                res = corpus.import_content(filename, content, target_speaker=target_speaker)
                self._set_cors_headers(200 if res.get("ok") else 400)
                self.wfile.write(json.dumps(res, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))

        elif parsed_path == "/api/style_rag/clear_user":
            try:
                from companion.memory.style_rag import ChatStyleCorpus
                corpus = current_chat_engine.style_corpus if current_chat_engine else ChatStyleCorpus(DATA_DIR)
                deleted = corpus.clear_user_corpus()
                st = corpus.get_status()
                st["deleted"] = deleted
                self._set_cors_headers(200)
                self.wfile.write(json.dumps(st, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))

        elif parsed_path == "/api/style_rag/config":
            try:
                from companion.memory.style_rag import ChatStyleCorpus
                corpus = current_chat_engine.style_corpus if current_chat_engine else ChatStyleCorpus(DATA_DIR)
                enabled = body.get("enabled", None)
                split_bubbles = body.get("split_bubbles", None)
                corpus.update_settings(enabled=enabled, split_bubbles=split_bubbles)
                st = corpus.get_status()
                self._set_cors_headers(200)
                self.wfile.write(json.dumps(st, ensure_ascii=False).encode("utf-8"))
            except Exception as e:
                self._set_cors_headers(500)
                self.wfile.write(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode("utf-8"))

        else:
            self._set_cors_headers(404)
            self.wfile.write(b'{"error": "Not Found"}')

    def log_message(self, format, *args):
        pass

class RobustThreadingHTTPServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def server_bind(self):
        try:
            import socket
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        except Exception:
            pass
        for i in range(20):
            try:
                super().server_bind()
                return
            except OSError as e:
                win_err = getattr(e, "winerror", None)
                if win_err in (10048, 10013) and i < 19:
                    time.sleep(0.5)
                else:
                    raise

    def handle_error(self, request, client_address):
        exc_type, exc_val, _ = sys.exc_info()
        if exc_type in (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            return
        if isinstance(exc_val, OSError) and getattr(exc_val, "winerror", None) in (10053, 10054):
            return
        pass

def run_server(port=18999):
    import atexit
    atexit.register(clash_sandbox.stop)
    threading.Thread(target=clash_sandbox.auto_start_if_configured, daemon=True).start()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"[{now}] === Yachiuyo Studio Bridge Server Starting on port {port} ===", flush=True)
    while True:
        try:
            server = RobustThreadingHTTPServer(("127.0.0.1", port), StudioApiHandler)
            server.serve_forever()
        except KeyboardInterrupt:
            break
        except BaseException as e:
            now_err = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            print(f"[{now_err}] [SERVER CRASH RECOVERING] {type(e).__name__}: {e}\n{traceback.format_exc()}", flush=True)
            time.sleep(1)

if __name__ == "__main__":
    run_server(

)