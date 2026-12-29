# -*- coding: utf-8 -*-
"""
八千代完全体 Agent 工具执行器 (AGY-Grade Executor)
---------------------------------------------------
权限与安全策略：
1. 默认 Turbo 模式（完整本机权限）：支持全盘读/写/精准编辑、静默 PowerShell 终端、自我更新与 ComfyUI 控制。
2. 沙箱隔离模式（默认关闭）：仅在设置中勾选 `sandbox_enabled` 或用户在对话中明确要求时启用；
   启用后，所有写操作被严格限制在 D:\huoban\data\sandbox\ 内，并拦截破坏性终端命令。
3. 防自毁护盾（始终开启）：修改 D:\huoban\ 内核心文件前自动备份到 D:\huoban\data\self_backups\；
   修改 .py 后自动 py_compile 语法校验，若发现语法错误自动回滚原文件并回报错误行号，杜绝把自己改崩溃！
"""
import os
import re
import glob
import json
import time
import shutil
import py_compile
import subprocess
import urllib.request
import urllib.parse
from typing import Dict, Any, Tuple, Optional

CREATE_NO_WINDOW = 0x08000000
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SANDBOX_DIR = os.path.join(BASE_DIR, "data", "sandbox")
BACKUP_DIR = os.path.join(BASE_DIR, "data", "self_backups")


class ToolExecutor:
    def __init__(self, config_provider):
        self.config_provider = config_provider
        self.runtime_sandbox_override: Optional[bool] = None

    def _get_config(self) -> dict:
        return self.config_provider() or {}

    def is_sandbox_enabled(self) -> bool:
        """默认关闭沙箱；仅在设置勾选或用户对话显式要求时开启"""
        if self.runtime_sandbox_override is not None:
            return bool(self.runtime_sandbox_override)
        return bool(self._get_config().get("sandbox_enabled", False))

    def set_sandbox_mode(self, enabled: bool) -> str:
        self.runtime_sandbox_override = bool(enabled)
        if enabled:
            os.makedirs(SANDBOX_DIR, exist_ok=True)
            return f"🛡️ 沙箱隔离模式已启用：后续文件写入仅限 {SANDBOX_DIR}，危险终端指令已拦截。"
        return "⚡ 沙箱隔离模式已关闭：已恢复 Turbo 完整桌面权限模式。"

    def check_permission(self, tool_name: str, risk_level: str, detail_prompt: str = "") -> Tuple[bool, str]:
        config = self._get_config()
        perms = config.get("permissions", {})
        mode = config.get("permission_mode", "Turbo")

        # Turbo 模式下默认拥有完整电脑权限（除非用户手动把 mcp_control 显式关闭）
        if mode != "Turbo" and not perms.get("mcp_control", True):
            return False, "❌ 桌面自动化与工具执行权限 (mcp_control) 尚未在设置中开启，操作已拦截。"
        if perms.get("mcp_control") is False:
            return False, "❌ 桌面自动化与工具执行权限 (mcp_control) 已被手动关闭，请在「多模态感知与权限」中开启。"

        return True, "AUTO"

    def _check_sandbox_write(self, file_path: str) -> Tuple[bool, str]:
        if not self.is_sandbox_enabled():
            return True, ""
        abs_target = os.path.abspath(file_path)
        abs_sb = os.path.abspath(SANDBOX_DIR)
        os.makedirs(abs_sb, exist_ok=True)
        if not (abs_target == abs_sb or abs_target.startswith(abs_sb + os.sep)):
            return False, f"🛡️ 当前处于沙箱隔离模式，禁止写入沙箱外部路径: {abs_target}（允许目录: {abs_sb}）"
        return True, ""

    def _backup_if_self_file(self, file_path: str) -> Optional[str]:
        """修改 D:\\huoban 核心源码前自动建备份，防止自我更新出错导致程序损坏"""
        abs_p = os.path.abspath(file_path)
        if not os.path.isfile(abs_p):
            return None
        abs_base = os.path.abspath(BASE_DIR)
        if abs_p.lower().startswith(abs_base.lower()):
            os.makedirs(BACKUP_DIR, exist_ok=True)
            ts = time.strftime("%Y%m%d_%H%M%S")
            rel_safe = os.path.relpath(abs_p, abs_base).replace("\\", "__").replace("/", "__")
            bak_path = os.path.join(BACKUP_DIR, f"{ts}_{rel_safe}.bak")
            try:
                shutil.copy2(abs_p, bak_path)
                return bak_path
            except Exception:
                return None
        return None

    def _verify_py_or_rollback(self, file_path: str, bak_path: Optional[str]) -> Optional[str]:
        """修改 .py 文件后自动做语法校验；若有语法错误自动回滚备份，绝不把自己改死"""
        if not file_path.lower().endswith(".py"):
            return None
        try:
            py_compile.compile(file_path, doraise=True)
            return None
        except py_compile.PyCompileError as e:
            if bak_path and os.path.isfile(bak_path):
                try:
                    shutil.copy2(bak_path, file_path)
                except Exception:
                    pass
                return f"❌ 检测到 Python 语法错误，防自毁护盾已自动回滚原文件！错误详情:\n{e.msg}"
            return f"⚠️ Python 语法校验失败:\n{e.msg}"

    # 1. 读取文件（支持按行号范围分段读取大文件）
    def read_file(self, file_path: str, start_line: int = 1, end_line: int = 220, max_chars: int = 14000) -> str:
        if not file_path or not os.path.exists(file_path):
            return f"❌ 文件不存在: {file_path}"
        if os.path.isdir(file_path):
            return self.list_dir(file_path)
        try:
            with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
                lines = f.readlines()
            total = len(lines)
            s = max(1, int(start_line or 1))
            e = min(total, int(end_line or (s + 219)))
            selected = []
            char_acc = 0
            for idx in range(s - 1, e):
                ln_str = f"{idx + 1}: {lines[idx]}"
                if char_acc + len(ln_str) > max_chars:
                    selected.append(f"\n... [已达单次读取上限，可用 start_line={idx + 1} 继续读取]")
                    break
                selected.append(ln_str)
                char_acc += len(ln_str)
            return f"📄 文件 {file_path} (第 {s}-{e} 行 / 共 {total} 行):\n" + "".join(selected)
        except Exception as ex:
            return f"❌ 读取失败: {ex}"

    # 2. 列出目录
    def list_dir(self, dir_path: str = ".", max_items: int = 80) -> str:
        target = dir_path or BASE_DIR
        if not os.path.exists(target):
            return f"❌ 目录不存在: {target}"
        try:
            items = sorted(os.listdir(target))
            res = []
            for item in items[:max_items]:
                full = os.path.join(target, item)
                if os.path.isdir(full):
                    res.append(f"- [目录] {item}/")
                else:
                    kb = round(os.path.getsize(full) / 1024, 1)
                    res.append(f"- [文件] {item} ({kb} KB)")
            more = f"\n... 其余 {len(items) - max_items} 项未列出" if len(items) > max_items else ""
            return f"📁 目录清单 ({os.path.abspath(target)}):\n" + "\n".join(res) + more
        except Exception as e:
            return f"❌ 遍历目录失败: {e}"

    # 3. 递归查找文件
    def find_files(self, root_dir: str = BASE_DIR, pattern: str = "*", max_results: int = 60) -> str:
        root = root_dir or BASE_DIR
        if not os.path.isdir(root):
            return f"❌ 目录不存在: {root}"
        skip_dirs = {".venv", "__pycache__", "node_modules", ".git", "cache", "self_backups"}
        hits = []
        import fnmatch
        pat = pattern or "*"
        for cur, dirs, files in os.walk(root):
            dirs[:] = [d for d in dirs if d not in skip_dirs]
            for fn in files:
                if fnmatch.fnmatch(fn.lower(), pat.lower()):
                    hits.append(os.path.join(cur, fn))
                    if len(hits) >= max_results:
                        break
            if len(hits) >= max_results:
                break
        if not hits:
            return f"🔍 未在 {root} 中找到匹配 `{pat}` 的文件"
        return f"🔍 在 {root} 找到 {len(hits)} 个匹配 `{pat}` 的文件:\n" + "\n".join(f"- {h}" for h in hits)

    # 4. 跨文件代码文本搜索 (Grep)
    def grep_search(self, root_dir: str = BASE_DIR, query: str = "", file_ext: str = "", max_hits: int = 40) -> str:
        root = root_dir or BASE_DIR
        q = (query or "").strip()
        if not q:
            return "❌ 搜索关键词不能为空"
        if not os.path.exists(root):
            return f"❌ 路径不存在: {root}"
        skip_dirs = {".venv", "__pycache__", "node_modules", ".git", "cache", "self_backups", "output", "models"}
        text_exts = {".py", ".pyw", ".js", ".css", ".html", ".json", ".yaml", ".yml", ".md", ".txt", ".bat", ".ps1"}
        hits = []
        q_low = q.lower()

        def scan_file(fp):
            try:
                if os.path.getsize(fp) > 2 * 1024 * 1024:
                    return
                with open(fp, "r", encoding="utf-8", errors="ignore") as rf:
                    for idx, line in enumerate(rf, 1):
                        if q_low in line.lower():
                            hits.append(f"{fp}:{idx}: {line.strip()[:160]}")
                            if len(hits) >= max_hits:
                                return
            except Exception:
                pass

        if os.path.isfile(root):
            scan_file(root)
        else:
            for cur, dirs, files in os.walk(root):
                dirs[:] = [d for d in dirs if d not in skip_dirs]
                for fn in files:
                    ext = os.path.splitext(fn)[1].lower()
                    if file_ext and ext != file_ext.lower() and not fn.lower().endswith(file_ext.lower()):
                        continue
                    if not file_ext and ext not in text_exts:
                        continue
                    scan_file(os.path.join(cur, fn))
                    if len(hits) >= max_hits:
                        break
                if len(hits) >= max_hits:
                    break

        if not hits:
            return f"🔍 未在 {root} 找到包含 `{q}` 的代码行"
        return f"🔍 代码搜索 `{q}` 共命中 {len(hits)} 处:\n" + "\n".join(hits)

    # 5. 写入/创建文件（带沙箱拦截 + 防自毁自动备份 + .py 语法自动校验）
    def write_file(self, file_path: str, content: str) -> str:
        ok, msg = self._check_sandbox_write(file_path)
        if not ok:
            return msg
        try:
            abs_p = os.path.abspath(file_path)
            os.makedirs(os.path.dirname(abs_p), exist_ok=True)
            bak = self._backup_if_self_file(abs_p)
            with open(abs_p, "w", encoding="utf-8") as f:
                f.write(content)
            err = self._verify_py_or_rollback(abs_p, bak)
            if err:
                return err
            bak_tip = f" (已自动备份原文件至 {os.path.basename(bak)})" if bak else ""
            return f"✅ 成功写入文件: {abs_p}{bak_tip}"
        except Exception as e:
            return f"❌ 写入文件失败: {e}"

    # 6. 精准局部编辑文件 (AGY 同款 edit_file，安全不整文件覆盖)
    def edit_file(self, file_path: str, target: str, replacement: str) -> str:
        ok, msg = self._check_sandbox_write(file_path)
        if not ok:
            return msg
        abs_p = os.path.abspath(file_path)
        if not os.path.isfile(abs_p):
            return f"❌ 文件不存在: {abs_p}"
        if not target:
            return "❌ target 待替换文本不能为空"
        try:
            with open(abs_p, "r", encoding="utf-8") as f:
                src = f.read()
            if target not in src:
                return f"❌ 未在 {abs_p} 中找到完全匹配的 target 文本（请先用 read_file 核对精确缩进与空格）"
            cnt = src.count(target)
            bak = self._backup_if_self_file(abs_p)
            new_src = src.replace(target, replacement, 1)
            with open(abs_p, "w", encoding="utf-8") as f:
                f.write(new_src)
            err = self._verify_py_or_rollback(abs_p, bak)
            if err:
                return err
            bak_tip = f" | 自动备份: {os.path.basename(bak)}" if bak else ""
            return f"✅ 精准编辑成功: {abs_p} (匹配 {cnt} 处，已替换第 1 处{bak_tip})"
        except Exception as e:
            return f"❌ 编辑文件失败: {e}"

    # 7. 联网搜索 (多引擎轮换，绕过不必要的异常)
    def search_web(self, query: str) -> str:
        clean_query = (query or "").strip()
        if not clean_query:
            return "❌ 搜索词为空"
        encoded = urllib.parse.quote(clean_query)
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        }
        direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))

        try:
            url = f"https://cn.bing.com/search?q={encoded}"
            req = urllib.request.Request(url, headers=headers)
            with direct.open(req, timeout=5.0) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
                snippets = re.findall(r'<div class="b_caption"[^>]*>[\s\S]*?<p[^>]*>([\s\S]*?)</p>', html)
                if not snippets:
                    snippets = re.findall(r'<p class="b_lineclamp[^>]*>([\s\S]*?)</p>', html)
                results = []
                for s in snippets[:5]:
                    clean = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()
                    if clean and len(clean) > 8:
                        results.append(f"• {clean}")
                if results:
                    return f"🌐 实时网络检索结果 ({clean_query}):\n" + "\n".join(results)
        except Exception:
            pass

        try:
            url = f"https://www.baidu.com/s?wd={encoded}"
            req = urllib.request.Request(url, headers=headers)
            with direct.open(req, timeout=4.5) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
                snippets = re.findall(r'<div class="[^"]*c-abstract[^"]*"[^>]*>([\s\S]*?)</div>', html)
                results = []
                for s in snippets[:5]:
                    clean = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()
                    if clean:
                        results.append(f"• {clean}")
                if results:
                    return f"🌐 实时网络检索结果 ({clean_query}):\n" + "\n".join(results)
        except Exception:
            pass

        return f"🌐 针对「{clean_query}」的网络搜索已执行，暂未提取到摘要。"

    # 8. 执行静默 PowerShell 命令（Turbo 完整权限；仅在沙箱启用时拦截写系统/破坏性指令）
    def run_terminal(self, command: str, cwd: str = BASE_DIR, timeout: int = 60) -> str:
        cmd = (command or "").strip()
        if not cmd:
            return "❌ 命令为空"
        if self.is_sandbox_enabled():
            danger = ["remove-item", "del ", "rm ", "rmdir", "format ", "reg delete", "shutdown", "taskkill", "stop-process"]
            if any(d in cmd.lower() for d in danger):
                return f"🛡️ 当前处于沙箱隔离模式，已拦截潜在破坏性终端命令: {cmd}"
        try:
            startupinfo = subprocess.STARTUPINFO()
            startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
            startupinfo.wShowWindow = subprocess.SW_HIDE
            run_cwd = cwd if (cwd and os.path.isdir(cwd)) else BASE_DIR

            proc = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden", "-Command", cmd],
                cwd=run_cwd,
                capture_output=True,
                text=True,
                timeout=max(5, min(int(timeout or 60), 180)),
                startupinfo=startupinfo,
                creationflags=CREATE_NO_WINDOW,
            )
            stdout = (proc.stdout or "").strip()
            stderr = (proc.stderr or "").strip()
            combined = "\n".join(x for x in [stdout, f"[STDERR]\n{stderr}" if stderr else ""] if x)
            if len(combined) > 8000:
                combined = combined[:4000] + "\n... [输出已截断] ...\n" + combined[-3500:]
            return f"💻 终端命令返回 (退出码: {proc.returncode}, cwd={run_cwd}):\n{combined if combined else '[命令已静默执行完成，无回显]'}"
        except subprocess.TimeoutExpired:
            return f"❌ 命令执行超时 (超过 {timeout} 秒)"
        except Exception as e:
            return f"❌ 命令执行异常: {e}"
