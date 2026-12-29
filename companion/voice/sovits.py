import os
import re
import time
import base64
import httpx
from typing import Dict, Any, Tuple, Optional


# Unicode Emoji / 装饰符号 / 音符 / 星形符号正则
_TTS_EMOJI_RE = re.compile(
    "["
    "\U0001F300-\U0001FAFF"  # 绝大多数 Emoji（表情、物件、手势、交通、符号等）
    "\U00002600-\U000027BF"  # 杂项符号与装饰符号（✨♡★☆☀⚡等）
    "\U00002300-\U000023FF"  # 技术符号
    "\U00002B00-\U00002BFF"  # 箭头与星形
    "\U0000FE00-\U0000FE0F"  # 变体选择符
    "\U0000200D"             # 零宽连接符 ZWJ
    "♪♫♬♩♭♯♡♥❤❥★☆✦✧✩✪✫✬✭✮✯✿❀❁✾✽※"
    "]+",
    flags=re.UNICODE,
)


# 日文语音模式（text_lang == "ja"）高频英文专有名词与缩写 -> 自然日文片假名读音兜底表
# 按长度从长到短匹配，避免子串误切；保证声线连贯、不乱拼字母
_JA_KATAKANA_GLOSSARY = [
    ("vtube studio", "ブイチューブスタジオ"),
    ("yachiyo studio", "ヤチヨスタジオ"),
    ("gpt-sovits", "ジーピーティーソビッツ"),
    ("gptsovits", "ジーピーティーソビッツ"),
    ("antigravity", "アンチグラビティ"),
    ("powershell", "パワーシェル"),
    ("typescript", "タイプスクリプト"),
    ("javascript", "ジャバスクリプト"),
    ("minecraft", "マインクラフト"),
    ("bilibili", "ビリビリ"),
    ("comfyui", "コンフィユーアイ"),
    ("deepseek", "ディープシーク"),
    ("chatgpt", "チャットジーピーティー"),
    ("discord", "ディスコード"),
    ("youtube", "ユーチューブ"),
    ("vrchat", "ブイアールチャット"),
    ("live2d", "ライブツーディー"),
    ("yachiyo", "ヤチヨ"),
    ("vtuber", "ブイチューバー"),
    ("github", "ギットハブ"),
    ("python", "パイソン"),
    ("sqlite", "エスキューライト"),
    ("gemini", "ジェミニ"),
    ("claude", "クロード"),
    ("openai", "オープンエーアイ"),
    ("notion", "ノーション"),
    ("avatar", "アバター"),
    ("studio", "スタジオ"),
    ("stream", "ストリーム"),
    ("steam", "スチーム"),
    ("clash", "クラッシュ"),
    ("proxy", "プロキシ"),
    ("agent", "エージェント"),
    ("model", "モデル"),
    ("anime", "アニメ"),
    ("audio", "オーディオ"),
    ("video", "ビデオ"),
    ("music", "ミュージック"),
    ("voice", "ボイス"),
    ("world", "ワールド"),
    ("rocm", "ロックエム"),
    ("html", "エイチティーエムエル"),
    ("json", "ジェイソン"),
    ("yaml", "ヤムル"),
    ("http", "エイチティーティーピー"),
    ("cuda", "クーダ"),
    ("vram", "ブイラム"),
    ("yolo", "ヨロ"),
    ("chat", "チャット"),
    ("code", "コード"),
    ("wifi", "ワイファイ"),
    ("wi-fi", "ワイファイ"),
    ("vts", "ブイティーエス"),
    ("tts", "ティーティーエス"),
    ("api", "エーピーアイ"),
    ("gpu", "ジーピーユー"),
    ("cpu", "シーピーユー"),
    ("fps", "エフピーエス"),
    ("css", "シーエスエス"),
    ("sql", "エスキューエル"),
    ("url", "ユーアールエル"),
    ("usb", "ユーエスビー"),
    ("csp", "シーエスピー"),
    ("bug", "バグ"),
    ("app", "アプリ"),
    ("vr", "ブイアール"),
    ("ar", "エーアール"),
    ("ai", "エーアイ"),
    ("ui", "ユーアイ"),
    ("pc", "ピーシー"),
    ("os", "オーエス"),
    ("js", "ジェイエス"),
    ("4k", "ヨンケー"),
    ("2k", "ニケー"),
    ("8k", "ハチケー"),
]

_JA_GLOSSARY_PATTERNS = [
    (re.compile(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![A-Za-z0-9])", re.IGNORECASE), v)
    for k, v in _JA_KATAKANA_GLOSSARY
]


def _apply_ja_katakana_fallback(text: str) -> str:
    """将日文台词中残留的常见英文专有名词/缩写替换为顺口片假名，防止乱拼字母或声线断层"""
    if not text or not re.search(r"[A-Za-z]", text):
        return text
    out = text
    for pat, kana in _JA_GLOSSARY_PATTERNS:
        out = pat.sub(kana, out)
    return out


def sanitize_tts_text(raw_text: str, text_lang: Optional[str] = None) -> str:
    """
    TTS 语音合成前置物理净化器：
    彻底剔除括号动作旁白（如（笑）/(笑)/（小声）/【动作】）、装饰性 Emoji、
    颜文字、代码块、URL 与 Markdown 标记，绝不让 GPT-SoVITS 读出非口语内容。
    """
    if not raw_text:
        return ""
    text = str(raw_text)

    # 1. 移除 HTML 注释、代码块、Markdown 图片与裸 URL
    text = re.sub(r"<!--[\s\S]*?-->", " ", text)
    text = re.sub(r"```[\s\S]*?```", " ", text)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", " ", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"https?://\S+", " ", text)

    # 2. 移除全角/半角括号内的动作旁白、表情注释与颜文字（如（笑）/(笑)/（微笑む）/【系统】）
    for _ in range(3):
        prev = text
        text = re.sub(r"（[^（）]{0,40}）", "", text)
        text = re.sub(r"\([^()]{0,40}\)", "", text)
        text = re.sub(r"【[^【】]{0,40}】", "", text)
        text = re.sub(r"\[[^\[\]]{0,40}\]", "", text)
        text = re.sub(r"〔[^〔〕]{0,40}〕", "", text)
        if text == prev:
            break

    # 3. 处理微信分条分隔符 || 与 Markdown 标记：保留 **加粗** 正文、去星号动作（短 1~6 字 *笑* 直接剔除）
    text = text.replace("||", "、")
    text = re.sub(r"\*\*([^*]+?)\*\*", r"\1", text)
    text = re.sub(r"\*[^*\n]{1,6}\*", "", text)
    text = re.sub(r"[*_`~#>|]+", "", text)

    # 4. 清除全部 Emoji 与装饰性符号
    text = _TTS_EMOJI_RE.sub("", text)

    # 5. 日文模式下将残留的高频英文专有名词/缩写转为顺口片假名
    if text_lang == "ja":
        text = _apply_ja_katakana_fallback(text)

    # 6. 规范化长破折号与多余空白
    text = re.sub(r"[—―─]{2,}", "、", text)
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"^[,，、。\.!！?？;；:：\s]+", "", text).strip()
    return text


class GPTSovitsClient:
    """
    GPT-SoVITS V2 官方 HTTP API 客户端 (标准 9880 端口)
    还原为用户最满意的原生灵动版本 (无电音、无生硬卷舌、原汁原味快活声线)
    """
    def __init__(self, base_url: str = "http://127.0.0.1:9880"):
        self.base_url = base_url.rstrip("/")
        # 原汁原味的第一版本黄金参考音频与台词
        self.default_ref_wav = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "voice_samples", "yachiyo_ref_sentence1.wav"))
        self.default_prompt_text = "スワイプしようとしているそこな君、もう遅い時間だよ。今日は無理せずぐっすり寝ちゃおうね。"
        self.default_prompt_lang = "ja"

    def ping(self) -> Tuple[bool, str]:
        """探测 GPT-SoVITS 服务是否在线就绪 (强制本地直连，不走代理)"""
        start = time.time()
        try:
            with httpx.Client(timeout=2.0, trust_env=False) as client:
                res = client.get(f"{self.base_url}/docs")
                ms = int((time.time() - start) * 1000)
                if res.status_code in [200, 404, 405]:
                    return True, f"GPT-SoVITS V2 在线就绪 ({ms}ms)"
                return False, f"服务未就绪 (HTTP {res.status_code})"
        except (httpx.ConnectError, httpx.ConnectTimeout):
            return False, "未连接到 GPT-SoVITS (请确保已启动 9880 API 服务)"
        except Exception as e:
            return False, f"探测异常: {str(e)}"

    def synthesize(self, text: str, options: Optional[Dict[str, Any]] = None) -> Tuple[bool, Any]:
        """
        向 GPT-SoVITS 提交文字并获取高保真 WAV 音频 (Base64 Data URI)
        默认温度 1.0, top_k 15，还原原版纯粹快活无电音的日系女声
        """
        options = options or {}
        endpoint = f"{self.base_url}/tts"
        
        # 先做基础清洗，再判定语种，最后在日文模式下补做英文片假名兜底
        text = sanitize_tts_text(text)
        if not text:
            return False, "待合成文本经净化后为空"

        # 语言解析：如果文本包含假名/日文汉字，优先使用 ja；英文用 en；中文用 zh
        text_lang = options.get("text_lang") or options.get("text_language") or "ja"
        if not options.get("text_lang") and not options.get("text_language"):
            has_jp = bool(re.search(r"[\u3040-\u30ff]", text))
            has_zh = bool(re.search(r"[\u4e00-\u9fa5]", text))
            has_en = bool(re.search(r"[a-zA-Z]", text))
            if has_jp:
                text_lang = "ja"
            elif has_en and not has_zh:
                text_lang = "en"
            else:
                text_lang = "zh"

        if text_lang == "ja":
            text = sanitize_tts_text(text, text_lang="ja")
            if not text:
                return False, "待合成文本经净化后为空"

        # 参考切片与台词配置（还原回版本 1 黄金切片）
        ref_audio_path = options.get("ref_audio_path") or options.get("refer_wav_path") or self.default_ref_wav
        prompt_text = options.get("prompt_text") or self.default_prompt_text
        prompt_lang = options.get("prompt_lang") or options.get("prompt_language") or self.default_prompt_lang

        # 核心超参数还原为版本 1（温度 1.0，完全避免低温导致的硬声调、电音与生硬卷舌）
        top_k = int(options.get("top_k", 15))
        top_p = float(options.get("top_p", 1.0))
        temperature = float(options.get("temperature", 1.0))
        repetition_penalty = float(options.get("repetition_penalty", 1.35))
        speed_factor = float(options.get("speed_factor", 1.0))

        payload = {
            "text": text.strip(),
            "text_lang": text_lang,
            "ref_audio_path": ref_audio_path,
            "prompt_text": prompt_text,
            "prompt_lang": prompt_lang,
            "top_k": top_k,
            "top_p": top_p,
            "temperature": temperature,
            "repetition_penalty": repetition_penalty,
            "text_split_method": "cut5",
            "batch_size": 1,
            "speed_factor": speed_factor,
            "streaming_mode": False,
            "media_type": "wav"
        }

        req_timeout = float(options.get("timeout") or max(45.0, min(180.0, len(text) * 0.45)))

        try:
            with httpx.Client(timeout=req_timeout, trust_env=False) as client:
                res = client.post(endpoint, json=payload)
                if res.status_code == 200 and len(res.content) > 100:
                    b64_audio = base64.b64encode(res.content).decode("utf-8")
                    return True, f"data:audio/wav;base64,{b64_audio}"
                
                return False, f"合成失败 HTTP {res.status_code}: {res.text[:150]}"
        except (httpx.ConnectError, httpx.ConnectTimeout):
            return False, "无法连接至 GPT-SoVITS 服务 (127.0.0.1:9880)"
        except Exception as e:
            return False, f"推理异常: {str(e)}"
