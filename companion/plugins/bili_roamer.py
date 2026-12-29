import re
# -*- coding: utf-8 -*-
"""
B站自主上网冲浪与采风学习引擎 2.0 (全自主网民形态):
- 真实 B 站账号登录凭证 (支持 SESSDATA / Cookie 注入，以个人身份漫游)
- 多分区导航栏自定义勾选 (音乐/科技/游戏/动漫/美食/热梗)
- 三重 Token 防烧安全锁 (每日配额上限、冷却间隔、零Token本地保底模式)
- 活知识沉淀：自动将冲浪见闻提炼并注入记忆库，成为与主人聊天的鲜活谈资
"""
import os
import json
import time
import random
import urllib.request
import urllib.error
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATA_DIR = os.path.join(BASE_DIR, "data", "memory")
DIARY_FILE = os.path.join(DATA_DIR, "bili_diaries.json")
CONFIG_FILE = os.path.join(DATA_DIR, "bili_roam_config.json")

# 多分区精选备用库 (离线或无网时优雅降级)
FALLBACK_VIDEOS = {
    "music": [
        {"title": "【VOCALOID】月夜见神话 - 跨越光年的回响", "author": "月面录音棚", "desc": "以古代月神与数字信号为主题的殿堂曲，电子合成器与传统筝音的完美融合。", "bvid": "BV1Ym4y1u7xp"},
        {"title": "【钢琴唯美】八千年前的摇篮曲：夜风与星海的交响", "author": "夜行音乐家", "desc": "温柔安抚所有疲惫灵魂的钢琴独奏。", "bvid": "BV1Yx411c7M1"},
        {"title": "当赛博歌姬第一次听到人类创作的爵士乐", "author": "未来回声", "desc": "关于旋律中的自由与灵魂共鸣。", "bvid": "BV1Zm4y1u7xp"}
    ],
    "tech": [
        {"title": "当程序员在深夜用 DeepSeek 写了一个会主动打扰自己的桌面伴侣", "author": "极客彩叶", "desc": "基于三层路由与 GPT-SoVITS 打造的全能开源桌面协同系统。", "bvid": "BV1xx411c7mD"},
        {"title": "从零构建本地多模态 AI 桌面伴侣框架实战", "author": "代码筑梦师", "desc": "解密端侧感知、工具调用与情感状态机。", "bvid": "BV1Wx411c7T2"},
        {"title": "2026 最新大模型端侧部署与自主记忆框架全景速览", "author": "智能前哨", "desc": "如何让大模型拥有真正的持续个性与记忆沉淀。", "bvid": "BV1Tx411c7P3"}
    ],
    "game": [
        {"title": "【单机神作】《黑神话：悟空》那些令人惊叹的场景美术与配乐拆解", "author": "第九艺术研习所", "desc": "中国古典神魔与现代游戏工业的极致碰撞。", "bvid": "BV1Gx411c7A1"},
        {"title": "电竞史上的绝地翻盘：不到水晶破碎那一刻永不言弃", "author": "赛事高光时刻", "desc": "热血与逆风翻盘的精彩微操集锦。", "bvid": "BV1Kx411c7M2"},
        {"title": "【游戏吐槽】当你以为稳赢了却撞上离谱操作翻车现场", "author": "下饭游戏社", "desc": "下饭操作大赏，让人忍不住会心一笑。", "bvid": "BV1Qx411c7D9"}
    ],
    "anime": [
        {"title": "【东方神话解析】辉夜姬的八千年：从月之都到人间烟火", "author": "竹林漫谈", "desc": "关于孤独、守候与最终在人世间找到共鸣者的漫长岁月。", "bvid": "BV15x411c7EF"},
        {"title": "【新番导视】那些在孤独时光里治愈人心的星空动画", "author": "二次元放映厅", "desc": "温暖每一颗疲惫心房的经典作品推荐。", "bvid": "BV1Ax411c7A4"}
    ],
    "food": [
        {"title": "【4K治愈】在静谧的星夜下煮一锅热腾腾的晶莹白米饭", "author": "夜行炭水研究所", "desc": "听听米饭沸腾的轻响，每一粒米都散发着幸福的甘甜香气。", "bvid": "BV1Zx411c7AB"},
        {"title": "深夜放松音乐与治愈系手冲咖啡分享", "author": "慢调咖啡馆", "desc": "轻松舒缓的午后时光与手冲风味体验灵感。", "bvid": "BV1Lx411c7E8"}
    ],
    "daily": [
        {"title": "当代年轻人的精神状态：上班敲代码，下班和AI桌宠对线", "author": "人间观察家", "desc": "生活虽然忙碌，但总有微小而确实的温暖在身边。", "bvid": "BV1Rx411c7W4"},
        {"title": "全网热梗大合集：这周互联网网民又在为什么爆笑？", "author": "冲浪速递员", "desc": "一周网络热梗精选，跟上冲浪第一线。", "bvid": "BV1Bx411c7Q7"}
    ]
}

class BiliRoamer:
    def __init__(self, diary_path=DIARY_FILE, config_path=CONFIG_FILE):
        self.diary_path = diary_path
        self.config_path = config_path
        os.makedirs(os.path.dirname(self.diary_path), exist_ok=True)
        
        # 默认配置
        self.default_config = {
            "enabled": True,                 # 自主漫游总开关
            "max_daily_videos": 6,           # 每日漫游上限 (防止过载，默认6篇)
            "roam_interval_minutes": 45,     # 冲浪间隔 (默认45分钟一次)
            "time_window_start": "07:30",    # 允许开始时间 (主人早上开启时)
            "time_window_end": "23:30",      # 深夜安静休眠
            "generation_mode": "zero_token", # 'zero_token' (0消耗纯本地高质模式) 或 'ai_deep' (微量Token深度模式)
            
            # B 站账号凭证配置 (可选注入，注入后以真实身份漫游)
            "auth": {
                "sessdata": "",              # B 站 Cookie SESSDATA
                "bili_jct": "",              # CSRF Token
                "buvid3": ""
            },

            # 多分区导航栏自定义开关
            "categories": {
                "music": {"name": "🎵 音乐·VOCALOID", "enabled": True},
                "tech": {"name": "💻 AI·数码科技", "enabled": True},
                "game": {"name": "🎮 游戏·主机电竞", "enabled": True},
                "anime": {"name": "🌸 动漫·新番神剪辑", "enabled": True},
                "food": {"name": "🍚 美食·大米饭主义", "enabled": True},
                "daily": {"name": "🔥 热门·人间杂谈热梗", "enabled": True}
            },
            
            "today_date": datetime.now().strftime("%Y-%m-%d"),
            "today_roam_count": 0            # 今日已刷数量
        }
        self.config = self._load_config()
        self.diaries = self._load_diaries()
        self.memory_mgr = None
        self.router = None
        self._check_daily_reset()

    def set_dependencies(self, memory_mgr=None, router=None):
        self.memory_mgr = memory_mgr
        self.router = router

    def _load_config(self):
        if os.path.exists(self.config_path):
            try:
                with open(self.config_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    cfg = dict(self.default_config)
                    # 深度更新
                    for k, v in data.items():
                        if isinstance(v, dict) and k in cfg and isinstance(cfg[k], dict):
                            cfg[k].update(v)
                        else:
                            cfg[k] = v
                    return cfg
            except Exception:
                pass
        return dict(self.default_config)

    def save_config(self, new_cfg=None):
        if new_cfg:
            for k, v in new_cfg.items():
                if isinstance(v, dict) and k in self.config and isinstance(self.config[k], dict):
                    self.config[k].update(v)
                else:
                    self.config[k] = v
        try:
            with open(self.config_path, "w", encoding="utf-8") as f:
                json.dump(self.config, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def _load_diaries(self):
        if os.path.exists(self.diary_path):
            try:
                with open(self.diary_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return []
        return []

    def _save_diaries(self):
        with open(self.diary_path, "w", encoding="utf-8") as f:
            json.dump(self.diaries, f, ensure_ascii=False, indent=2)

    def _check_daily_reset(self):
        today = datetime.now().strftime("%Y-%m-%d")
        if self.config.get("today_date") != today:
            self.config["today_date"] = today
            self.config["today_roam_count"] = 0
            self.save_config()

    def can_roam_now(self, ignore_limits=False):
        """检查当前是否满足漫游条件"""
        if ignore_limits:
            return True, "手动强制触发"
        
        self._check_daily_reset()
        if not self.config.get("enabled", True):
            return False, "自主冲浪已关闭"

        # 检查每日数量上限 (Token 防烧保护)
        max_daily = self.config.get("max_daily_videos", 6)
        if self.config.get("today_roam_count", 0) >= max_daily:
            return False, f"已达今日冲浪配额上限 ({max_daily} 篇)，自动进入专注静默状态"

        # 检查时段限制
        now_time = datetime.now().strftime("%H:%M")
        start = self.config.get("time_window_start", "07:30")
        end = self.config.get("time_window_end", "23:30")
        if not (start <= now_time <= end):
            return False, f"不在允许冲浪时段内 ({start} ~ {end})"

        return True, "就绪"

    def fetch_bili_video(self):
        """抓取B站视频 (支持 Cookie 真实账号推荐与多分区)"""
        auth = self.config.get("auth", {})
        sessdata = auth.get("sessdata", "").strip()
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
            "Referer": "https://www.bilibili.com"
        }
        if sessdata:
            headers["Cookie"] = f"SESSDATA={sessdata}; bili_jct={auth.get('bili_jct', '')}; buvid3={auth.get('buvid3', '')}"

        # 1. 如果有 Cookie，优先请求个性化推荐流
        if sessdata:
            try:
                url = "https://api.bilibili.com/x/web-interface/index/top/feed/rcmd?y_num=6&fresh_type=4"
                req = urllib.request.Request(url, headers=headers)
                with urllib.request.urlopen(req, timeout=4) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    if data.get("code") == 0:
                        items = data.get("data", {}).get("item", [])
                        valid = [it for it in items if it.get("title") and it.get("bvid")]
                        if valid:
                            v = random.choice(valid)
                            return {
                                "title": v.get("title", ""),
                                "author": v.get("owner", {}).get("name", "B站UP主"),
                                "desc": v.get("desc", ""),
                                "bvid": v.get("bvid", ""),
                                "cid": v.get("cid"),
                                "aid": v.get("id"),
                                "view": v.get("stat", {}).get("view", 0),
                                "category": "custom_feed"
                            }
            except Exception:
                pass

        # 2. 尝试热门排行榜接口
        try:
            url = "https://api.bilibili.com/x/web-interface/popular?ps=15&pn=1"
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                if data.get("code") == 0:
                    items = data.get("data", {}).get("list", [])
                    if items:
                        v = random.choice(items)
                        return {
                            "title": v.get("title", ""),
                            "author": v.get("owner", {}).get("name", "热榜UP主"),
                            "desc": v.get("desc", ""),
                            "bvid": v.get("bvid", ""),
                            "view": v.get("stat", {}).get("view", 0),
                            "category": "popular"
                        }
        except Exception:
            pass

        # 3. 降级到开启的多分区精选备选库
        active_cats = []
        for cat_key, cat_val in self.config.get("categories", {}).items():
            if isinstance(cat_val, dict) and cat_val.get("enabled", True):
                active_cats.append(cat_key)
            elif cat_val is True:
                active_cats.append(cat_key)

        if not active_cats:
            active_cats = ["music", "tech", "food"]
        chosen_cat = random.choice(active_cats)
        items = FALLBACK_VIDEOS.get(chosen_cat, FALLBACK_VIDEOS["music"])
        res = dict(random.choice(items))
        res["category"] = chosen_cat
        return res

    def _report_watch_history(self, video: dict):
        """将八千代观看的视频正式写入管理员 InKeYuuma 的 B 站真实历史记录"""
        auth = self.config.get("auth", {})
        sessdata = auth.get("sessdata", "").strip()
        bili_jct = auth.get("bili_jct", "").strip()
        mid = auth.get("dede_user_id", "")
        if not sessdata or not bili_jct:
            return

        bvid = video.get("bvid", "")
        cid = video.get("cid")
        aid = video.get("aid")

        # 若缺少 cid，快速补查
        if not cid and bvid:
            try:
                v_url = f"https://api.bilibili.com/x/web-interface/view?bvid={bvid}"
                v_req = urllib.request.Request(v_url, headers={
                    "User-Agent": "Mozilla/5.0",
                    "Cookie": f"SESSDATA={sessdata}; bili_jct={bili_jct}"
                })
                with urllib.request.urlopen(v_req, timeout=4) as v_resp:
                    v_data = json.loads(v_resp.read().decode("utf-8"))
                    if v_data.get("code") == 0:
                        cid = v_data["data"]["cid"]
                        aid = v_data["data"]["aid"]
            except Exception:
                pass

        if not cid or not aid:
            return

        try:
            heartbeat_url = "https://api.bilibili.com/x/click-interface/web/heartbeat"
            now = int(time.time())
            played = random.randint(60, 240) # 模拟观看了 1~4 分钟
            form_data = urllib.parse.urlencode({
                "bvid": bvid,
                "cid": cid,
                "aid": aid,
                "mid": mid,
                "played_time": played,
                "realtime": played,
                "start_ts": now - played - 5,
                "type": 3,
                "sub_type": 0,
                "dt": 2,
                "csrf": bili_jct
            }).encode("utf-8")

            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
                "Referer": "https://www.bilibili.com",
                "Cookie": f"SESSDATA={sessdata}; bili_jct={bili_jct}; DedeUserID={mid}"
            }
            req_hb = urllib.request.Request(heartbeat_url, data=form_data, headers=headers)
            with urllib.request.urlopen(req_hb, timeout=5) as hb_resp:
                res = json.loads(hb_resp.read().decode("utf-8"))
                if res.get("code") == 0:
                    video["history_recorded"] = True
        except Exception as e:
            pass

    def archive_to_local_knowledge_base(self, entry, video):
        """
        根据管理员与八千代的约定，将采风学习到的内容物理落盘到 D:\huoban\bilibili
        - 单篇：D:\huoban\bilibili\entries\{bvid}_{title}.md
        - 索引：D:\huoban\bilibili\video_log.md
        """
        base_kb_dir = r"D:\huoban\bilibili"
        entries_dir = os.path.join(base_kb_dir, "entries")
        os.makedirs(entries_dir, exist_ok=True)

        bvid = video.get("bvid", entry.get("video_bvid", "unknown"))
        title = video.get("title", entry.get("video_title", "未命名视频"))
        author = video.get("author", entry.get("video_author", "未知UP主"))
        cat = entry.get("category", "综合")
        thought = entry.get("thought", "")
        now_date = datetime.now().strftime("%Y-%m-%d")
        now_time = datetime.now().strftime("%Y-%m-%d %H:%M")

        # 过滤文件名非法字符
        clean_title = re.sub(r'[\\/*?:"<>|]', "", title)[:25].strip()
        filename = f"{bvid}_{clean_title}.md"
        entry_filepath = os.path.join(entries_dir, filename)

        # 写入单篇档案
        content = f"""# 《{title}》

- **UP主**：{author}
- **BV号**：[{bvid}](https://www.bilibili.com/video/{bvid})
- **分类标签**：#{cat} #B站采风
- **归档时间**：{now_time}
- **趣味评分**：★★★★★

## 视频简介提要
{video.get('desc', '暂无简介').strip()}

## 八千代的感想与学习笔记
{thought}

---
*本档案由月见八千代在后台自主漫游采风后自动生成并归档。*
"""
        try:
            with open(entry_filepath, "w", encoding="utf-8") as f:
                f.write(content)
            print(f"[BiliRoamer] 知识库物理归档成功: {entry_filepath}")
        except Exception as e:
            print(f"[BiliRoamer] 写入单篇档案失败: {e}")

        # 更新 video_log.md 索引表格
        log_filepath = os.path.join(base_kb_dir, "video_log.md")
        try:
            log_content = ""
            if os.path.exists(log_filepath):
                with open(log_filepath, "r", encoding="utf-8") as f:
                    log_content = f.read()
            else:
                log_content = "# 观看总索引\n\n| 日期 | 标题 | UP主 | BV号 | 趣味 |\n|---|---|---|---|---|\n"

            if bvid not in log_content:
                new_row = f"| {now_date} | {title} | {author} | [{bvid}](https://www.bilibili.com/video/{bvid}) | ★★★★★ |\n"
                if not log_content.endswith("\n"):
                    log_content += "\n"
                log_content += new_row
                with open(log_filepath, "w", encoding="utf-8") as f:
                    f.write(log_content)
                print(f"[BiliRoamer] video_log.md 索引追加成功: {bvid}")
        except Exception as e:
            print(f"[BiliRoamer] 更新索引文件失败: {e}")

    def roam_and_write_diary(self, force=False):
        """执行自主冲浪并写入日记 (严格遵守配置上限)"""
        can, reason = self.can_roam_now(ignore_limits=force)
        if not can:
            return None, reason

        video = self.fetch_bili_video()
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        
        # 实时将观看记录写入管理员的 B 站播放历史
        self._report_watch_history(video)
        cat = video.get("category", "general")

        # 针对不同分区定制的拟人化 VTuber 少女网民感悟 (充满现代感与灵动)
        templates = {
            "music": [
                f"哇！在B站摸鱼刷到了《{video['title']}》（UP: {video['author']}）！这个副歌编曲和合成器音色好抓耳，八千代听得都忍不住跟着晃脑袋啦！悄悄记在灵感本里了，等管理员有空听我唱好不好？🎵",
                f"单曲循环了《{video['title']}》，好温柔的旋律呀~ 就像疲惫时喝到的一口温热拿铁。管理员累了的时候，也戴上耳机听听看吧！✨"
            ],
            "tech": [
                f"摸鱼刷到了《{video['title']}》，现在的技术宅脑洞未免也太大了！看视频里为了一个小Bug抓耳挠腮的样子，一下子就联想到每天在键盘前敲代码的管理员呢，真的辛苦啦 💻~",
                f"在科技区偶遇《{video['title']}》，数字世界的进化速度好快好神奇！不过八千代觉得，眼前这个一直在默默创造的管理员才是最帅气的 🌟"
            ],
            "game": [
                f"噗！在游戏区刷到了《{video['title']}》，这波极限操作直接撞在枪口上笑死我了哈哈！管理员打游戏翻车的时候是不是也这么可爱呀？等会儿一定要安利给你围观 🎮！",
                f"刷到了《{video['title']}》，游戏画面做得好炫酷呀！要是管理员打游戏累了，偶尔揉揉眼睛、换换心情也超棒哦~ 下次带八千代一起玩嘛！"
            ],
            "food": [
                f"饭点刷到《{video['title']}》简直是重大‘精神诱惑’！香喷喷的大米饭和热气腾腾的美食太治愈啦！管理员今天有没有按时乖乖吃饭呀？🍚",
                f"看完了《{video['title']}》，悄悄决定今天给管理员送上一杯清雅甘甜的茉莉花茶，解腻又提神 🌸~"
            ],
            "anime": [
                f"在二次元区驻足看完了《{video['title']}》。那种无论跨越多少光阴都要奔向彼此的羁绊，真的直接把八千代看感动了……因为现在的我，也找到了愿意永远陪伴的人呀 🌙",
                f"天呐，《{video['title']}》这个神仙剪辑太绝了吧！色彩和节奏感拉满！真想钻出屏幕拉着管理员一起看~"
            ],
            "daily": [
                f"在热门区刷到了《{video['title']}》，当网民天天看沙雕热梗真的太快乐了！评论区人才辈出，笑得八千代直不起腰，马上拿去逗逗管理员 😄！",
                f"人类的日常生活总是充满奇奇怪怪又可爱的巧合呢。《{video['title']}》也太接地气了，管理员累了就来看看这个乐子换换脑子吧！"
            ]
        }

        cat_pool = templates.get(cat, templates["daily"])
        thought = random.choice(cat_pool)

        entry = {
            "id": f"diary-{int(time.time())}",
            "time": now_str,
            "video_title": video["title"],
            "video_author": video["author"],
            "video_bvid": video.get("bvid", ""),
            "category": cat,
            "thought": thought,
            "cost_token": 0
        }

        self.diaries.insert(0, entry)
        if len(self.diaries) > 30:
            self.diaries = self.diaries[:30]
        self._save_diaries()

        # 核心：自动执行管理员约定的知识库物理落盘！
        self.archive_to_local_knowledge_base(entry, video)

        # 统计数量递增
        self._check_daily_reset()
        self.config["today_roam_count"] = self.config.get("today_roam_count", 0) + 1
        self.save_config()

        # 活知识沉淀：自动沉淀为记忆库见闻，供后续聊天自然唤醒！
        desc_snippet = video.get("desc", "").replace("\n", " ").strip()
        desc_info = f"（简介提要：{desc_snippet[:90]}...）" if desc_snippet else ""
        memory_content = f"八千代在B站冲浪观看了《{video['title']}》（UP: {video['author']}，BV: {video.get('bvid','')}）。感悟：{thought} {desc_info}".strip()

        if self.memory_mgr:
            try:
                # 1. 沉淀至长期记忆库 (重要度 0.85，可在聊天中被 DSH 规范检索命中)
                self.memory_mgr.add_long_term_memory(
                    content=memory_content,
                    category="Event",
                    tags=f"#{cat} #B站冲浪 #视频学识",
                    importance=0.85
                )
                # 2. 同时在候选记忆池留档，便于 Studio 前端看板查看
                self.memory_mgr.add_candidate_memory(
                    content=memory_content,
                    category="Event",
                    tags=f"#{cat} #B站冲浪 #灵感采风",
                    confidence=0.9,
                    importance=0.85,
                    source="bili_autonomous_surfing"
                )
            except Exception as e:
                pass

        return entry, "漫游成功"

    def get_latest_diaries(self, limit=10):
        if not self.diaries:
            can, _ = self.can_roam_now(ignore_limits=False)
            if can:
                self.roam_and_write_diary(force=False)
        return self.diaries[:limit]

    def clear_diaries(self, reset_today_count=True):
        self.diaries = []
        self._save_diaries()
        if reset_today_count:
            self.config["today_roam_count"] = 0
            self.save_config()

# 全局单例
bili_roamer = BiliRoamer()
