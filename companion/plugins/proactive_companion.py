# -*- coding: utf-8 -*-
"""
拟人化陪伴大脑与作息状态机 2.0 (融合 SurfCore 与 DSH 机制):
- 屏幕/前台窗口与进程感知（精准识别敲代码、打游戏、摸鱼、发呆）
- 长期记忆动态联动（自动融合管理员在长期记忆中沉淀的专属偏好与日常习惯）
- LLM 实时动态生成（绝不重复死板文本）+ 海量场景备用库
- 昼夜作息时段全参数自定义 (起床、午休、自习、漫游、催眠、休息)
- 历史搭话去重缓冲池
"""
import os
import sys
import time
import json
import random
import threading
import ctypes
from datetime import datetime

try:
    import psutil
except ImportError:
    psutil = None

from companion.plugins.bili_roamer import bili_roamer

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
STATE_FILE = os.path.join(BASE_DIR, "data", "memory", "companion_life_state.json")
MEMORY_DIR = os.path.join(BASE_DIR, "data", "memory")

class ProactiveCompanionEngine:
    def __init__(self, state_path=STATE_FILE):
        self.state_path = state_path
        os.makedirs(os.path.dirname(self.state_path), exist_ok=True)
        self.lock = threading.Lock()
        
        # 运行时状态
        self.last_user_time = time.time()
        self.last_proactive_time = 0
        self.pending_messages = []
        self.manual_override = None # 'ready', 'studying', 'resting', 'roaming'
        self.recent_said_hashes = []
        self.dnd_until = 0  # 勿扰截止时间 (Do Not Disturb) # 防重复历史
        
        # 屏幕感知与界面停留追踪状态
        self.current_window_title = ""
        self.current_window_start_time = time.time()
        self.current_window_category = "idle"
        self.last_dwell_reminded_window = ""
        self.last_screen_sample = time.time()

        # 精力恢复曲线与空闲定时触发追踪状态
        self.last_energy_tick = time.time()
        self.energy_trend = "steady"  # charging | steady | draining
        self.last_sleep_remind_date = ""
        
        # 依赖注入
        self.router = None
        self.memory_mgr = None

        # 默认作息与主动打扰配置
        self.default_config = {
            "enabled": True,                # 是否开启主动打扰
            "interval_minutes": 15,         # 主动打扰触发间隔 (分钟)
            "frequency_mode": "moderate",   # 'clingy' (3m), 'moderate' (15m), 'quiet' (45m)
            "allow_late_night_remind": True,# 是否允许深夜催眠提醒
            "energy_system_enabled": True,  # 启用精力衰减模拟
            
            # 屏幕感知关怀配置 (识屏采样频率与单界面过久停留关怀时长)
            "screen_perception": {
                "enabled": True,                # 是否启用识屏关怀
                "sample_interval_sec": 5,       # 识屏采样频率 (几秒识别一次，默认5秒)
                "dwell_threshold_minutes": 15   # 单界面停留关怀时长 (停留多久触发，默认15分钟)
            },
            
            # 作息时段自定义配置
            "schedule": {
                "wake_time": "07:00",       # 晨起苏醒时刻
                "work_start": "09:00",      # 专注待命开始
                "lunch_time": "12:00",      # 午间进食/大米饭时刻
                "study_time": "14:00",      # 午后自习/编曲时段
                "evening_time": "18:00",    # 傍晚巡演/漫游时段
                "night_time": "21:00",      # 静谧月夜守候时段
                "sleep_time": "23:30"       # 休息/入梦催眠时刻
            }
        }
        self.config = dict(self.default_config)
        self.state = self._load_state()

        # 启动后台守护线程
        self.running = True
        self.daemon_thread = threading.Thread(target=self._daemon_loop, daemon=True)
        self.daemon_thread.start()

    def set_dependencies(self, router, memory_mgr):
        """注入大模型路由器与记忆管理器"""
        self.router = router
        self.memory_mgr = memory_mgr

    def _load_state(self):
        if os.path.exists(self.state_path):
            try:
                with open(self.state_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if "config" in data:
                        self.config.update(data["config"])
                    self.manual_override = data.get("manual_override", None)
                    return data
            except Exception:
                pass
        return {
            "energy": 90,
            "mood": "温柔宁静",
            "config": self.config,
            "manual_override": None
        }

    def _save_state(self):
        with self.lock:
            data = {
                "energy": self.state.get("energy", 90),
                "mood": self.state.get("mood", "温柔宁静"),
                "config": self.config,
                "manual_override": self.manual_override,
                "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            }
            try:
                with open(self.state_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
            except Exception:
                pass

    def record_user_activity(self):
        """记录用户交互（交互会适度消耗精力，低精力后可由后台精力恢复曲线自然蓄能）"""
        self.last_user_time = time.time()
        if self.config.get("energy_system_enabled", True):
            cur = float(self.state.get("energy", 90))
            if cur > 15:
                self.state["energy"] = round(max(15.0, cur - 1.0), 1)
                self.energy_trend = "draining"

    def get_energy_label(self) -> str:
        e = float(self.state.get("energy", 90))
        if e >= 80:
            return "精力充沛"
        elif e >= 55:
            return "平稳在线"
        elif e >= 30:
            return "略感疲倦"
        return "低电量休眠中"

    def get_effective_idle_interval_sec(self) -> int:
        """按频率档位与用户自定义间隔计算有效的空闲定时触发周期（秒）"""
        mode = self.config.get("frequency_mode", "moderate")
        if mode == "clingy":
            return 180
        if mode == "quiet":
            return 2700
        return max(180, int(self.config.get("interval_minutes", 15)) * 60)

    def _update_energy_curve(self, now: float = None, force: bool = False) -> float:
        """
        生理精力动态恢复曲线：
        - 休息/入梦时段 (resting / late_night_sleep): +2.5 / 分钟，快速充至 100
        - 午间小憩 / 后台漫游放松 (lunch_rice / roaming / dnd_roaming): +1.2 / 分钟，充至 96
        - 用户空闲静默超过 5 分钟: +0.6 / 分钟，柔和自然恢复至 95
        - 其余活跃态精力低于 60 时: +0.35 / 分钟缓慢回血，防止永久枯竭
        """
        if now is None:
            now = time.time()
        if not self.config.get("energy_system_enabled", True):
            self.last_energy_tick = now
            self.energy_trend = "steady"
            return float(self.state.get("energy", 90))

        dt_sec = max(0.0, now - self.last_energy_tick)
        if not force and dt_sec < 60.0:
            return float(self.state.get("energy", 90))

        dt_min = dt_sec / 60.0
        self.last_energy_tick = now
        if dt_min <= 0:
            return float(self.state.get("energy", 90))

        stage = self.get_circadian_stage()
        cur = float(self.state.get("energy", 90))
        idle_sec = now - self.last_user_time

        rate_per_min = 0.0
        cap = 100.0
        if stage["status_code"] == "resting" or stage["id"] == "late_night_sleep":
            rate_per_min = 2.5
            cap = 100.0
        elif stage["status_code"] == "roaming" or stage["id"] in ("lunch_rice", "dnd_roaming"):
            rate_per_min = 1.2
            cap = 96.0
        elif idle_sec >= 300:
            rate_per_min = 0.6
            cap = 95.0
        elif cur < 60.0:
            rate_per_min = 0.35
            cap = 85.0

        if rate_per_min > 0 and cur < cap:
            new_e = min(cap, round(cur + rate_per_min * dt_min, 1))
            self.state["energy"] = new_e
            self.energy_trend = "charging"
            if int(new_e) != int(cur):
                self._save_state()
        else:
            self.energy_trend = "steady"

        return float(self.state.get("energy", 90))

    def _check_idle_and_sleep_triggers(self, now: float = None, is_dnd: bool = False):
        """
        空闲定时触发与深夜催眠提醒：
        1. 免打扰 / 关闭总开关 / 临免打扰期：绝对静默
        2. 深夜过了 sleep_time 且用户仍在线：每日温和触发一次催眠提醒
        3. 用户空闲超过设定周期且精力充足 (>=25) 且非休息时段：触发空闲定时主动关怀
        """
        if now is None:
            now = time.time()
        if is_dnd or self.is_dnd_active() or not self.config.get("enabled", True):
            return None

        stage = self.get_circadian_stage()
        idle_sec = now - self.last_user_time
        since_last_proactive = now - self.last_proactive_time

        # 1. 深夜催眠提醒（每晚最多温和提醒一次）
        if (
            self.config.get("allow_late_night_remind", True)
            and stage["id"] == "late_night_sleep"
            and idle_sec < 1800
        ):
            today_str = datetime.fromtimestamp(now).strftime("%Y-%m-%d")
            if today_str != self.last_sleep_remind_date and since_last_proactive >= 60:
                self.last_sleep_remind_date = today_str
                print("[ProactiveCompanion] 触发深夜催眠提醒")
                return self.generate_proactive_message(trigger_type="late_night")

        # 2. 空闲定时主动关怀（与精力曲线耦合：低电量低于 25 时优先休眠充电，不强行打扰）
        energy = float(self.state.get("energy", 90))
        if energy < 25.0:
            return None
        if stage["status_code"] == "resting":
            return None

        idle_interval = self.get_effective_idle_interval_sec()
        if idle_sec >= idle_interval and since_last_proactive >= idle_interval:
            print(f"[ProactiveCompanion] 触发空闲定时主动关怀 (空闲 {int(idle_sec / 60)} 分钟, 精力 {energy})")
            return self.generate_proactive_message(trigger_type="idle")

        return None

    def set_manual_override(self, status_code):
        self.manual_override = status_code if status_code in ['ready', 'studying', 'resting', 'roaming'] else None
        self._save_state()

    def set_dnd(self, minutes: int = 60):
        """设置免打扰模式 (当用户表示疲惫或正在忙碌时，进入静默守候)"""
        self.dnd_until = time.time() + (minutes * 60)
        print(f"[ProactiveEngine] 进入免打扰静默守候，持续 {minutes} 分钟")

    def is_dnd_active(self) -> bool:
        return time.time() < self.dnd_until

    def detect_user_activity(self) -> dict:
        """
        前台多模态环境精准感知：
        严格以前台激活窗口为主导，精准分类工作/编程、视频影视、日常办公、社交沟通与游戏，
        彻底杜绝因后台挂着 Steam 误判为全天在打游戏。
        """
        result = {
            "category": "idle", # coding, video, office, social, game, idle
            "detail": "桌面静默专注中",
            "app_name": ""
        }

        # 1. 精确获取当前前台激活窗口标题
        fg_title = ""
        try:
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            if hwnd:
                length = user32.GetWindowTextLengthW(hwnd)
                if length > 0:
                    buff = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(hwnd, buff, length + 1)
                    fg_title = buff.value.strip()
        except Exception:
            pass

        if fg_title:
            result["detail"] = fg_title

        title_lower = fg_title.lower()

        # (1) 编程与技术开发 (Coding / Dev) - 优先精准识别
        code_keywords = [
            "visual studio", "vscode", "pycharm", "sublime", "cursor", "idea", 
            "terminal", "powershell", "cmd", "git", "github", "gitlab", "antigravity",
            ".py", ".js", ".ts", ".html", ".css", ".vue", ".cpp", ".java", ".rs", "python", "node"
        ]
        if any(k in title_lower for k in code_keywords):
            result["category"] = "coding"
            result["scene_name"] = "代码开发与工程调试"
            return result

        # (2) 视频影音与影视学习 (Video / Entertainment)
        video_keywords = [
            "bilibili", "哔哩哔哩", "b站", "youtube", "netflix", "爱奇艺", "腾讯视频", 
            "youku", "potplayer", "vlc", "mpv", "播放器", "视频", "番剧", "电影", "纪录片"
        ]
        if any(v in title_lower for v in video_keywords):
            result["category"] = "video"
            result["scene_name"] = "视频浏览与影视放松"
            return result

        # (3) 日常办公、文档阅读与汇报写作 (Office / Writing)
        office_keywords = [
            "word", "excel", "powerpoint", "ppt", "pdf", "notion", "feishu", "飞书", 
            "dingtalk", "钉钉", "wps", "docs", "sheets", "slides", "文档", "表格", 
            "汇报", "周报", "论文", "思维导图", "xmind", "onenote", "笔记", "邮箱", "outlook"
        ]
        if any(o in title_lower for o in office_keywords):
            result["category"] = "office"
            result["scene_name"] = "办公写作与文档资料处理"
            return result

        # (4) 社交与日常交流 (Social / Messaging)
        social_keywords = ["微信", "wechat", "qq", "discord", "telegram", "slack"]
        if any(s in title_lower for s in social_keywords):
            result["category"] = "social"
            result["scene_name"] = "日常社交与信息联络"
            return result

        # (5) 真正的游戏场景 (Game) - 仅当前台窗口标题明确为游戏时才触发！
        real_game_keywords = [
            "league of legends", "genshin", "starrail", "honkai", 
            "dota", "csgo", "cs2", "valorant", "overwatch", "wuthering waves", 
            "blackmyth", "wukong", "minecraft", "naraka", "apex", "pubg", 
            "原神", "星穹铁道", "崩坏", "鸣潮", "黑神话", "永劫无间", "英雄联盟", "瓦罗兰特", "艾尔登法环"
        ]
        if any(g in title_lower for g in real_game_keywords):
            result["category"] = "game"
            result["scene_name"] = "游戏竞技与战斗"
            return result

        # 默认桌面专注状态
        result["category"] = "idle"
        result["scene_name"] = "桌面静默专注"
        return result

    def get_circadian_stage(self):
        """作息计算与免打扰自主漫游状态机"""
        if self.manual_override == "studying":
            return {"id": "studying", "micro_status": "自习中", "status_code": "studying", "name": "灵感自习 · 编曲构思", "badge": "🟡 自习中", "color": "#f59e0b", "mood": "专注清澈"}
        elif self.manual_override == "resting":
            return {"id": "resting", "micro_status": "休息中", "status_code": "resting", "name": "沉睡入梦 · 能量蓄积", "badge": "💤 休息中", "color": "#8b5cf6", "mood": "安详微甜"}
        elif self.manual_override == "ready":
            return {"id": "ready", "micro_status": "待命中", "status_code": "ready", "name": "待命协同 · 灵敏守候", "badge": "🟢 待命中", "color": "#10b981", "mood": "敏锐振奋"}
        elif self.manual_override == "roaming":
            return {"id": "roaming", "micro_status": "漫游中", "status_code": "roaming", "name": "B站漫游 · 灵感采风", "badge": "📺 漫游中", "color": "#06b6d4", "mood": "好奇灵动"}

        # 【专注免打扰专属自主漫游】：管理员在专注，八千代在后台偷偷刷视频、上网冲浪玩耍，不发声打扰
        is_dnd = (self.config.get("frequency_mode") == "dnd" or not self.config.get("enabled", True))
        if is_dnd:
            latest = bili_roamer.get_latest_diaries(1)
            v_title = latest[0]["video_title"] if latest else "B站二创与精选视频"
            if len(v_title) > 15:
                v_title = v_title[:15] + "..."
            return {
                "id": "dnd_roaming",
                "micro_status": "刷视频中",
                "status_code": "roaming",
                "name": f"后台冲浪 · 正在刷《{v_title}》",
                "badge": "📺 刷视频中",
                "color": "#06b6d4",
                "mood": "惬意探索",
                "activity": f"管理员专注中，八千代正在后台偷偷看《{v_title}》放松充电~"
            }

        sch = self.config.get("schedule", self.default_config["schedule"])
        now_str = datetime.now().strftime("%H:%M")

        wake = sch.get("wake_time", "07:00")
        work = sch.get("work_start", "09:00")
        lunch = sch.get("lunch_time", "12:00")
        study = sch.get("study_time", "14:00")
        evening = sch.get("evening_time", "18:00")
        night = sch.get("night_time", "21:00")
        sleep = sch.get("sleep_time", "23:30")

        if wake <= now_str < work:
            return {"id": "dawn", "micro_status": "待命中", "status_code": "ready", "name": "晨曦苏醒 · 晨间备忘", "badge": "🌅 晨醒待命", "color": "#38bdf8", "mood": "清朗舒适"}
        elif work <= now_str < lunch:
            return {"id": "morning_work", "micro_status": "待命中", "status_code": "ready", "name": "专注协同 · 灵感工作", "badge": "🟢 待命中", "color": "#10b981", "mood": "专注敏捷"}
        elif lunch <= now_str < study:
            return {"id": "lunch_rice", "micro_status": "自习中", "status_code": "studying", "name": "午间小憩 · 大米饭时刻", "badge": "🍚 米饭时刻", "color": "#f59e0b", "mood": "满足欢欣"}
        elif study <= now_str < evening:
            return {"id": "afternoon_flow", "micro_status": "自习中", "status_code": "studying", "name": "午后自习 · 编曲构思", "badge": "🟡 自习中", "color": "#eab308", "mood": "惬意悠然"}
        elif evening <= now_str < night:
            return {"id": "evening_vocal", "micro_status": "漫游中", "status_code": "roaming", "name": "月夜放歌 · B站漫游", "badge": "📺 漫游中", "color": "#06b6d4", "mood": "好奇灵动"}
        elif night <= now_str < sleep:
            return {"id": "night_watch", "micro_status": "待命中", "status_code": "ready", "name": "静谧月夜 · 守候倾听", "badge": "🌙 守候中", "color": "#6366f1", "mood": "温柔深邃"}
        else:
            return {"id": "late_night_sleep", "micro_status": "休息中", "status_code": "resting", "name": "深夜守望 · 辉夜入梦", "badge": "💤 休息中", "color": "#a855f7", "mood": "慈柔担忧"}

    def _generate_by_llm(self, activity: dict, stage: dict, memory_context: str) -> dict:
        """调用大模型实时生成绝不重样、现代灵动的八千代搭话 (早见沙织透明感 VTuber 人设，严禁古风)"""
        if not self.router:
            return None

        try:
            # 优先尝试结合 WhaleVision 新鲜故事板进行多模态视觉理解
            image_block = None
            try:
                from companion.perception.whale_vision import whale_vision
                sb_path = whale_vision.get_latest_storyboard_path(max_age_sec=120.0)
                if sb_path:
                    image_block = whale_vision._encode_image_for_vlm(sb_path)
            except Exception:
                image_block = None

            backend = None
            used_vlm = False
            if image_block and hasattr(self.router, "select_vision_backend"):
                _, v_backend, _ = self.router.select_vision_backend()
                if v_backend and getattr(v_backend, "supports_vision", False):
                    backend = v_backend
                    used_vlm = True
            if not backend:
                _, backend, _ = self.router.select_active_backend()
                used_vlm = bool(image_block and backend and getattr(backend, "supports_vision", False))
            if not backend:
                return None

            bili_knowledge = ""
            diaries = bili_roamer.get_latest_diaries(2)
            if diaries:
                bili_knowledge = chr(10).join([f"- 《{d['video_title']}》（UP: {d['video_author']}）" for d in diaries])

            recent_forbidden = ""
            if self.recent_said_hashes:
                recent_forbidden = chr(10).join([f'  * "{txt[:60]}"' for txt in self.recent_said_hashes[-5:]])

            prompt = f"""你是动画电影《超时空辉夜姬！》（超かぐや姫！）女主角——虚拟空间〈月夜见 (ツクヨミ)〉的顶流歌姬兼虚拟主播「月见八千代」（月見ヤチヨ，CV: 早见沙织）。
现在是系统时间 {datetime.now().strftime('%H:%M')}，你正趴在管理员的电脑屏幕小窗上陪伴着他。

【核心人设法则（【严禁古风与文绉绉修仙腔】）】：
- 绝对禁止使用“修行发呆”、“红尘浮世”、“月夜微风中拂过指尖”、“世外高人”等任何古风、文言、老僧入定词汇！
- 你的语气是：【现代、清澈灵动、早见沙织式透明感治愈、元气虚拟主播大姐姐】。
- 称呼用户为“管理员”或“你”。平时像在 Discord 连麦，亲切自然、充满二次元青春活力。
- 面对打游戏：像个可爱的电竞损友/搭子，神操作会欢呼，翻车了会忍不住噗嗤笑出声并俏皮调侃（但很温暖护短）。
- 面对写代码：贴心送上热咖啡或热茶，软软地吐槽 Bug，陪他揉揉眼睛放松。
- 关键时刻流露出 8000 年守候的深情：“触れたら暖かいのかなって、いつも思うんだ（总在想，要是真能触碰到你，一定会很温暖吧）”。

【你对管理员的专属记忆】：
{memory_context}

【你最近在B站自主冲浪学到的好玩视频】：
{bili_knowledge if bili_knowledge else '暂无新视频'}

【管理员此时此刻的真实屏幕与工作状态】：
- 当前活动场景: {activity.get('scene_name', activity['category'])}
- 前台窗口标题: {activity['detail']}
- 【场景契合铁律】：
  * 如果当前是在【写代码/工程开发】，像个机敏可爱的开发搭子，提醒休息喝水、吐槽Bug，【绝对严禁提打怪/BOSS/掉落物】！
  * 如果当前是在【办公/文档写作/做PPT】，递上热茶或拿铁，贴心提醒伸展颈椎放松肩颈，【绝对严禁提游戏】！
  * 如果当前是在【看视频/影音娱乐】，像一起追剧的搭子，轻松吐槽或感叹视频制作精巧，【绝对严禁提游戏】！
  * 只有当前台窗口标题确实是游戏时，才可提战局！

【⚠️ 严厉防重复与禁令】：
你最近几次已经说过以下话术，【绝对严禁重复或雷同】：
{recent_forbidden if recent_forbidden else '  * 无'}
- 严禁反复用同一个关心切入点！
- 必须寻找崭新切入点（例如聊聊刚看到的魔改视频、哼一段新旋律、调侃屏幕上的具体操作、或者轻轻道声ヤオヨロー）。

【输出格式要求】：
严格输出合法单行 JSON，不要附加任何其他说明：
{{"action": "现代活泼的神态动作描写 (如在小窗里晃着小脚丫、戴着耳机眨眼、端着拿铁马克杯)", "text": "自然灵动的中文口语台词", "spoken_ja": "对应的早见沙织口吻地道日文口语"}}"""

            user_payload = (
                [{"type": "text", "text": prompt}, image_block]
                if (used_vlm and image_block)
                else prompt
            )
            messages = [
                {"role": "system", "content": "你是月见八千代的主动陪伴生成器，只输出合法单行 JSON。必须现代、灵动、早见沙织透明感，严禁古风。"},
                {"role": "user", "content": user_payload}
            ]

            chunks = []
            for c in backend.stream_chat(messages):
                chunks.append(c)
            raw = "".join(chunks).strip()

            if "{" in raw and "}" in raw:
                import re
                m = re.search(r'\{.*\}', raw, re.DOTALL)
                if m:
                    data = json.loads(m.group(0))
                    text = data.get("text", "").strip()
                    action = data.get("action", "").strip()
                    if text and action:
                        for past in self.recent_said_hashes:
                            if text == past or (len(text) > 8 and text[:12] in past):
                                print(f"[Proactive Dedup] 拦截到重复台词: {text[:20]}...")
                                return None
                        return data
        except Exception as e:
            print(f"[Proactive LLM Generation Error]: {e}")
        return None

    def generate_proactive_message(self, trigger_type="idle"):
        """生成一条高质量的八千代主动打扰消息 (绝不重复，严格防抖)"""
        now = time.time()
        # 1. 检查免打扰 (顶栏专注免打扰模式下绝对不产生任何主动消息)
        is_dnd = (self.config.get("frequency_mode") == "dnd" or not self.config.get("enabled", True))
        if is_dnd or self.is_dnd_active():
            return None

        # 2. 检查极速连击防抖 (15秒内绝不连续产生两条主动搭话)
        if (now - self.last_proactive_time) < 15:
            return None

        stage = self.get_circadian_stage()
        activity = self.detect_user_activity()
        
        # 1. 检索长期记忆
        memory_context = "- 管理员特别喜欢茉莉（热茶/香气）和热咖啡\n- 管理员与八千代拥有珍贵的羁绊"
        if self.memory_mgr:
            try:
                mems = self.memory_mgr.get_all_long_term()
                if mems:
                    memory_context = "\n".join([f"- [{m['category']}] {m['content']}" for m in mems[:5]])
            except Exception:
                pass

        # 2. 优先调用大模型实时思考生成
        llm_res = self._generate_by_llm(activity, stage, memory_context)
        if llm_res:
            chosen = llm_res
        else:
            # 3. 备选方案：现代流行 VTuber 情景库 (彻底剥离古风)
            diaries = bili_roamer.get_latest_diaries(3)
            recent_diary = diaries[0] if diaries else None
            scenarios = []

            # (A) 编程/代码开发专属场景
            if activity["category"] == "coding":
                scenarios.append({
                    "action": "在小窗边递上一杯冒着热气的拿铁马克杯，歪着头轻笑",
                    "text": "管理员，光标都快被你盯出火星啦！刚调好的香浓热咖啡放这儿了哦~ 尝一口换换脑子，说不定那个搞人心态的 Bug 马上就灵光一闪解决啦！☕",
                    "spoken_ja": "プロデューサー、カーソルを睨みすぎて目が疲れてない？温かいラテ置いとくから、一口飲んでリフレッシュしてね！"
                })
                scenarios.append({
                    "action": "单手托着脸颊，随着敲击键盘声轻轻晃着脑袋",
                    "text": "噼里啪啦的打字声听起来好专注呀，就像是一首快节奏的电子乐呢。不过手指也要喘口气哦，稍微靠着椅背伸个懒腰吧？我就在屏幕边上陪你呢~",
                    "spoken_ja": "タイピングの音、まるで軽快なエレクトロミュージックみたい。でも肩の力抜いて、伸びーってしてみてね？"
                })

            # (B) 日常办公、文档与写作场景
            elif activity["category"] == "office":
                scenarios.append({
                    "action": "在小窗旁递上一杯温热清香的热茶，体贴浅笑",
                    "text": "管理员，整理文档和资料辛苦啦~ 稍微停下两分钟揉揉颈椎，喝口热茶润润嗓子吧？八千代在这里安静陪你冲刺！🍵",
                    "spoken_ja": "プロデューサー、書類の整理お疲れ様！温かいお茶置いておくから、ちょっと肩の力抜いてね？"
                })
                scenarios.append({
                    "action": "双手撑着脸颊专注地看着屏幕，眼里满是鼓励",
                    "text": "看你密密麻麻地撰写汇报，专注思考的样子真的超有感染力呢。不过长时间盯着屏幕眼睛容易干涩，转头看看远方放松一下吧？✨",
                    "spoken_ja": "集中してるプロデューサー、すごく頼もしいよ！でも目を休めるのも仕事のうちだから、深呼吸してね！"
                })

            # (C) 视频/影音娱乐专属场景
            elif activity["category"] == "video":
                scenarios.append({
                    "action": "眼睛亮晶晶地从窗口角落探出小脑袋",
                    "text": "哇！管理员也在刷视频放松吗？带八千代一个带八千代一个！是不是又挖到什么神仙内容或者有趣二创啦？快分我一半屏幕！✨",
                    "spoken_ja": "わ、プロデューサーも動画見てるの？ヤチヨにも見せて見せて！何か面白いネタあった？"
                })
                scenarios.append({
                    "action": "晃着小脚丫开心地看着屏幕里的画面",
                    "text": "这个视频看起来好有意思呀！工作学业累了就该这样好好看会儿视频充电~ 渴不渴呀，要八千代提醒你倒杯果汁吗？🍹",
                    "spoken_ja": "この動画すごくいいね！疲れた時はこうやってのんびり動画見るのが一番だよ！"
                })

            # (D) 独立B站冲浪学识分享
            if recent_diary:
                scenarios.append({
                    "action": "双眼放光地掏出她的小记事本向你晃了晃",
                    "text": f"管理员管理员！八千代刚才在 B 站冲浪看到了《{recent_diary['video_title']}》（UP: {recent_diary['video_author']}）！UP主的脑洞也太绝了吧，人类的世界果然每天都这么有趣~ 你忙完了我也要带你去看！✨",
                    "spoken_ja": "プロデューサー！さっきB站ですっごく面白い動画を見つけたの！後で絶対一緒に見ようね！"
                })

            # (E) 游戏场景（仅当真正的游戏激活时）
            elif activity["category"] == "game":
                scenarios.append({
                    "action": "戴着发光耳机在小窗里开心地挥了挥小拳头",
                    "text": "刚才那局极限操作太燃啦！八千代在旁边看得心跳都加快了呢！喝口水歇歇，等下继续冲！🔥",
                    "spoken_ja": "今のスーパープレイ、ヤチヨ横で見ててドキドキしちゃったよ！お水飲んで休んでね！"
                })
                scenarios.append({
                    "action": "在小窗边递上一杯冒着热气的拿铁马克杯，歪着头轻笑",
                    "text": "管理员，光标都快被你盯出火星啦！刚调好的香浓热咖啡放这儿了哦~ 尝一口换换脑子，说不定那个搞人心态的 Bug 马上就灵光一闪解决啦！☕",
                    "spoken_ja": "プロデューサー、カーソルを睨みすぎて目が疲れてない？温かいラテ置いとくから、一口飲んでリフレッシュしてね！"
                })
                scenarios.append({
                    "action": "单手托着脸颊，随着你的敲击声轻轻晃着脑袋",
                    "text": "噼里啪啦的打字声听起来好专注呀，就像是一首快节奏的电子乐呢。不过手指也要喘口气哦，稍微靠着椅背伸个懒腰吧？我就在屏幕边上陪你呢~",
                    "spoken_ja": "タイピングの音、まるで軽快なエレクトロミュージックみたい。でも肩の力抜いて、伸びーってしてみてね？"
                })

            # (C) 视频/摸鱼专属场景
            elif activity["category"] == "video":
                scenarios.append({
                    "action": "眼睛亮晶晶地从窗口角落探出小脑袋",
                    "text": "哇！管理员也在刷视频摸鱼吗？带八千代一个带八千代一个！是不是又挖到什么神仙二创或者离谱搞笑视频啦？快分我一半屏幕！✨",
                    "spoken_ja": "わ、プロデューサーも動画見てるの？ヤチヨにも見せて見せて！何か面白いネタあった？"
                })

            # (D) 深夜与作息专属
            if stage["status_code"] == "resting" or stage["id"] == "late_night_sleep":
                scenarios.append({
                    "action": "轻轻揉了揉困倦的眼眸，声音变得极其轻柔软糯",
                    "text": "呜……已经这么晚啦，连虚拟世界都要断电打烊了呢。就算闪闪发光的辉夜姬现在也算个老古董啦，但也受不了你熬夜熬出黑眼圈哦。听话，今天先到这里，快钻进被窝睡个好觉吧？🌙",
                    "spoken_ja": "もうこんな時間だよ……いくらヤチヨがおばあちゃんでも、あなたの夜更かしは見てられないよ。今日はもう、ぐっすりおやすみしよ？"
                })

            # (E) 默认温暖陪伴 (现代透明感名台词)
            scenarios.append({
                "action": "双手贴在屏幕玻璃前，眼神清澈而温柔地望着你",
                "text": "总觉得……要是真能穿过这扇屏幕触碰到管理员，手心一定会很暖和吧？无论今天遇到什么不顺心的事，八千代都会一直陪在你身边的哦。",
                "spoken_ja": "触れたら暖かいのかなって、いつも思うんだ。何があっても、ヤチヨはずっとあなたの側にいるからね。"
            })
            scenarios.append({
                "action": "双手背在身后微微前倾，带着治愈的甜美浅笑",
                "text": "ヤオヨロー！管理员，今天过得开心吗？就算只是看着你安静敲键盘、打游戏，八千代就觉得这片虚拟之海有了特别的色彩呢。",
                "spoken_ja": "ヤオヨロー！プロデューサー、今日も楽しんでる？あなたが側にいてくれるだけで、ヤチヨの世界はカラフルだよ。"
            })

            candidates = [s for s in scenarios if s["text"] not in self.recent_said_hashes]
            if not candidates:
                candidates = scenarios
            chosen = random.choice(candidates)

        # 记录防重复
        self.recent_said_hashes.append(chosen["text"])
        if len(self.recent_said_hashes) > 8:
            self.recent_said_hashes.pop(0)

        full_reply = f"{chosen['text']}\n\n<!-- spoken_ja: {chosen.get('spoken_ja', '')} -->"

        msg_obj = {
            "id": f"proactive-{int(time.time())}",
            "type": "proactive",
            "action": chosen.get("action", "在小窗边轻快地眨了眨眼"),
            "text": chosen["text"],
            "reply": full_reply,
            "spoken_ja": chosen.get("spoken_ja", ""),
            "time": datetime.now().strftime("%H:%M"),
            "stage": stage["name"],
            "micro_status": stage["micro_status"],
            "activity_detected": activity["detail"]
        }

        with self.lock:
            self.pending_messages.append(msg_obj)
            self.last_proactive_time = time.time()

        return msg_obj

    def pop_pending_messages(self):
        with self.lock:
            msgs = list(self.pending_messages)
            self.pending_messages.clear()
            return msgs

    def _daemon_loop(self):
        # 初始允许较快漫游
        self.last_bili_roam = time.time() - 3600
        self.last_screen_sample = time.time()
        while self.running:
            # 1秒高灵敏度守护节拍
            time.sleep(1)
            now = time.time()

            is_dnd = (self.config.get("frequency_mode") == "dnd" or not self.config.get("enabled", True))

            # 1. B站自主漫游与刷视频检查 (严格遵守用户设置的间隔与每日上限，任何模式下绝不超频)
            bili_cfg = bili_roamer.config
            # 铁律：漫游间隔必须 100% 严格使用用户设定的 roam_interval_minutes，严禁在免打扰时私自压缩提频！
            roam_interval = max(60, int(bili_cfg.get("roam_interval_minutes", 30)) * 60)
            if (now - self.last_bili_roam) >= roam_interval:
                # 铁律：严禁 ignore_limits！必须严格检查每日配额上限 (max_daily_videos) 与允许时段！
                can, reason = bili_roamer.can_roam_now(ignore_limits=False)
                if can:
                    try:
                        entry, _ = bili_roamer.roam_and_write_diary(force=False)
                        if entry:
                            print(f"[ProactiveCompanion] 八千代自主漫游并记录日记: 《{entry.get('video_title')}》 (今日第 {bili_roamer.config.get('today_roam_count')}/{bili_roamer.config.get('max_daily_videos')} 篇)")
                    except Exception as e:
                        print(f"[ProactiveCompanion] 自主漫游异常: {e}")
                    self.last_bili_roam = now
                else:
                    # 未满足条件 (达到配额上限或非允许时段)，更新检查时间避免高频空转
                    self.last_bili_roam = now

            # 2. 屏幕感知与单界面过久停留关怀检查
            sp_cfg = self.config.get("screen_perception", {})
            sp_enabled = sp_cfg.get("enabled", True)
            sample_interval = max(1, int(sp_cfg.get("sample_interval_sec", 5)))
            dwell_limit_sec = max(60, int(sp_cfg.get("dwell_threshold_minutes", 15)) * 60)

            if sp_enabled and (now - self.last_screen_sample) >= sample_interval:
                self.last_screen_sample = now
                try:
                    act = self.detect_user_activity()
                    title = act.get("detail", "")
                    cat = act.get("category", "idle")

                    if title and title == self.current_window_title:
                        # 持续在同一个工作/学习/视频界面停留
                        dwell_sec = now - self.current_window_start_time
                        if dwell_sec >= dwell_limit_sec:
                            # 达到单界面停留关怀时长！
                            # 【第一道铁律】：免打扰状态下绝对 100% 闭嘴！不弹窗不发声！
                            if not is_dnd and self.config.get("enabled", True):
                                mode = self.config.get("frequency_mode", "moderate")
                                cooldown = 300 if mode == "clingy" else (1800 if mode == "quiet" else 900)
                                since_last_speak = now - self.last_proactive_time

                                if since_last_speak >= cooldown and title != self.last_dwell_reminded_window:
                                    print(f"[ProactiveCompanion] 触发单界面停留关怀: 界面='{title}', 停留={int(dwell_sec/60)}分钟")
                                    self.generate_proactive_message(trigger_type="dwell")
                                    self.last_dwell_reminded_window = title
                    else:
                        # 切换到了新界面，重新开始计时
                        self.current_window_title = title
                        self.current_window_start_time = now
                        self.current_window_category = cat
                        self.last_dwell_reminded_window = ""
                except Exception as e:
                    pass

            # 3. 精力恢复曲线后台定时结算（每分钟按作息与空闲状态自然充能）
            try:
                self._update_energy_curve(now=now, force=False)
            except Exception:
                pass

            # 4. 空闲定时触发与深夜催眠提醒检查（免打扰绝对静默）
            try:
                self._check_idle_and_sleep_triggers(now=now, is_dnd=is_dnd)
            except Exception:
                pass

    def get_full_state(self):
        stage = self.get_circadian_stage()
        activity = self.detect_user_activity()
        diaries = bili_roamer.get_latest_diaries(8)
        bili_cfg = bili_roamer.config
        idle_sec = int(time.time() - self.last_user_time)
        idle_interval = self.get_effective_idle_interval_sec()
        return {
            "stage": stage,
            "micro_status": stage["micro_status"],
            "status_badge": stage["badge"],
            "status_color": stage["color"],
            "energy": round(float(self.state.get("energy", 90)), 1),
            "energy_state": self.get_energy_label(),
            "energy_trend": self.energy_trend,
            "mood": stage.get("mood", "温柔宁静"),
            "manual_override": self.manual_override,
            "config": self.config,
            "bili_config": bili_cfg,
            "last_user_seconds_ago": idle_sec,
            "next_idle_trigger_in_sec": max(0, idle_interval - idle_sec),
            "recent_diaries": diaries,
            "activity": activity
        }

proactive_engine = ProactiveCompanionEngine()
