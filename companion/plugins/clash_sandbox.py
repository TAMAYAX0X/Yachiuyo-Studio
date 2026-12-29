# -*- coding: utf-8 -*-
"""
Yachiyo Clash Sandbox (八千代专属内嵌 Mihomo 物理隔离代理管理器)
--------------------------------------------------------------------
核心隔离原则（100% 不影响本机任何其他应用）：
1. 独立私有目录 D:\huoban\runtime\clash\ 运行 yachiyo_mihomo.exe
2. 强制锁定专属环回端口：
   - 混合代理端口 (HTTP + SOCKS5): 127.0.0.1:17899
   - 内部控制 API 端口:            127.0.0.1:19099
3. 强制关闭 TUN 虚拟网卡 (tun.enable = False) 与局域网共享 (allow-lan = False)
4. 绝不写入/修改 Windows 系统代理注册表
5. 仅向八千代内部需要外网代理的模块提供代理地址，国内直连与本地服务不受影响
"""
import os
import re
import json
import time
import base64
import socket
import subprocess
import urllib.request
import urllib.parse
from typing import Dict, Any, List, Optional, Tuple

import yaml

CREATE_NO_WINDOW = 0x08000000
_DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SANDBOX_DIR = os.path.join(BASE_DIR, "runtime", "clash")
KERNEL_EXE = os.path.join(SANDBOX_DIR, "yachiyo_mihomo.exe")
CONFIG_YAML = os.path.join(SANDBOX_DIR, "yachiyo_clash_config.yaml")
STATE_JSON = os.path.join(SANDBOX_DIR, "state.json")
LOG_FILE = os.path.join(SANDBOX_DIR, "mihomo_sandbox.log")

MIXED_PORT = 17899
API_PORT = 19099
MIXED_PROXY_URL = f"http://127.0.0.1:{MIXED_PORT}"
API_BASE = f"http://127.0.0.1:{API_PORT}"


class YachiyoClashSandbox:
    def __init__(self):
        os.makedirs(SANDBOX_DIR, exist_ok=True)
        self._proc: Optional[subprocess.Popen] = None
        self.state = self._load_state()

    # ------------------------------------------------------------------
    # 状态持久化
    # ------------------------------------------------------------------
    def _load_state(self) -> Dict[str, Any]:
        default = {
            "enabled": False,
            "auto_start": True,
            "sub_url": "",
            "mode": "rule",
            "last_updated": "",
            "proxy_count": 0,
            "group_count": 0,
            "selected_group": "",
            "selected_node": "",
        }
        if os.path.exists(STATE_JSON):
            try:
                with open(STATE_JSON, "r", encoding="utf-8") as f:
                    data = json.load(f)
                default.update(data)
            except Exception:
                pass
        return default

    def _save_state(self):
        try:
            os.makedirs(SANDBOX_DIR, exist_ok=True)
            tmp = STATE_JSON + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.state, f, ensure_ascii=False, indent=2)
            os.replace(tmp, STATE_JSON)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # 端口探测与进程隔离控制
    # ------------------------------------------------------------------
    @staticmethod
    def _is_port_open(port: int) -> bool:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.4):
                return True
        except Exception:
            return False

    def is_running(self) -> bool:
        return self._is_port_open(API_PORT) and self._is_port_open(MIXED_PORT)

    def get_active_proxy_url(self) -> Optional[str]:
        """若内嵌 Clash 沙盒正在运行，返回专属隔离代理地址，否则返回 None"""
        if self.is_running():
            return MIXED_PROXY_URL
        return None

    def _kill_sandbox_processes(self):
        """仅清理八千代私有沙盒进程与专属端口，绝不触碰本机任何其他 Clash 客户端"""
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
                if (f":{MIXED_PORT} " in line or f":{API_PORT} " in line) and "LISTENING" in line:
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

    def _api_request(self, method: str, path: str, payload: Optional[dict] = None, timeout: float = 5.0) -> Tuple[int, Any]:
        url = f"{API_BASE}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with _DIRECT_OPENER.open(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="ignore")
                try:
                    return resp.status, json.loads(raw) if raw else {}
                except Exception:
                    return resp.status, raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="ignore") if hasattr(e, "read") else str(e)
            return e.code, raw
        except Exception as e:
            return 0, str(e)

    # ------------------------------------------------------------------
    # 订阅拉取与强制安全净化（死锁隔离端口、关闭 TUN、防影响宿主）
    # ------------------------------------------------------------------
    def _download_subscription(self, sub_url: str) -> str:
        """拉取 Clash 订阅 YAML，优先直连，失败时可尝试系统现有代理作为兜底"""
        sub_url = sub_url.strip()
        if not sub_url.lower().startswith(("http://", "https://")):
            raise ValueError("订阅链接必须以 http:// 或 https:// 开头")

        headers = {
            "User-Agent": "clash-verge/v2.0.0 mihomo/1.19",
            "Accept": "*/*",
        }

        last_err = None
        # 先直连，再允许走环境默认代理（防止部分机场订阅域名需要代理才能拉取）
        openers = [_DIRECT_OPENER, urllib.request.build_opener()]
        for op in openers:
            try:
                req = urllib.request.Request(sub_url, headers=headers)
                with op.open(req, timeout=20) as r:
                    raw_bytes = r.read(15 * 1024 * 1024)  # 上限 15MB 防恶意大文件
                text = raw_bytes.decode("utf-8", errors="replace").strip()
                if text:
                    return text
            except Exception as e:
                last_err = e
        raise RuntimeError(f"订阅拉取失败: {last_err}")

    def sanitize_and_save_yaml(self, raw_text: str) -> Dict[str, Any]:
        """解析并强制净化 Clash 配置：绑定隔离端口、关闭 TUN、关闭 LAN、绝不干扰本机应用"""
        text = (raw_text or "").strip()
        if not text:
            raise ValueError("配置内容为空")

        doc = None
        try:
            doc = yaml.safe_load(text)
        except Exception:
            doc = None

        # 如果不是直接的 YAML dict，尝试 Base64 解码（部分订阅返回 Base64 包装的 Clash YAML）
        if not isinstance(doc, dict):
            try:
                padded = text + "=" * ((4 - len(text) % 4) % 4)
                decoded = base64.b64decode(padded).decode("utf-8", errors="replace")
                maybe = yaml.safe_load(decoded)
                if isinstance(maybe, dict):
                    doc = maybe
            except Exception:
                pass

        if not isinstance(doc, dict):
            raise ValueError(
                "该链接返回的不是有效的 Clash/Mihomo YAML 配置（可能是纯 v2ray 节点列表，请在机场面板复制「Clash 订阅链接」）。"
            )

        proxies = doc.get("proxies") or []
        providers = doc.get("proxy-providers") or {}
        if not proxies and not providers:
            raise ValueError("配置中未发现任何 proxies 节点或 proxy-providers，请检查订阅链接是否有效。")

        # 强制移除可能引发端口冲突的旧端口项
        for k in ("port", "socks-port", "redir-port", "tproxy-port", "mixed-port", "external-ui"):
            doc.pop(k, None)

        # 强制锁定八千代私有隔离参数
        doc["mixed-port"] = MIXED_PORT
        doc["bind-address"] = "127.0.0.1"
        doc["allow-lan"] = False
        doc["mode"] = self.state.get("mode", "rule") or "rule"
        doc["log-level"] = "warning"
        doc["ipv6"] = False
        doc["external-controller"] = f"127.0.0.1:{API_PORT}"
        doc["secret"] = ""
        # 死锁关闭 TUN 虚拟网卡，绝对不接管宿主机流量
        doc["tun"] = {"enable": False}
        # 保留或安全化 DNS（不监听 53 端口，避免占用系统 DNS）
        if isinstance(doc.get("dns"), dict):
            doc["dns"].pop("listen", None)

        os.makedirs(SANDBOX_DIR, exist_ok=True)
        tmp_cfg = CONFIG_YAML + ".tmp"
        with open(tmp_cfg, "w", encoding="utf-8") as f:
            yaml.safe_dump(doc, f, allow_unicode=True, sort_keys=False)
        os.replace(tmp_cfg, CONFIG_YAML)

        groups = doc.get("proxy-groups") or []
        return {
            "proxy_count": len(proxies) if isinstance(proxies, list) else 0,
            "provider_count": len(providers) if isinstance(providers, dict) else 0,
            "group_count": len(groups) if isinstance(groups, list) else 0,
        }

    def import_subscription_url(self, sub_url: str, auto_start: bool = True) -> Dict[str, Any]:
        """导入订阅 URL -> 安全净化落盘 -> 自动启动或热重载沙盒"""
        raw_text = self._download_subscription(sub_url)
        info = self.sanitize_and_save_yaml(raw_text)
        self.state["sub_url"] = sub_url.strip()
        self.state["last_updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.state["proxy_count"] = info["proxy_count"]
        self.state["group_count"] = info["group_count"]
        self._save_state()

        if auto_start:
            start_res = self.start(force_restart=True)
            if not start_res.get("ok"):
                return {"ok": False, "error": f"配置已导入但内核启动失败: {start_res.get('error')}", **info}

        return {
            "ok": True,
            "message": f"订阅导入成功（{info['proxy_count']} 个节点 / {info['group_count']} 个策略组），已在隔离端口 {MIXED_PORT} 就绪！",
            **info,
            "status": self.get_status(),
        }

    def import_raw_yaml(self, yaml_text: str, auto_start: bool = True) -> Dict[str, Any]:
        """支持直接粘贴本地 Clash YAML 配置文本导入"""
        info = self.sanitize_and_save_yaml(yaml_text)
        self.state["last_updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.state["proxy_count"] = info["proxy_count"]
        self.state["group_count"] = info["group_count"]
        self._save_state()
        if auto_start:
            start_res = self.start(force_restart=True)
            if not start_res.get("ok"):
                return {"ok": False, "error": f"配置已保存但启动失败: {start_res.get('error')}", **info}
        return {
            "ok": True,
            "message": f"YAML 配置导入成功（{info['proxy_count']} 个节点），隔离代理已就绪！",
            **info,
            "status": self.get_status(),
        }

    # ------------------------------------------------------------------
    # 启动 / 停止 / 自启
    # ------------------------------------------------------------------
    def start(self, force_restart: bool = False) -> Dict[str, Any]:
        if not os.path.exists(KERNEL_EXE):
            return {"ok": False, "error": f"未找到内核文件: {KERNEL_EXE}"}
        if not os.path.exists(CONFIG_YAML):
            return {"ok": False, "error": "尚未导入 Clash 订阅链接或 YAML 配置"}

        if self.is_running() and not force_restart:
            self.state["enabled"] = True
            self._save_state()
            return {"ok": True, "already_running": True, "proxy_url": MIXED_PROXY_URL}

        if force_restart or self._is_port_open(MIXED_PORT) or self._is_port_open(API_PORT):
            self._kill_sandbox_processes()
            time.sleep(0.4)

        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE

        cmd = [KERNEL_EXE, "-d", SANDBOX_DIR, "-f", CONFIG_YAML]
        # 清空过长日志，保留干净运行记录
        with open(LOG_FILE, "w", encoding="utf-8", errors="ignore") as lf:
            self._proc = subprocess.Popen(
                cmd,
                cwd=SANDBOX_DIR,
                creationflags=CREATE_NO_WINDOW,
                startupinfo=startupinfo,
                stdout=lf,
                stderr=subprocess.STDOUT,
            )

        # 等待沙盒控制端口与代理端口就绪（最长 8 秒）
        for _ in range(32):
            if self._proc.poll() is not None:
                err_tail = ""
                try:
                    with open(LOG_FILE, "r", encoding="utf-8", errors="ignore") as rf:
                        err_tail = rf.read()[-400:].strip()
                except Exception:
                    pass
                return {"ok": False, "error": f"Mihomo 内核异常退出: {err_tail or '请检查订阅 YAML 格式'}"}
            if self.is_running():
                self.state["enabled"] = True
                self._save_state()
                # 如果之前记忆过用户选的节点，静默恢复
                if self.state.get("selected_group") and self.state.get("selected_node"):
                    self.select_node(self.state["selected_group"], self.state["selected_node"])
                return {"ok": True, "proxy_url": MIXED_PROXY_URL, "api_port": API_PORT}
            time.sleep(0.25)

        return {"ok": False, "error": "Mihomo 内核启动超时，请查看日志"}

    def stop(self) -> Dict[str, Any]:
        self._kill_sandbox_processes()
        self.state["enabled"] = False
        self._save_state()
        return {"ok": True, "running": False}

    def auto_start_if_configured(self):
        """网关启动时，若用户曾启用并开启了随八千代自动启动，则静默拉起隔离沙盒"""
        if self.state.get("enabled") and self.state.get("auto_start") and os.path.exists(CONFIG_YAML):
            try:
                self.start(force_restart=False)
            except Exception:
                pass

    def set_auto_start(self, auto_start: bool) -> Dict[str, Any]:
        self.state["auto_start"] = bool(auto_start)
        self._save_state()
        return {"ok": True, "auto_start": self.state["auto_start"]}

    # ------------------------------------------------------------------
    # 节点查询、切换、测速与模式切换
    # ------------------------------------------------------------------
    def get_status(self) -> Dict[str, Any]:
        running = self.is_running()
        version = ""
        mode = self.state.get("mode", "rule")
        if running:
            code, ver = self._api_request("GET", "/version", timeout=2.0)
            if code == 200 and isinstance(ver, dict):
                version = ver.get("version", "")
            code2, cfg = self._api_request("GET", "/configs", timeout=2.0)
            if code2 == 200 and isinstance(cfg, dict):
                mode = cfg.get("mode", mode)

        return {
            "ok": True,
            "kernel_installed": os.path.exists(KERNEL_EXE),
            "has_config": os.path.exists(CONFIG_YAML),
            "running": running,
            "enabled": bool(self.state.get("enabled", False)),
            "auto_start": bool(self.state.get("auto_start", True)),
            "mixed_port": MIXED_PORT,
            "api_port": API_PORT,
            "proxy_url": MIXED_PROXY_URL,
            "version": version,
            "mode": mode,
            "sub_url": self.state.get("sub_url", ""),
            "last_updated": self.state.get("last_updated", ""),
            "proxy_count": self.state.get("proxy_count", 0),
            "group_count": self.state.get("group_count", 0),
            "selected_group": self.state.get("selected_group", ""),
            "selected_node": self.state.get("selected_node", ""),
        }

    def set_mode(self, mode: str) -> Dict[str, Any]:
        mode = (mode or "rule").lower()
        if mode not in ("rule", "global", "direct"):
            return {"ok": False, "error": "模式仅支持 rule / global / direct"}
        self.state["mode"] = mode
        self._save_state()
        if self.is_running():
            code, resp = self._api_request("PATCH", "/configs", {"mode": mode}, timeout=3.0)
            if code not in (200, 204):
                return {"ok": False, "error": f"切换模式失败: {resp}"}
        return {"ok": True, "mode": mode}

    def get_proxies(self) -> Dict[str, Any]:
        """获取所有可切换的策略组及各节点最新延迟"""
        if not self.is_running():
            return {"ok": False, "running": False, "groups": []}
        code, data = self._api_request("GET", "/proxies", timeout=3.0)
        if code != 200 or not isinstance(data, dict):
            return {"ok": False, "running": True, "groups": [], "error": str(data)}

        all_proxies = data.get("proxies") or {}
        groups = []
        for gname, ginfo in all_proxies.items():
            if not isinstance(ginfo, dict):
                continue
            gtype = ginfo.get("type", "")
            if gtype in ("Selector", "URLTest", "Fallback", "LoadBalance") and gname != "GLOBAL":
                nodes = []
                for n in (ginfo.get("all") or []):
                    ninfo = all_proxies.get(n) or {}
                    hist = ninfo.get("history") or []
                    delay = hist[-1].get("delay", 0) if hist else 0
                    nodes.append({
                        "name": n,
                        "type": ninfo.get("type", ""),
                        "delay": delay,
                    })
                groups.append({
                    "name": gname,
                    "type": gtype,
                    "now": ginfo.get("now", ""),
                    "selectable": gtype == "Selector",
                    "nodes": nodes,
                })

        # 把 Selector 主选组排在前面
        groups.sort(key=lambda g: (0 if g["selectable"] else 1, g["name"]))
        return {"ok": True, "running": True, "groups": groups}

    def select_node(self, group: str, node: str) -> Dict[str, Any]:
        if not self.is_running():
            return {"ok": False, "error": "内嵌代理未启动"}
        enc_g = urllib.parse.quote(group, safe="")
        code, resp = self._api_request("PUT", f"/proxies/{enc_g}", {"name": node}, timeout=4.0)
        if code in (200, 204):
            self.state["selected_group"] = group
            self.state["selected_node"] = node
            self._save_state()
            return {"ok": True, "group": group, "node": node}
        return {"ok": False, "error": f"切换节点失败 ({code}): {resp}"}

    def test_node_delay(self, node: str, test_url: str = "http://www.gstatic.com/generate_204", timeout_ms: int = 4500) -> Dict[str, Any]:
        if not self.is_running():
            return {"ok": False, "delay": 0, "error": "内嵌代理未启动"}
        enc_n = urllib.parse.quote(node, safe="")
        q = urllib.parse.urlencode({"url": test_url, "timeout": timeout_ms})
        code, resp = self._api_request("GET", f"/proxies/{enc_n}/delay?{q}", timeout=timeout_ms / 1000.0 + 2.0)
        if code == 200 and isinstance(resp, dict):
            return {"ok": True, "node": node, "delay": int(resp.get("delay", 0))}
        return {"ok": False, "node": node, "delay": 0, "error": str(resp)}

    def test_group_delays(self, group: str, test_url: str = "http://www.gstatic.com/generate_204", timeout_ms: int = 4500) -> Dict[str, Any]:
        """利用 Mihomo 原生组并发测速接口一键测全组延迟"""
        if not self.is_running():
            return {"ok": False, "delays": {}, "error": "内嵌代理未启动"}
        enc_g = urllib.parse.quote(group, safe="")
        q = urllib.parse.urlencode({"url": test_url, "timeout": timeout_ms})
        code, resp = self._api_request("GET", f"/group/{enc_g}/delay?{q}", timeout=timeout_ms / 1000.0 + 4.0)
        if code == 200 and isinstance(resp, dict):
            return {"ok": True, "group": group, "delays": resp}
        return {"ok": False, "group": group, "delays": {}, "error": str(resp)}


clash_sandbox = YachiyoClashSandbox()
