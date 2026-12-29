from typing import List, Dict, Any, Optional, Tuple
from companion.routing.backends import BaseChatBackend, GeminiBackend, DeepSeekBackend

class ModelRouter:
    """
    智能在线模型路由器 (Triple-tier 聚焦在线阶段)
    - Tier 1: Gemini API (国外/通过代理可用)
    - Tier 2: DeepSeek API (国内直连可用)
    """
    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.backends: Dict[str, BaseChatBackend] = {}
        self._setup_backends()

    def _setup_backends(self):
        apis = self.config.get("apis", [])
        proxy = self.config.get("http_proxy") if self.config.get("inject_env", False) else None
        
        for api in apis:
            name = api.get("name", "").strip()
            url = api.get("url", "").strip()
            key = api.get("key", "").strip()
            model = api.get("model", "").strip()
            
            if not name:
                continue

            if "gemini" in name.lower() or "googleapis" in url.lower():
                self.backends[name] = GeminiBackend(name, url, key, model=model or "gemini-3.5-flash", proxy=proxy)
            else:
                # 默认当作 OpenAI / DeepSeek 兼容接口
                self.backends[name] = DeepSeekBackend(name, url, key, model=model or "deepseek-chat")

    def ping_backend(self, name: str) -> Tuple[bool, str]:
        if name in self.backends:
            return self.backends[name].test_connection()
        return False, f"未配置该后端: {name}"

    def select_active_backend(self) -> Tuple[str, Optional[BaseChatBackend], str]:
        """
        根据模式和连通性选择当前生效的通道
        返回: (通道名称, 后端实例, 切换原因/描述)
        """
        mode = self.config.get("mode", 0) # 0: 自动模式, 1: 手动指定
        
        if mode == 1:
            manual_name = self.config.get("manual_api", "")
            if manual_name in self.backends:
                return manual_name, self.backends[manual_name], "用户手动指定通道"
            return manual_name, None, "手动指定的 API 通道无效或未配置 Key"

        # 自动模式：优先检查 Gemini (Tier 1)，若不通降级到 DeepSeek (Tier 2)
        gemini_backend = None
        deepseek_backend = None

        for name, backend in self.backends.items():
            if isinstance(backend, GeminiBackend) and not gemini_backend:
                gemini_backend = (name, backend)
            elif isinstance(backend, DeepSeekBackend) and not deepseek_backend:
                deepseek_backend = (name, backend)

        # 1. 尝试 Tier 1 Gemini
        if gemini_backend:
            name, b = gemini_backend
            ok, msg = b.test_connection()
            if ok:
                return name, b, f"Tier 1 (Gemini) 连通正常 [{msg}]"

        # 2. 尝试 Tier 2 DeepSeek
        if deepseek_backend:
            name, b = deepseek_backend
            ok, msg = b.test_connection()
            if ok:
                return name, b, f"已自动路由至 Tier 2 国内直连 (DeepSeek) [{msg}]"

        # 3. 兜底任意可用后端
        for name, b in self.backends.items():
            ok, msg = b.test_connection()
            if ok:
                return name, b, f"已选择可用通道: {name} [{msg}]"

        return "无可用通道", None, "所有配置的在线 API 均无法连通，请检查 API Key 或网络代理"

    def select_vision_backend(self) -> Tuple[str, Optional[BaseChatBackend], str]:
        """当用户发送图片附件时，优先挑选支持多模态视觉的可用通道（如 Gemini）"""
        for name, b in self.backends.items():
            if getattr(b, "supports_vision", False) and b.api_key:
                ok, msg = b.test_connection()
                if ok:
                    return name, b, f"已自动切换至多模态视觉通道 ({name}) [{msg}]"
        return "", None, "未检测到可用的多模态视觉 API 通道"
