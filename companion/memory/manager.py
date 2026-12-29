import os
import json
import sqlite3
import datetime
import re
from typing import List, Dict, Any, Optional

class MemoryManager:
    """
    DSH (DeepSeek-Home) 规范级长短期记忆管理系统
    
    吸收 dsh-plugin-memory 与 dsh-remembers 核心理念：
    1. 短期记忆：Sliding Window Buffer (基于 SQLite 记录原始轮次)
    2. 候选记忆池 (Candidate Memory Pool)：后台/总结器提取的待沉淀记忆
    3. 长期活跃记忆 (Long-term Active Memory)：经过重要性加权与确认的结构化事实
    4. 规范化协议：支持导出 [DSH_MEMORY_ACTIVE] 注入块与语义分类标签
    
    重要性评分机制:
    Importance = 0.30 * 明确程度 + 0.25 * 重复频次 + 0.20 * 未来相关性 + 0.15 * 稳定性 + 0.10 * 情感意义
    """

    # 规范分类标签
    CATEGORIES = {
        "PREF": "Preference",    # 用户喜好、口味、艺术偏好、厌恶事物
        "HABIT": "Habit",        # 生活习惯、作息、工作模式
        "EVENT": "Event",        # 重要经历、共同回忆、近期项目
        "PROMISE": "Promise",    # 约定、承诺、待办事项
        "FACT": "Fact",          # 用户个人身份、背景信息
        "PROFILE": "Profile"     # 针对月见八千代的专属称呼或特殊羁绊
    }

    def __init__(self, db_dir: str):
        self.db_dir = db_dir
        os.makedirs(db_dir, exist_ok=True)
        self.db_path = os.path.join(db_dir, "companion_memory.db")
        self._init_db()

    def _get_connection(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            # 1. 短期会话表 (Short-term Conversation / Buffer)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS short_term_dialog (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL,
                    content TEXT NOT NULL,
                    model_channel TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # 2. 候选记忆表 (Candidate Memory Pool - 对应 dsh-remembers 缓冲池)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS candidate_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL,
                    category TEXT DEFAULT 'general',
                    tags TEXT,
                    confidence REAL DEFAULT 0.6,
                    importance REAL DEFAULT 0.5,
                    source TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    status TEXT DEFAULT 'pending' -- pending, approved, rejected
                )
            """)

            # 3. 长期稳定记忆表 (Long-term Active Memory - 对应 dsh-plugin-memory 主库)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS long_term_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL UNIQUE,
                    category TEXT NOT NULL,
                    tags TEXT,
                    importance REAL DEFAULT 0.7,
                    mention_count INTEGER DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # 自动迁移检测与平滑升级 (对已有旧数据库加列)
            cursor.execute("PRAGMA table_info(long_term_memory)")
            existing_cols = [row["name"] for row in cursor.fetchall()]
            if "mention_count" not in existing_cols:
                cursor.execute("ALTER TABLE long_term_memory ADD COLUMN mention_count INTEGER DEFAULT 1")

            conn.commit()

    # --- 短期记忆操作 ---
    def add_dialog_turn(self, role: str, content: str, model_channel: str = ""):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO short_term_dialog (role, content, model_channel) VALUES (?, ?, ?)",
                (role, content, model_channel)
            )
            conn.commit()

    def get_recent_dialog(self, limit: int = 10) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, role, content, model_channel, created_at FROM short_term_dialog ORDER BY id DESC LIMIT ?",
                (limit,)
            )
            rows = cursor.fetchall()
            # 按时间由先到后排列返回
            results = [dict(row) for row in rows]
            results.reverse()
            return results

    def clear_short_term(self):
        with self._get_connection() as conn:
            conn.cursor().execute("DELETE FROM short_term_dialog")
            conn.commit()

    # --- 候选记忆操作 ---
    def add_candidate_memory(self, content: str, category: str = "general", tags: str = "", 
                             confidence: float = 0.6, importance: float = 0.5, source: str = "dialog"):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO candidate_memory (content, category, tags, confidence, importance, source)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (content, category, tags, confidence, importance, source))
            conn.commit()

    def get_candidate_memories(self, status: str = "pending") -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM candidate_memory WHERE status = ? ORDER BY id DESC", (status,))
            return [dict(row) for row in cursor.fetchall()]

    def approve_candidate(self, candidate_id: int):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM candidate_memory WHERE id = ?", (candidate_id,))
            row = cursor.fetchone()
            if row:
                # 写入长期记忆
                cursor.execute("""
                    INSERT INTO long_term_memory (content, category, tags, importance)
                    VALUES (?, ?, ?, ?)
                """, (row["content"], row["category"], row["tags"], row["importance"]))
                # 更新候选状态
                cursor.execute("UPDATE candidate_memory SET status = 'approved' WHERE id = ?", (candidate_id,))
                conn.commit()

    def reject_candidate(self, candidate_id: int):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("UPDATE candidate_memory SET status = 'rejected' WHERE id = ?", (candidate_id,))
            conn.commit()

    # --- 长期记忆操作 (对标 dsh-plugin-memory) ---
    def add_long_term_memory(self, content: str, category: str = "Preference", tags: str = "", importance: float = 0.8) -> bool:
        """添加或强化长期记忆（自动去重与频次自增）"""
        content = content.strip()
        if not content:
            return False

        with self._get_connection() as conn:
            cursor = conn.cursor()
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            # 检查是否已存在相同或高度相似的事实
            cursor.execute("SELECT id, importance, mention_count FROM long_term_memory WHERE content = ?", (content,))
            row = cursor.fetchone()
            if row:
                # 强化记忆权重与频次
                new_importance = min(1.0, float(row["importance"]) + 0.05)
                new_count = int(row["mention_count"] or 1) + 1
                cursor.execute("""
                    UPDATE long_term_memory 
                    SET importance = ?, mention_count = ?, updated_at = ?
                    WHERE id = ?
                """, (new_importance, new_count, now, row["id"]))
            else:
                cursor.execute("""
                    INSERT INTO long_term_memory (content, category, tags, importance, mention_count, created_at, updated_at)
                    VALUES (?, ?, ?, ?, 1, ?, ?)
                """, (content, category, tags, importance, now, now))
            conn.commit()
            return True

    def get_all_long_term(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM long_term_memory ORDER BY importance DESC, id DESC")
            return [dict(row) for row in cursor.fetchall()]

    def delete_long_term(self, memory_id: int):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("DELETE FROM long_term_memory WHERE id = ?", (memory_id,))
            conn.commit()

    def update_long_term(self, memory_id: int, content: str, category: str, tags: str, importance: float):
        with self._get_connection() as conn:
            cursor = conn.cursor()
            now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cursor.execute("""
                UPDATE long_term_memory
                SET content = ?, category = ?, tags = ?, importance = ?, updated_at = ?
                WHERE id = ?
            """, (content, category, tags, importance, now, memory_id))
            conn.commit()

    def query_relevant_memories(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        """
        检索与当前 query 最相关的长期记忆（Hybrid Scoring）
        综合考虑：
        1. 关键词语义重叠 (Word Overlap)
        2. 基础重要性评分 (Importance: 0.0 ~ 1.0)
        3. 重复提及频次加权 (Mention Count)
        """
        all_mems = self.get_all_long_term()
        if not all_mems:
            return []

        # 中英文轻量级分词（支持按词、字符双重匹配）
        raw_words = re.findall(r'[\u4e00-\u9fa5]{1,2}|[a-zA-Z0-9]+', query.lower())
        query_tokens = set([w for w in raw_words if len(w) > 0])

        scored = []
        for mem in all_mems:
            text = f"{mem['content']} {mem.get('tags', '')} {mem.get('category', '')}".lower()
            
            # 计算重合命中
            overlap_count = 0
            for token in query_tokens:
                if token in text:
                    overlap_count += 1
            
            # 基础相关度
            relevance = (overlap_count / (len(query_tokens) + 1)) if query_tokens else 0.1
            
            # 综合得分 = 相关度 (0.55) + 重要性 (0.35) + 频次加成 (0.10)
            importance = float(mem.get("importance", 0.7))
            mention_bonus = min(0.2, (mem.get("mention_count", 1) - 1) * 0.05)
            
            total_score = (relevance * 0.55) + (importance * 0.35) + mention_bonus
            scored.append((total_score, mem))

        # 按总得分降序排列
        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:limit]]

    def format_dsh_memory_block(self, memories: List[Dict[str, Any]]) -> str:
        """
        按照 DSH (DeepSeek-Home / dsh-plugin-memory) 规范组装注入块
        格式：
        [DSH_MEMORY_ACTIVE]
        - <CATEGORY> 记忆内容 (重要度: 0.85)
        [/DSH_MEMORY_ACTIVE]
        """
        if not memories:
            return ""

        lines = ["[DSH_MEMORY_ACTIVE]"]
        for m in memories:
            cat = str(m.get("category", "FACT")).upper()
            content = m.get("content", "").strip()
            importance = float(m.get("importance", 0.7))
            lines.append(f"- <{cat}> {content} (重要度: {importance:.2f})")
        lines.append("[/DSH_MEMORY_ACTIVE]")
        return "\n".join(lines)
