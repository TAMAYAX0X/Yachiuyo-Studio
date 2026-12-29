# -*- coding: utf-8 -*-
"""
本地微信聊天语料风格学习与检索模块 (Style-RAG)
--------------------------------------------------------------------
核心能力：
1. 纯本地 SQLite 存储 (D:\huoban\data\memory\chat_style_corpus.db)，绝不上传任何云端
2. 支持导入微信导出的 CSV (PyWxDump / WeChatMsg / Moect)、JSON/JSONL (chatlog / WeClone) 与 TXT
3. 自动隐私脱敏（过滤手机号/身份证/邮箱/银行卡/URL/系统消息/长篇转发），合并连续短消息并提取问答对
4. 内置精选真人微信短句种子语料；一旦导入用户微信记录，优先检索用户真实语料（高权重加权）
5. 毫秒级中文 2-gram + 词元余弦相似度检索，动态为八千代注入“真实人类怎么接话”的上下文锚点
"""
import csv
import io
import json
import math
import os
import re
import sqlite3
import threading
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple


# 常见隐私/无效消息过滤正则
_URL_RE = re.compile(r"https?://\S+|www\.\S+", re.IGNORECASE)
_PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
_IDCARD_RE = re.compile(r"(?<!\d)\d{17}[\dXx](?!\d)")
_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_LONG_NUM_RE = re.compile(r"(?<!\d)\d{11,}(?!\d)")
_SYS_MSG_RE = re.compile(
    r"(?:撤回了一条消息|拍了拍|邀请.*加入群聊|修改群名为|已成为好友|收到红包|发出红包|"
    r"\[图片\]|\[表情\]|\[语音\]|\[视频\]|\[文件\]|\[链接\]|\[动画表情\]|\[转账\]|\[位置\]|"
    r"<msg>|<?xml|wxid_|ChatRoom|你已添加了|以上是打招呼的内容)",
    re.IGNORECASE,
)

# 内置高活人感中文微信短句种子（绝无客服腔、无转折说教、无强行任务反问，展示自然单条与 || 双气泡拆条）
DEFAULT_SEED_PAIRS: List[Tuple[str, str]] = [
    ("你想玩vrchat吗", "想啊||不过我这会儿还没模型呢，先云逛一下"),
    ("我给你做个3D模型进vrchat吧", "真的假的||那我可记着了，别鸽我啊"),
    ("周末干嘛去", "打算睡到自然醒再说，平时起太早了"),
    ("今晚吃什么好", "脑子空了，不如随便点个外卖或者煮碗面"),
    ("好困啊今天改了一天东西", "快睡吧，别硬撑了||明天醒了再看一样的"),
    ("外面下雨了", "刚好名正言顺窝屋里不出门了"),
    ("刚喝了杯拿铁好苦", "是不是忘了让店员加奶或者豆子烘太深了"),
    ("我买了个新键盘", "什么轴的||快让我听听响不响"),
    ("突然不想干活了", "正常，摸会儿鱼歇十分钟再说"),
    ("刚才差点把代码删了", "吓死我了||还好没真删吧"),
    ("你平时喜欢听什么歌", "偏安静带点节奏的那种，深夜听着不吵"),
    ("感觉自己最近好菜", "别瞎想，你前两天还搞定那么大一堆事呢"),
    ("今天心情莫名很好", "那不错啊，遇到啥好事了"),
    ("半夜饿了怎么办", "忍住||不行就泡杯热的骗骗肚子"),
    ("明天要早起完蛋了", "那你现在赶紧把手机放下闭眼"),
    ("刚看完一部超好看的番", "叫啥名，别光自己夸啊快安利一下"),
    ("我朋友说这个游戏超好玩", "啥类型的，联机还是单机啊"),
    ("今天天气真舒服", "这种天就适合出门晃悠一圈吹吹风"),
    ("完了我好像感冒了", "赶紧多喝热水早点躺着，别又熬到两三点"),
    ("你觉得这配色好看吗", "挺顺眼的，比刚才那版干净多了"),
    ("哈哈哈哈笑死我了", "啥呀快发我看看，别自己乐"),
    ("无聊死了", "我也闲着呢，要不随便找个视频刷刷"),
    ("终于搞定了", "牛啊||可以彻底松口气了"),
    ("我好像把东西弄坏了", "先别慌，看看还能不能撤回或者救一下"),
    ("下次带你去好玩的地方", "行啊，说话算话"),
]


def _clean_single_utterance(text: str) -> str:
    """清洗单条微信消息，剔除隐私、链接、系统提示与过长公文"""
    if not text:
        return ""
    s = str(text).strip()
    if not s or _SYS_MSG_RE.search(s):
        return ""
    # 剔除 URL 和隐私号码
    s = _URL_RE.sub("", s)
    s = _PHONE_RE.sub("", s)
    s = _IDCARD_RE.sub("", s)
    s = _EMAIL_RE.sub("", s)
    s = _LONG_NUM_RE.sub("", s)
    # 剔除微信引用前缀与多余换行
    s = re.sub(r"「[^」]{1,120}」\s*-{3,}\s*", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    # 过短（纯符号/1字无意义）或过长（大段转发/报错/文章）不适合作为口语风格样本
    if len(s) < 2 or len(s) > 120:
        return ""
    if not re.search(r"[\u4e00-\u9fffA-Za-z]", s):
        return ""
    return s


def _tokenize_zh(text: str) -> Counter:
    """轻量级中文 2-gram + 英文词元分词器（零外部依赖，毫秒级检索）"""
    clean = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", (text or "").lower())
    if not clean:
        return Counter()
    tokens: List[str] = []
    # 中文单字 + 双字切分（2-gram 权重更高）
    zh_chars = re.findall(r"[\u4e00-\u9fff]", clean)
    tokens.extend(zh_chars)
    for i in range(len(zh_chars) - 1):
        bg = zh_chars[i] + zh_chars[i + 1]
        tokens.append(bg)
        tokens.append(bg)
    # 英文/数字词元
    en_words = re.findall(r"[a-z0-9]{2,}", (text or "").lower())
    for w in en_words:
        tokens.append(w)
        tokens.append(w)
    return Counter(tokens)


def _cosine_sim(c1: Counter, c2: Counter) -> float:
    if not c1 or not c2:
        return 0.0
    common = set(c1.keys()) & set(c2.keys())
    if not common:
        return 0.0
    dot = sum(c1[k] * c2[k] for k in common)
    n1 = math.sqrt(sum(v * v for v in c1.values()))
    n2 = math.sqrt(sum(v * v for v in c2.values()))
    if n1 <= 0 or n2 <= 0:
        return 0.0
    return dot / (n1 * n2)


class ChatStyleCorpus:
    """八千代本地微信语料风格库（Style-RAG）"""

    def __init__(self, data_dir: str):
        os.makedirs(data_dir, exist_ok=True)
        self.db_path = os.path.join(data_dir, "chat_style_corpus.db")
        self._lock = threading.RLock()
        self._cache: List[Dict[str, Any]] = []
        self._cache_dirty = True
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.db_path, check_same_thread=False)

    def _init_db(self):
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS style_pairs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        prompt TEXT NOT NULL,
                        reply TEXT NOT NULL,
                        source TEXT NOT NULL DEFAULT 'user',
                        speaker TEXT DEFAULT '',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE(prompt, reply)
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS style_settings (
                        key TEXT PRIMARY KEY,
                        value TEXT NOT NULL
                    )
                    """
                )
                # 默认设置：开启风格注入 + 开启微信式分条短气泡
                cur.execute("INSERT OR IGNORE INTO style_settings(key, value) VALUES ('enabled', '1')")
                cur.execute("INSERT OR IGNORE INTO style_settings(key, value) VALUES ('split_bubbles', '1')")

                # 若内置种子缺失则补齐
                for p, r in DEFAULT_SEED_PAIRS:
                    cur.execute(
                        "INSERT OR IGNORE INTO style_pairs(prompt, reply, source, speaker) VALUES (?, ?, 'seed', 'seed')",
                        (p, r),
                    )
                conn.commit()
            finally:
                conn.close()
            self._cache_dirty = True

    def get_settings(self) -> Dict[str, bool]:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                rows = dict(cur.execute("SELECT key, value FROM style_settings").fetchall())
                return {
                    "enabled": rows.get("enabled", "1") == "1",
                    "split_bubbles": rows.get("split_bubbles", "1") == "1",
                }
            finally:
                conn.close()

    def update_settings(self, enabled: Optional[bool] = None, split_bubbles: Optional[bool] = None) -> Dict[str, bool]:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                if enabled is not None:
                    cur.execute(
                        "INSERT OR REPLACE INTO style_settings(key, value) VALUES ('enabled', ?)",
                        ("1" if enabled else "0",),
                    )
                if split_bubbles is not None:
                    cur.execute(
                        "INSERT OR REPLACE INTO style_settings(key, value) VALUES ('split_bubbles', ?)",
                        ("1" if split_bubbles else "0",),
                    )
                conn.commit()
            finally:
                conn.close()
            return self.get_settings()

    def _reload_cache_if_needed(self):
        if not self._cache_dirty:
            return
        conn = self._connect()
        try:
            cur = conn.cursor()
            rows = cur.execute(
                "SELECT id, prompt, reply, source, speaker FROM style_pairs ORDER BY id DESC LIMIT 8000"
            ).fetchall()
            items = []
            for rid, p, r, src, spk in rows:
                items.append({
                    "id": rid,
                    "prompt": p,
                    "reply": r,
                    "source": src,
                    "speaker": spk or "",
                    "vec": _tokenize_zh(p + " " + r),
                    "p_vec": _tokenize_zh(p),
                })
            self._cache = items
            self._cache_dirty = False
        finally:
            conn.close()

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                user_cnt = cur.execute("SELECT COUNT(*) FROM style_pairs WHERE source = 'user'").fetchone()[0]
                seed_cnt = cur.execute("SELECT COUNT(*) FROM style_pairs WHERE source = 'seed'").fetchone()[0]
                samples_raw = cur.execute(
                    """
                    SELECT prompt, reply, source, speaker FROM style_pairs
                    ORDER BY CASE WHEN source = 'user' THEN 0 ELSE 1 END, id DESC
                    LIMIT 6
                    """
                ).fetchall()
                samples = [
                    {"prompt": p, "reply": r, "source": src, "speaker": spk or ""}
                    for p, r, src, spk in samples_raw
                ]
                settings = self.get_settings()
                return {
                    "ok": True,
                    "enabled": settings["enabled"],
                    "split_bubbles": settings["split_bubbles"],
                    "user_count": user_cnt,
                    "seed_count": seed_cnt,
                    "total_count": user_cnt + seed_cnt,
                    "samples": samples,
                    "db_path": self.db_path,
                }
            finally:
                conn.close()

    def clear_user_corpus(self) -> int:
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                cur.execute("DELETE FROM style_pairs WHERE source = 'user'")
                deleted = cur.rowcount
                conn.commit()
            finally:
                conn.close()
            self._cache_dirty = True
            return deleted

    def _turns_to_pairs(self, turns: List[Tuple[str, str]], target_speaker: str = "") -> List[Tuple[str, str, str]]:
        """
        将按时间排列的 (speaker, text) 聊天流，合并同人连发短句（用 || 保留真实连发节奏），
        再提取相邻不同说话人的 (prompt, reply, speaker) 对话对。
        """
        merged: List[Tuple[str, List[str]]] = []
        for spk, raw_txt in turns:
            txt = _clean_single_utterance(raw_txt)
            if not txt:
                continue
            spk_norm = (spk or "").strip() or "unknown"
            if merged and merged[-1][0] == spk_norm:
                # 微信连发最多合并 3 条极短句，保留真人连发习惯
                if len(merged[-1][1]) < 3 and len(txt) <= 45:
                    merged[-1][1].append(txt)
            else:
                merged.append((spk_norm, [txt]))

        target_low = (target_speaker or "").strip().lower()
        pairs: List[Tuple[str, str, str]] = []
        for i in range(1, len(merged)):
            prev_spk, prev_msgs = merged[i - 1]
            cur_spk, cur_msgs = merged[i]
            if prev_spk == cur_spk:
                continue
            if target_low and (target_low not in cur_spk.lower()):
                continue
            prompt_str = " ".join(prev_msgs).strip()
            reply_str = "||".join(cur_msgs).strip()
            if 2 <= len(prompt_str) <= 140 and 2 <= len(reply_str) <= 130:
                pairs.append((prompt_str, reply_str, cur_spk))
        return pairs

    def _parse_csv(self, content: str, target_speaker: str = "") -> List[Tuple[str, str, str]]:
        reader = csv.DictReader(io.StringIO(content))
        if not reader.fieldnames:
            return []
        fmap = {f.strip().lower(): f for f in reader.fieldnames if f}

        def pick_col(candidates: List[str]) -> Optional[str]:
            for c in candidates:
                if c in fmap:
                    return fmap[c]
            return None

        col_msg = pick_col(["strcontent", "content", "msg", "message", "text", "内容", "消息内容"])
        col_nick = pick_col(["nickname", "nick_name", "sendername", "sender_name", "sender", "speaker", "发送者", "昵称"])
        col_issender = pick_col(["issender", "is_sender", "isself", "is_self"])
        col_talker = pick_col(["talker", "wxid"])
        col_type = pick_col(["type", "type_name", "msgtype", "消息类型"])
        if not col_msg:
            return []

        turns: List[Tuple[str, str]] = []
        for row in reader:
            if col_type:
                tval = str(row.get(col_type) or "").strip().lower()
                # PyWxDump/WeChatMsg 文本类型一般为 1 / text / 文本
                if tval and tval not in ("1", "text", "文本", "chat", "0"):
                    continue
            msg = str(row.get(col_msg) or "").strip()
            if not msg:
                continue
            raw_nick = str(row.get(col_nick) or "").strip() if col_nick else ""
            raw_is = str(row.get(col_issender) or "").strip() if col_issender else ""
            if raw_nick and raw_nick not in ("0", "1", "true", "false", "True", "False"):
                spk = raw_nick
            elif raw_is in ("1", "true", "True", "我", "me", "self"):
                spk = "self"
            elif raw_is in ("0", "false", "False"):
                spk = (str(row.get(col_talker) or "").strip() if col_talker else "") or "other"
            else:
                spk = (str(row.get(col_talker) or "").strip() if col_talker else "") or "other"
            turns.append((spk, msg))

        # 若用户未指定 target_speaker 且导出里只有 self/other，则优先学对方(other)或双方自然回复
        if not target_speaker and turns:
            speakers = {s for s, _ in turns}
            if speakers == {"self", "other"}:
                # 双向都自然学习，因为好友和自己都是真实人类说话方式
                return self._turns_to_pairs(turns, target_speaker="")
        return self._turns_to_pairs(turns, target_speaker=target_speaker)

    def _parse_json(self, content: str, target_speaker: str = "") -> List[Tuple[str, str, str]]:
        content_strip = content.strip()
        data: Any = None
        try:
            data = json.loads(content_strip)
        except Exception:
            # 兼容 JSONL（每行一个 JSON 对象）
            objs = []
            for line in content_strip.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    objs.append(json.loads(line))
                except Exception:
                    continue
            data = objs

        if isinstance(data, dict):
            for k in ("messages", "data", "items", "records", "chats"):
                if isinstance(data.get(k), list):
                    data = data[k]
                    break

        if not isinstance(data, list):
            return []

        pairs: List[Tuple[str, str, str]] = []
        turns: List[Tuple[str, str]] = []

        for item in data:
            if not isinstance(item, dict):
                continue
            # 格式 A：直接是 instruction/output 或 prompt/reply 或 conversations (WeClone / ShareGPT)
            if "instruction" in item and "output" in item:
                p = _clean_single_utterance(str(item.get("instruction") or "") + " " + str(item.get("input") or ""))
                r = _clean_single_utterance(str(item.get("output") or ""))
                if p and r:
                    pairs.append((p, r, target_speaker or "json"))
                continue
            if "prompt" in item and "reply" in item:
                p = _clean_single_utterance(str(item.get("prompt") or ""))
                r = _clean_single_utterance(str(item.get("reply") or ""))
                if p and r:
                    pairs.append((p, r, target_speaker or "json"))
                continue
            if isinstance(item.get("conversations"), list):
                convs = item["conversations"]
                for idx in range(1, len(convs)):
                    prev_m = convs[idx - 1]
                    cur_m = convs[idx]
                    p = _clean_single_utterance(str(prev_m.get("value") or prev_m.get("content") or ""))
                    r = _clean_single_utterance(str(cur_m.get("value") or cur_m.get("content") or ""))
                    if p and r:
                        pairs.append((p, r, str(cur_m.get("from") or cur_m.get("role") or "json")))
                continue
            # 格式 B：chatlog / Moect 消息流条目
            msg = str(item.get("content") or item.get("StrContent") or item.get("text") or item.get("msg") or "").strip()
            if not msg:
                continue
            spk = str(
                item.get("senderName")
                or item.get("sender")
                or item.get("nickname")
                or item.get("talker")
                or ("self" if item.get("isSelf") or item.get("is_sender") == 1 else "other")
            )
            turns.append((spk, msg))

        if turns:
            pairs.extend(self._turns_to_pairs(turns, target_speaker=target_speaker))
        return pairs

    def _parse_txt(self, content: str, target_speaker: str = "") -> List[Tuple[str, str, str]]:
        lines = [ln.strip() for ln in content.splitlines() if ln.strip()]
        turns: List[Tuple[str, str]] = []
        # 模式 1：微信导出常见 "昵称 2025-05-01 12:34:56" 下一行是内容
        header_re = re.compile(r"^(.{1,24}?)\s+\d{4}[-/]\d{1,2}[-/]\d{1,2}\s+\d{1,2}:\d{2}(?::\d{2})?$")
        # 模式 2："昵称: 消息内容" 或 "昵称：消息内容"
        colon_re = re.compile(r"^([^:：\s]{1,18})[:：]\s*(.+)$")

        cur_header_spk: Optional[str] = None
        for ln in lines:
            mh = header_re.match(ln)
            if mh:
                cur_header_spk = mh.group(1).strip()
                continue
            if cur_header_spk:
                turns.append((cur_header_spk, ln))
                cur_header_spk = None
                continue
            mc = colon_re.match(ln)
            if mc:
                turns.append((mc.group(1).strip(), mc.group(2).strip()))
            else:
                # 纯文本兜底：交替作为对话行
                turns.append(("A" if len(turns) % 2 == 0 else "B", ln))

        return self._turns_to_pairs(turns, target_speaker=target_speaker)

    def import_content(self, filename: str, content: str, target_speaker: str = "") -> Dict[str, Any]:
        """导入用户本地导出的微信聊天记录（自动识别 CSV / JSON / JSONL / TXT 并脱敏）"""
        if not content or not content.strip():
            return {"ok": False, "error": "文件内容为空"}

        ext = os.path.splitext(filename or "")[1].lower()
        # 去除 UTF-8 BOM
        if content.startswith("\ufeff"):
            content = content[1:]

        if ext == ".csv":
            pairs = self._parse_csv(content, target_speaker=target_speaker)
        elif ext in (".json", ".jsonl"):
            pairs = self._parse_json(content, target_speaker=target_speaker)
        else:
            # 自动嗅探 JSON / CSV / TXT
            stripped = content.lstrip()
            if stripped.startswith("{") or stripped.startswith("["):
                pairs = self._parse_json(content, target_speaker=target_speaker)
            elif "," in (stripped.splitlines()[0] if stripped else "") and any(
                k in (stripped.splitlines()[0].lower() if stripped else "")
                for k in ("content", "strcontent", "message", "msg", "内容")
            ):
                pairs = self._parse_csv(content, target_speaker=target_speaker)
            else:
                pairs = self._parse_txt(content, target_speaker=target_speaker)

        if not pairs:
            return {
                "ok": False,
                "error": "未解析出有效的自然口语对话（请确认文件为微信导出的 CSV / JSON / TXT，且包含双方文字聊天内容）",
            }

        # 单次最多导入 6000 条精选对话对，保持本地秒级检索
        pairs = pairs[:6000]
        inserted = 0
        with self._lock:
            conn = self._connect()
            try:
                cur = conn.cursor()
                for p, r, spk in pairs:
                    cur.execute(
                        "INSERT OR IGNORE INTO style_pairs(prompt, reply, source, speaker) VALUES (?, ?, 'user', ?)",
                        (p, r, spk[:32]),
                    )
                    if cur.rowcount > 0:
                        inserted += 1
                conn.commit()
            finally:
                conn.close()
            self._cache_dirty = True

        status = self.get_status()
        return {
            "ok": True,
            "parsed": len(pairs),
            "inserted": inserted,
            "skipped_duplicates": max(0, len(pairs) - inserted),
            "user_count": status["user_count"],
            "total_count": status["total_count"],
            "samples": status["samples"],
        }

    def retrieve(self, user_text: str, top_k: int = 6) -> List[Dict[str, str]]:
        """检索与当前语境最贴近的真实人类微信聊天切片（用户导入语料权重 ×2.5）"""
        settings = self.get_settings()
        if not settings.get("enabled", True):
            return []

        with self._lock:
            self._reload_cache_if_needed()
            items = list(self._cache)

        if not items:
            return []

        q_vec = _tokenize_zh(user_text)
        has_user_data = any(it["source"] == "user" for it in items)

        scored: List[Tuple[float, Dict[str, Any]]] = []
        for idx, it in enumerate(items):
            sim_p = _cosine_sim(q_vec, it["p_vec"])
            sim_all = _cosine_sim(q_vec, it["vec"])
            base = sim_p * 0.72 + sim_all * 0.28
            # 若用户已导入自己的微信记录，强烈优先用户真实语料；无命中时也给予微弱基础分保证召回真实风格
            if it["source"] == "user":
                score = (base + 0.06) * 2.5
            else:
                score = (base + 0.02) * (0.45 if has_user_data else 1.0)
            # 轻微打破完全同分，保证覆盖多条样本
            score += (idx % 7) * 0.0005
            scored.append((score, it))

        scored.sort(key=lambda x: x[0], reverse=True)
        picked: List[Dict[str, str]] = []
        seen_replies = set()
        for _, it in scored:
            rep = it["reply"]
            if rep in seen_replies:
                continue
            seen_replies.add(rep)
            picked.append({
                "prompt": it["prompt"],
                "reply": rep,
                "source": it["source"],
            })
            if len(picked) >= top_k:
                break
        return picked

    def format_style_prompt_block(self, user_text: str, top_k: int = 6) -> str:
        """生成给日常闲聊态动态注入的“真人微信交流样本”上下文块"""
        pairs = self.retrieve(user_text, top_k=top_k)
        if not pairs:
            return ""
        lines = []
        for it in pairs:
            lines.append(f"对方：{it['prompt']}\n真人接话：{it['reply']}")
        return (
            "下面是从真实人类微信聊天里摘出来的几组对话样本。只学里面的说话节奏、短句长度、口语松弛感和收尾方式（不要照抄里面的具体事实，也不要学任何客服转折）：\n"
            + "\n\n".join(lines)
        )
