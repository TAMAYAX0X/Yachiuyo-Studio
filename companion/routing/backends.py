import os
import json
import time
import httpx
from typing import Dict, Any, Generator, Optional, Tuple


class BaseChatBackend:
    supports_vision: bool = False

    def __init__(self, name: str, base_url: str, api_key: str, model: str, proxy: Optional[str] = None):
        self.name = name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.proxy = proxy

    def _effective_proxy(self, force_direct_cn: bool = False) -> Optional[str]:
        """动态解析代理：优先使用八千代专属内嵌 Clash 隔离端口 (127.0.0.1:17899)，绝不干扰宿主系统"""
        if force_direct_cn:
            return None
        try:
            from companion.plugins.clash_sandbox import clash_sandbox
            sandbox_url = clash_sandbox.get_active_proxy_url()
            if sandbox_url:
                return sandbox_url
        except Exception:
            pass
        return self.proxy

    def test_connection(self) -> Tuple[bool, str]:
        """执行最小化轻量探测，测试鉴权、网络、连通性"""
        raise NotImplementedError

    def stream_chat(
        self,
        messages: list,
        temperature: Optional[float] = None,
        frequency_penalty: Optional[float] = None,
    ) -> Generator[str, None, None]:
        """流式生成文本（支持纯文本 str 或多模态 content blocks 列表）"""
        raise NotImplementedError


class GeminiBackend(BaseChatBackend):
    """
    Tier 1: Gemini API 后端 (支持代理配置 + 原生多模态图片/图文理解)
    使用 Google Gemini REST / v1beta 接口进行轻量探针与流式生成
    """
    supports_vision: bool = True

    def __init__(self, name: str, base_url: str, api_key: str, model: str = "gemini-3.5-flash", proxy: Optional[str] = None):
        super().__init__(name, base_url or "https://generativelanguage.googleapis.com", api_key, model or "gemini-3.5-flash", proxy)

    def test_connection(self) -> Tuple[bool, str]:
        if not self.api_key:
            return False, "缺少 API Key"
        start_time = time.time()
        url = f"{self.base_url}/v1beta/models/{self.model}?key={self.api_key}"
        try:
            eff_proxy = self._effective_proxy()
            transport = httpx.HTTPTransport(proxy=eff_proxy) if eff_proxy else None
            with httpx.Client(transport=transport, timeout=8.0) as client:
                res = client.get(url)
                cost_ms = int((time.time() - start_time) * 1000)
                if res.status_code == 200:
                    return True, f"连通成功 (延迟: {cost_ms}ms)"
                elif res.status_code == 400:
                    return False, f"请求参数错误/模型不存在 ({res.status_code})"
                elif res.status_code in [401, 403]:
                    return False, f"鉴权失败，请检查 API Key ({res.status_code})"
                elif res.status_code == 429:
                    return False, f"请求被限流/配额超限 ({res.status_code})"
                else:
                    return False, f"HTTP {res.status_code}: {res.text[:80]}"
        except httpx.ConnectTimeout:
            return False, "连接超时，请检查代理节点是否开启 TUN/代理端口"
        except httpx.ProxyError as e:
            return False, f"代理连接失败: {str(e)}"
        except Exception as e:
            return False, f"异常: {str(e)}"

    @staticmethod
    def _convert_content_to_parts(content: Any) -> list:
        """将纯文本或多模态块列表转换为 Gemini API parts 格式"""
        if isinstance(content, str):
            return [{"text": content}]
        parts = []
        if isinstance(content, list):
            for item in content:
                if not isinstance(item, dict):
                    continue
                t = item.get("type")
                if t == "text":
                    txt = item.get("text", "")
                    if txt:
                        parts.append({"text": txt})
                elif t == "image" and item.get("data"):
                    parts.append({
                        "inline_data": {
                            "mime_type": item.get("mime_type", "image/jpeg"),
                            "data": item["data"],
                        }
                    })
        return parts or [{"text": ""}]

    def stream_chat(
        self,
        messages: list,
        temperature: Optional[float] = None,
        frequency_penalty: Optional[float] = None,
    ) -> Generator[str, None, None]:
        url = f"{self.base_url}/v1beta/models/{self.model}:streamGenerateContent?alt=sse&key={self.api_key}"
        system_texts = []
        contents = []
        for m in messages:
            role_raw = m.get("role", "user")
            raw_content = m.get("content", "")
            if role_raw == "system":
                if isinstance(raw_content, str) and raw_content.strip():
                    system_texts.append(raw_content)
                continue
            role = "user" if role_raw == "user" else "model"
            contents.append({
                "role": role,
                "parts": self._convert_content_to_parts(raw_content),
            })

        payload: Dict[str, Any] = {"contents": contents}
        if system_texts:
            payload["system_instruction"] = {"parts": [{"text": "\n\n".join(system_texts)}]}
        if temperature is not None:
            payload["generationConfig"] = {"temperature": float(temperature)}

        eff_proxy = self._effective_proxy()
        transport = httpx.HTTPTransport(proxy=eff_proxy) if eff_proxy else None
        with httpx.Client(transport=transport, timeout=90.0) as client:
            with client.stream("POST", url, json=payload) as response:
                if response.status_code != 200:
                    error_text = response.read().decode("utf-8", errors="ignore")
                    yield f"[Gemini 错误: {response.status_code}] {error_text}"
                    return

                for line in response.iter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if not data_str:
                            continue
                        try:
                            parsed = json.loads(data_str)
                            candidates = parsed.get("candidates", [])
                            if candidates:
                                parts = candidates[0].get("content", {}).get("parts", [])
                                for p in parts:
                                    text = p.get("text", "")
                                    if text:
                                        yield text
                        except Exception:
                            continue


class DeepSeekBackend(BaseChatBackend):
    """
    Tier 2: DeepSeek / OpenAI 兼容 API 后端 (国内直连)
    支持纯文本以及具备多模态能力的 OpenAI 兼容模型（自动检测避免原生 deepseek-chat 报 400）
    """
    def __init__(self, name: str, base_url: str, api_key: str, model: str = "deepseek-chat", proxy: Optional[str] = None):
        super().__init__(name, base_url or "https://api.deepseek.com", api_key, model or "deepseek-chat", proxy=proxy)
        low_m = (self.model or "").lower()
        low_u = (self.base_url or "").lower()
        # 国内直连服务域名不走代理；海外 OpenAI/Claude/OpenRouter 自动享受八千代内嵌隔离代理
        self._is_cn_direct = any(
            d in low_u
            for d in ["deepseek.com", "bigmodel.cn", "aliyuncs.com", "siliconflow.cn", "moonshot.cn", "volces.com", "baichuan-ai.com", "127.0.0.1", "localhost"]
        )
        # 识别常见支持 OpenAI image_url 多模态的视觉模型名
        self.supports_vision = any(
            k in low_m
            for k in ["gpt-4o", "gpt-4.1", "gpt-5", "claude-3", "claude-4", "gemini", "vl", "vision", "glm-4v", "qwen2.5-vl", "qwen3-vl", "moonshot-v1-vision"]
        )

    def test_connection(self) -> Tuple[bool, str]:
        if not self.api_key:
            return False, "缺少 API Key"
        start_time = time.time()
        url = f"{self.base_url}/models"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
        }
        try:
            eff_proxy = self._effective_proxy(force_direct_cn=self._is_cn_direct)
            transport = httpx.HTTPTransport(proxy=eff_proxy) if eff_proxy else None
            with httpx.Client(transport=transport, timeout=8.0) as client:
                res = client.get(url, headers=headers)
                cost_ms = int((time.time() - start_time) * 1000)
                if res.status_code == 200:
                    return True, f"连通成功 (延迟: {cost_ms}ms)"
                elif res.status_code in [401, 403]:
                    return False, f"鉴权失败，请检查 DeepSeek API Key ({res.status_code})"
                elif res.status_code == 429:
                    return False, f"请求限流/账户余额不足 ({res.status_code})"
                else:
                    return False, f"HTTP {res.status_code}: {res.text[:80]}"
        except Exception as e:
            return False, f"连接异常: {str(e)}"

    def _normalize_messages(self, messages: list) -> list:
        out = []
        for m in messages:
            role = m.get("role", "user")
            content = m.get("content", "")
            if isinstance(content, str):
                out.append({"role": role, "content": content})
                continue
            if isinstance(content, list):
                if self.supports_vision:
                    parts = []
                    for item in content:
                        if not isinstance(item, dict):
                            continue
                        if item.get("type") == "text":
                            parts.append({"type": "text", "text": item.get("text", "")})
                        elif item.get("type") == "image" and item.get("data"):
                            mime = item.get("mime_type", "image/jpeg")
                            parts.append({
                                "type": "image_url",
                                "image_url": {"url": f"data:{mime};base64,{item['data']}"},
                            })
                    out.append({"role": role, "content": parts})
                else:
                    # 原生 DeepSeek-V3/R1 不支持 image_url，优雅降级为文本避免 400
                    txts = []
                    img_cnt = 0
                    for item in content:
                        if not isinstance(item, dict):
                            continue
                        if item.get("type") == "text" and item.get("text"):
                            txts.append(item["text"])
                        elif item.get("type") == "image":
                            img_cnt += 1
                    if img_cnt > 0:
                        txts.append(f"\n[系统提示：用户附带了 {img_cnt} 张图片，但当前 DeepSeek 文本模型不支持直接看图。请温柔提醒制作人切换至 Gemini 多模态通道或在设置中启用支持视觉的 API 即可让你直接看清图片内容。]")
                    out.append({"role": role, "content": "\n".join(txts)})
        return out

    def stream_chat(
        self,
        messages: list,
        temperature: Optional[float] = None,
        frequency_penalty: Optional[float] = None,
    ) -> Generator[str, None, None]:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": self._normalize_messages(messages),
            "stream": True,
        }
        low_m = (self.model or "").lower()
        is_reasoner = any(k in low_m for k in ["reasoner", "deepseek-r1", "o1", "o3"])
        if not is_reasoner:
            if temperature is not None:
                payload["temperature"] = float(temperature)
            if frequency_penalty is not None:
                payload["frequency_penalty"] = float(frequency_penalty)
        eff_proxy = self._effective_proxy(force_direct_cn=self._is_cn_direct)
        transport = httpx.HTTPTransport(proxy=eff_proxy) if eff_proxy else None
        with httpx.Client(transport=transport, timeout=90.0) as client:
            with client.stream("POST", url, headers=headers, json=payload) as response:
                if response.status_code != 200:
                    error_text = response.read().decode("utf-8", errors="ignore")
                    yield f"[DeepSeek 错误: {response.status_code}] {error_text}"
                    return

                for line in response.iter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            parsed = json.loads(data_str)
                            delta = parsed.get("choices", [{}])[0].get("delta", {})
                            content = delta.get("content", "")
                            if content:
                                yield content
                        except Exception:
                            continue
