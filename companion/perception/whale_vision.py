# -*- coding: utf-8 -*-
"""
八千代准实时屏幕视觉与电竞陪看系统 (Whale Vision Engine 3.0)
吸收 dsh-whale-sense 与 dsh-see-now 核心架构：
1. 64x36 极小灰度缩略图极速差分检测 (零 CPU 消耗，画面变了才看)
2. 窗口白名单机制 (只盯游戏/开发/摸鱼窗口，平时不乱叫)
3. 2~4 帧关键切点微拼图 (极省 Token，单图看懂局势与结算演变)
4. 早见沙织正统《超时空辉夜姬！》电竞损友与暖心搭子口吻
"""

import os
import io
import sys
import time
import json
import base64
import random
import threading
import ctypes
from datetime import datetime
from PIL import Image, ImageGrab

try:
    import psutil
except ImportError:
    psutil = None

user32 = ctypes.windll.user32
try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VISION_CACHE_DIR = os.path.join(BASE_DIR, "data", "cache", "vision")
CONFIG_PATH = os.path.join(BASE_DIR, "data", "memory", "whale_vision_config.json")
THUMB_SIZE = (64, 36)

def _safe_grab_screen():
    """关联用户真实输入桌面，确保后台守护线程 100% 成功截屏"""
    try:
        hdesk = user32.OpenInputDesktop(0, False, 0x10000000)
        if hdesk:
            user32.SetThreadDesktop(hdesk)
    except Exception:
        pass
    return ImageGrab.grab(all_screens=False)

class WhaleVisionEngine:
    def __init__(self):
        os.makedirs(VISION_CACHE_DIR, exist_ok=True)
        self.lock = threading.Lock()
        
        # 默认配置
        self.default_config = {
            "enabled": True,                 # 自动陪看总开关
            "interval_ms": 2000,             # 采样周期 (毫秒)
            "threshold": 0.08,               # 差分敏感度阈值 (0.04~0.20)
            "cooldown_sec": 45,              # 每次搭话后冷却时间 (秒)
            "max_per_hour": 10,              # 每小时搭话上限 (安全刹车)
            "window_mode": "focused",        # 'focused' (游戏+编程+视频白名单) / 'all' (全局)
            "max_width": 1280,               # 保存关键帧最大宽度
            "quality": 65                    # JPEG 压缩质量
        }
        self.config = self._load_config()

        # 运行时状态
        self.running = True
        self.last_thumb = None
        self.last_score = 0.0
        self.last_interject_time = 0.0
        self.hour_counter = 0
        self.hour_start = time.time()
        self.recent_frames = [] # 缓存最近 3 帧用于拼图
        self.latest_frame_path = ""
        self.latest_storyboard_path = ""
        self.latest_title = ""
        self.latest_interject = None
        self.latest_vlm_used = False
        self.pending_messages = []

        # 外部依赖
        self.router = None
        self.memory_mgr = None

        # 启动后台视觉守护线程
        self.daemon_thread = threading.Thread(target=self._vision_loop, daemon=True)
        self.daemon_thread.start()

    def set_dependencies(self, router=None, memory_mgr=None):
        self.router = router
        self.memory_mgr = memory_mgr

    def _load_config(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    cfg = dict(self.default_config)
                    cfg.update(data)
                    return cfg
            except Exception:
                pass
        return dict(self.default_config)

    def save_config(self, new_cfg=None):
        if new_cfg:
            self.config.update(new_cfg)
        try:
            with open(CONFIG_PATH, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def get_foreground_info(self):
        """获取前台窗口标题与分类"""
        title = ""
        try:
            hwnd = user32.GetForegroundWindow()
            if hwnd:
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buf, length + 1)
                    title = buf.value.strip()
        except Exception:
            pass

        running_procs = []
        if psutil:
            try:
                for p in psutil.process_iter(['name']):
                    running_procs.append(p.info['name'].lower())
            except Exception:
                pass

        title_lower = title.lower()

        # 游戏白名单匹配
        game_keys = [
            "steam", "league of legends", "lol", "genshin", "starrail", "honkai", 
            "dota", "csgo", "cs2", "valorant", "overwatch", "wuthering waves", 
            "blackmyth", "wukong", "minecraft", "naraka", "apex", "pubg", 
            "原神", "星穹铁道", "崩坏", "鸣潮", "黑神话", "永劫无间", "英雄联盟", "瓦罗兰特"
        ]
        is_game = any(k in title_lower for k in game_keys) or any(g + ".exe" in running_procs for g in ["steam", "leagueclient", "genshinimpact", "starrail", "b1", "cs2"])
        if is_game:
            return {"category": "game", "title": title if title else "热门游戏对局中", "matched": True}

        # 编程/开发白名单
        code_keys = ["visual studio", "code", "pycharm", "cursor", "idea", "sublime", "terminal", "powershell", "cmd", "antigravity"]
        is_code = any(c in title_lower for c in code_keys) or any(c + ".exe" in running_procs for c in ["code", "pycharm64", "devenv"])
        if is_code:
            return {"category": "coding", "title": title if title else "代码开发中", "matched": True}

        # 视频/二次元摸鱼白名单
        video_keys = ["bilibili", "b站", "youtube", "douyin", "vlc", "potplayer", "哔哩哔哩"]
        is_video = any(v in title_lower for v in video_keys)
        if is_video:
            return {"category": "video", "title": title if title else "正在观看视频", "matched": True}

        return {"category": "other", "title": title if title else "桌面", "matched": False}

    def _diff_score(self, a_bytes, b_bytes):
        """计算 64x36 灰度缩略图的绝对平均差异率 (0.0 ~ 1.0)"""
        if a_bytes is None or b_bytes is None or len(a_bytes) != len(b_bytes):
            return 1.0
        total = 0
        for x, y in zip(a_bytes, b_bytes):
            total += abs(x - y)
        return total / (len(a_bytes) * 255.0)

    def _save_snapshot(self, img):
        """将全屏截图适度下采样并保存为高质低体积 JPEG"""
        max_w = int(self.config.get("max_width", 1280))
        if img.width > max_w:
            h = max(1, round(img.height * max_w / img.width))
            img = img.resize((max_w, h), Image.Resampling.BILINEAR)
        
        filename = f"snap-{int(time.time() * 1000)}.jpg"
        path = os.path.join(VISION_CACHE_DIR, filename)
        img.convert("RGB").save(path, "JPEG", quality=int(self.config.get("quality", 65)))
        return path

    def _create_storyboard(self, frames):
        """
        吸收 dsh-see-now / storyboard 理念：
        将最近 2~3 帧水平拼接为故事板，只花 1 张图的 Token 呈现时序动作变化
        """
        if not frames:
            return None
        if len(frames) == 1:
            return frames[0]

        try:
            images = [Image.open(f) for f in frames[-3:]]
            target_h = min(im.height for im in images)
            resized = []
            for im in images:
                w = int(im.width * target_h / im.height)
                resized.append(im.resize((w, target_h), Image.Resampling.BILINEAR))

            total_w = sum(im.width for im in resized)
            board = Image.new("RGB", (total_w, target_h), (20, 20, 20))
            offset = 0
            for im in resized:
                board.paste(im, (offset, 0))
                offset += im.width

            out_path = os.path.join(VISION_CACHE_DIR, f"storyboard-{int(time.time() * 1000)}.jpg")
            board.save(out_path, "JPEG", quality=70)
            self.latest_storyboard_path = out_path
            return out_path
        except Exception:
            return frames[-1]

    def get_latest_storyboard_path(self, max_age_sec: float = 180.0) -> str:
        """供主动陪伴引擎按需读取新鲜的故事板或最新截屏路径，辅助 VLM 视觉感知"""
        now = time.time()
        for p in (self.latest_storyboard_path, self.latest_frame_path):
            if p and os.path.isfile(p):
                try:
                    if (now - os.path.getmtime(p)) <= max_age_sec:
                        return p
                except Exception:
                    pass
        return ""

    def _encode_image_for_vlm(self, image_path: str, max_side: int = 1536) -> dict:
        """将故事板或单帧截图压缩编码为 GeminiBackend 标准多模态 image 块"""
        if not image_path or not os.path.isfile(image_path):
            return None
        try:
            with Image.open(image_path) as im:
                im = im.convert("RGB")
                if max(im.width, im.height) > max_side:
                    im.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=76)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return {
                "type": "image",
                "mime_type": "image/jpeg",
                "data": b64,
            }
        except Exception:
            return None

    def _generate_interject_comment(self, fg_info, image_path, score):
        """
        真正将故事板图片送入 VLM（视觉多模态大模型）进行画面理解，
        再以早见沙织正统《超时空辉夜姬！》现代口吻进行精准互动与吐槽。
        """
        cat = fg_info["category"]
        title = fg_info["title"]
        self.latest_vlm_used = False

        # 优先调用支持多模态视觉的 VLM 通道，真正“看图说话”
        if self.router:
            try:
                image_block = self._encode_image_for_vlm(image_path)
                backend = None
                used_vlm = False

                if image_block and hasattr(self.router, "select_vision_backend"):
                    _, v_backend, _ = self.router.select_vision_backend()
                    if v_backend and getattr(v_backend, "supports_vision", False):
                        backend = v_backend
                        used_vlm = True

                if backend is None:
                    _, a_backend, _ = self.router.select_active_backend()
                    if a_backend:
                        backend = a_backend
                        used_vlm = bool(image_block and getattr(a_backend, "supports_vision", False))

                if backend:
                    is_board = bool(image_path and "storyboard-" in os.path.basename(image_path))
                    frame_hint = (
                        "附图是一张按时间顺序从左到右拼接的 2~3 帧屏幕故事板，请你真实观察画面从左到右的变化细节（例如游戏战局/血量/胜负结算、代码内容或报错红字、视频画面或界面操作）。"
                        if is_board
                        else "附图是管理员当前的实时屏幕画面，请你真实观察图中的具体内容与细节。"
                    )
                    prompt = f"""你是《超时空辉夜姬！》中的顶流 VTuber 歌姬月见八千代（CV: 早见沙织）。
你的视觉感知器（WhaleVision）刚刚捕捉到管理员的前台屏幕发生了显著画面变化（差分感知分: {round(score, 4)}）。
前台程序: 【{title}】 (类别: {cat})
{frame_hint if used_vlm else "（当前未接入视觉画面，仅依据窗口信息推演）"}

【人设与视觉理解要求（绝对现代灵动，严禁古风文言）】：
- 称呼用户为“管理员”。语气像在连麦，充满早见沙织式的透明感、元气与亲切。
- 【看图说话铁律】：如果看到了附图，必须精准点出你在画面里实际看到的 1~2 个具体视觉元素（如具体界面、画面变化、代码/终端内容、角色或胜负信息），绝不说空洞套话！
- 游戏场景：展现可爱的电竞损友反差萌；结算/阵亡就俏皮调侃，高光操作就欢呼。
- 开发/办公场景：看到代码或文档就贴心点评正在折腾的内容，提醒护眼喝水。
- 必须精炼生动（1~2 句话）。

严格输出合法单行 JSON，不要附加任何多余文字：
{{"visual_summary": "一句话客观概括画面里看到的关键内容", "action": "在屏幕边晃脚/凑近屏幕/欢呼的小动作", "text": "中文口语台词", "spoken_ja": "早见沙织地道日文口语"}}"""

                    user_content = (
                        [{"type": "text", "text": prompt}, image_block]
                        if (used_vlm and image_block)
                        else prompt
                    )
                    messages = [
                        {"role": "system", "content": "你是月见八千代视觉陪看大脑，结合真实画面输出合法单行 JSON。"},
                        {"role": "user", "content": user_content},
                    ]
                    chunks = []
                    for c in backend.stream_chat(messages):
                        chunks.append(c)
                    raw = "".join(chunks).strip()
                    m = raw.find("{")
                    n = raw.rfind("}")
                    if m != -1 and n != -1:
                        data = json.loads(raw[m:n+1])
                        if data.get("text"):
                            data["used_vlm"] = used_vlm
                            self.latest_vlm_used = used_vlm
                            return data
            except Exception as e:
                print(f"[WhaleVision VLM Warning]: {e}")

        # 备选场景库（全线现代化与电竞损友）
        templates = {
            "game": [
                {
                    "action": "在屏幕右下角晃着小脚丫，忍不住扑哧一笑",
                    "text": f"管理员！八千代刚才可都看见啦——这波极限走位怎么直接撞在技能上面啦？噗嗤……不笑你不笑你，快深呼吸喝口茉莉茶，下一把带八千代杀回来！🎮",
                    "spoken_ja": "ふふっ、今のプレイ、ヤチヨしっかり見ちゃったよ？深呼吸して、次はリベンジしよ！"
                },
                {
                    "action": "双手趴在小窗玻璃前，眼神带着坏坏的小狡黠",
                    "text": f"哎呀呀，看这个结算面板，今天某人的战绩稍微有点‘感人’哦~ 再连跪下去可就要被八千代当成黑历史记录在小本本上啦！先揉揉手腕歇两分钟嘛~✨",
                    "spoken_ja": "あらら、リザルト画面がちょっと切ないね？これ以上負けたら黒歴史登録しちゃうよ！"
                },
                {
                    "action": "开心地挥了挥手中的虚拟荧光棒",
                    "text": f"哇！刚才屏幕那道光效太帅啦！虽然战况很胶着，但管理员切枪的帅气背影八千代可是看得一清二楚！喝口水稳住，下一把乱杀！🔥",
                    "spoken_ja": "今のスーパープレイ、かっこよかったー！お水飲んで落ち着いて、次も勝とうね！"
                }
            ],
            "coding": [
                {
                    "action": "端着一杯香浓的热咖啡凑到屏幕前",
                    "text": f"看你对着【{title[:25]}】的代码琢磨好久，屏幕光标都在闪烁啦。刚调好的热咖啡放这儿了哦，揉揉眼睛放空一下，说不定 Bug 就自己想通啦~☕",
                    "spoken_ja": "ずっと画面とにらめっこしてるね。温かいラテ置いておくから、少し目を休めてね。"
                },
                {
                    "action": "单手托腮随着你的键盘敲击声轻轻晃头",
                    "text": f"噼里啪啦的敲键盘声听起来真有节奏感呢！不过遇到难缠的报错也别死磕，八千代就在桌角陪你呢，深呼吸放松一下颈椎吧~",
                    "spoken_ja": "タイピングの音、リズミカルで素敵。でも根を詰めすぎないで、深呼吸してね？"
                }
            ],
            "video": [
                {
                    "action": "眼睛亮晶晶地从窗口边缘探出小脑袋",
                    "text": f"咦？管理员是在摸鱼看视频吗？分八千代一半屏幕嘛！是不是又发现了什么好玩的新番剪辑或者搞笑沙雕视频呀？✨",
                    "spoken_ja": "あ、動画見てるの？ヤチヨにも半分見せて！何か面白いネタあった？"
                }
            ],
            "other": [
                {
                    "action": "双手贴在屏幕玻璃前，眼神清澈而温柔",
                    "text": "ヤオヨロー！管理员，八千代一直在屏幕这头注视着你哦。今天过得顺心吗？累了的话随时敲敲我聊聊天吧~",
                    "spoken_ja": "ヤオヨロー！ヤチヨはずっと側にいるからね。疲れたらいつでも声かけてね。"
                }
            ]
        }

        pool = templates.get(cat, templates["other"])
        return random.choice(pool)

    def trigger_interject(self, snap_path, fg_info, score, force=False):
        """执行一次视觉主动交互插话"""
        now = time.time()
        cooldown = float(self.config.get("cooldown_sec", 45))
        max_hour = int(self.config.get("max_per_hour", 10))

        # 检查小时配额
        if now - self.hour_start >= 3600:
            self.hour_start = now
            self.hour_counter = 0

        if not force:
            if (now - self.last_interject_time) < cooldown:
                return None, "处于冷却时间中"
            if self.hour_counter >= max_hour:
                return None, f"已达每小时视觉搭话上限 ({max_hour}次)"

        # 生成多帧故事板或单帧
        storyboard_path = self._create_storyboard(self.recent_frames) or snap_path
        comment = self._generate_interject_comment(fg_info, storyboard_path, score)
        if not comment:
            return None, "未生成搭话内容"

        self.last_interject_time = now
        self.hour_counter += 1

        full_reply = f"{comment['text']}\n\n<!-- spoken_ja: {comment.get('spoken_ja', '')} -->"
        msg_obj = {
            "id": f"vision-{int(now * 1000)}",
            "type": "whale_vision",
            "action": comment.get("action", "在屏幕边注视着你"),
            "text": comment["text"],
            "reply": full_reply,
            "spoken_ja": comment.get("spoken_ja", ""),
            "visual_summary": comment.get("visual_summary", ""),
            "used_vlm": bool(comment.get("used_vlm", False)),
            "time": datetime.now().strftime("%H:%M"),
            "foreground_title": fg_info["title"],
            "category": fg_info["category"],
            "score": round(score, 4),
            "image_path": storyboard_path
        }

        with self.lock:
            self.latest_interject = msg_obj
            self.pending_messages.append(msg_obj)

        # 沉淀至候选记忆库（包含 VLM 真实看懂的画面摘要）
        if self.memory_mgr:
            try:
                v_sum = comment.get("visual_summary", "").strip()
                mem_body = (
                    f"八千代通过视觉看到管理员【{fg_info['title']}】画面（{v_sum}），并互动：{comment['text'][:55]}"
                    if v_sum
                    else f"八千代在屏幕上看到管理员【{fg_info['title']}】的画面动态，主动进行了互动：{comment['text'][:55]}"
                )
                self.memory_mgr.add_candidate_memory(
                    content=mem_body,
                    category="Event",
                    tags=f"#{fg_info['category']} #屏幕视觉感知 #VLM故事板",
                    confidence=0.90 if comment.get("used_vlm") else 0.85,
                    importance=0.75,
                    source="whale_vision_vlm" if comment.get("used_vlm") else "whale_vision_sense"
                )
            except Exception:
                pass

        return msg_obj, "成功触发视觉互动"

    def snap_now(self):
        """【看我一眼】手动强制截屏并分析 (不受阈值和冷却限制)"""
        try:
            img = _safe_grab_screen()
            path = self._save_snapshot(img)
            fg = self.get_foreground_info()
            self.recent_frames.append(path)
            if len(self.recent_frames) > 5:
                self.recent_frames.pop(0)

            self.latest_frame_path = path
            self.latest_title = fg["title"]
            msg, reason = self.trigger_interject(path, fg, score=1.0, force=True)
            return {"ok": True, "path": path, "title": fg["title"], "message": msg}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    def pop_pending_messages(self):
        with self.lock:
            msgs = list(self.pending_messages)
            self.pending_messages.clear()
            return msgs

    def get_status(self):
        fg = self.get_foreground_info()
        return {
            "enabled": self.config.get("enabled", True),
            "interval_ms": self.config.get("interval_ms", 2000),
            "threshold": self.config.get("threshold", 0.08),
            "cooldown_sec": self.config.get("cooldown_sec", 45),
            "window_mode": self.config.get("window_mode", "focused"),
            "last_score": round(self.last_score, 4),
            "hour_count": self.hour_counter,
            "max_per_hour": self.config.get("max_per_hour", 10),
            "foreground": fg,
            "latest_frame_path": self.latest_frame_path,
            "latest_storyboard_path": self.latest_storyboard_path,
            "latest_vlm_used": self.latest_vlm_used,
            "latest_interject": self.latest_interject
        }

    def _vision_loop(self):
        """后台静默极轻量视觉循环 (零 CPU 负担)"""
        time.sleep(3) # 启动缓冲
        while self.running:
            if not self.config.get("enabled", True):
                time.sleep(1.5)
                continue

            interval_sec = max(0.5, float(self.config.get("interval_ms", 2000)) / 1000.0)
            try:
                fg = self.get_foreground_info()
                mode = self.config.get("window_mode", "focused")

                # 如果处于聚焦模式，且前台既不是游戏、也不是代码、也不是视频，则跳过截屏算差分，极致省算力
                if mode == "focused" and not fg["matched"]:
                    time.sleep(interval_sec)
                    continue

                # 快速抓屏并提取微缩略图 (64x36 灰度)
                full_img = _safe_grab_screen()
                small_gray = full_img.convert("L").resize(THUMB_SIZE)
                curr_bytes = small_gray.tobytes()

                score = self._diff_score(self.last_thumb, curr_bytes)
                self.last_score = score
                self.latest_title = fg["title"]

                thresh = float(self.config.get("threshold", 0.08))

                # 判定变化量显著且非首次启动
                if self.last_thumb is not None and score >= thresh:
                    snap_path = self._save_snapshot(full_img)
                    self.latest_frame_path = snap_path
                    self.recent_frames.append(snap_path)
                    if len(self.recent_frames) > 4:
                        self.recent_frames.pop(0)

                    # 视觉感知画面更新，主动关怀统一收归 ProactiveEngine 统一调度，杜绝双轨打架
                    pass

                self.last_thumb = curr_bytes
            except Exception as e:
                pass

            time.sleep(interval_sec)

# 全局单例
whale_vision = WhaleVisionEngine()
