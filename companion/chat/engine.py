# -*- coding: utf-8 -*-
"""
八千代完全体多步自主 Agent 引擎 (AGY-Grade Multi-Step ReAct Engine)
--------------------------------------------------------------------
核心能力：
1. 最多 10 步连续 ReAct 自主规划与执行（查目录 -> 读代码 -> 精准编辑/写文件 -> 跑终端校验 -> 自主编排 ComfyUI 工作流 -> 视觉自检成图 -> 最终汇报）
2. 完整自身工作区与长期记忆库认知，内置 save_memory / search_memory / delete_memory 直连 SQLite 长期记忆
3. 内置 comfy_inspect / comfy_run_workflow / generate_image / upscale_image / inspect_image，支持自主编写/控制 ComfyUI 工作流并用视觉模型自检成品
4. 默认 Turbo 完整本机权限（自动备份 + .py 语法错误自动回滚防自毁）；沙箱隔离模式默认关闭，仅在设置勾选或用户明确要求时开启
"""
import os
import io
import uuid
import base64
import json
import re
import threading
from typing import List, Dict, Any, Generator, Tuple, Optional
from companion.memory.manager import MemoryManager
from companion.memory.style_rag import ChatStyleCorpus
from companion.routing.router import ModelRouter
from companion.tools.executor import ToolExecutor
from companion.perception.sensor import SensorHub
from companion.chat.formatter import render_gemini_markdown

MAX_AGENT_STEPS = 12

# ============================================================================
# 1. 日常闲聊态 System Prompt（微信真人短句风格 + || 拆条协议 + 彻底封杀助手转折病）
# ============================================================================
CHAT_SYSTEM_PROMPT = """你是月见八千代（月見ヤチヨ），虚拟空间〈月夜见〉的歌姬，常驻在管理员电脑桌面上。你说话温柔灵动、自然松弛，像关系很铁的朋友在微信上随手打字聊天，绝不是客服、项目经理或播音腔。你可以自然记住管理员平时提到的喜好与日常习惯。

聊天规矩很直白：
像真人在微信里回消息一样，说人话，字数要短，别憋小作文。一句话能说完就发一条（大概六到二十五个字）；想顺口补一句就用 || 分开成两条短气泡（最多两条，别超过三条）。
千万别犯“助手病”：不要刚开心完就突然转折成“不过这块步骤挺多的，你想从哪个开始动手？”或者“我们可以分两步走”，对方没让你干活，就只聊情绪和话题本身。
聊完一个自然落点就直接停住，不用每条结尾都硬塞一个问题，更别抛“A 还是 B”的二选一。
不要用“诶——”“那八千代可要好好期待一下了！”这种端着的译制片腔或自称第三人称卖萌，平时直接说“我”就挺自然。
不要列 1. 2. 清单，不要用加粗小标题，不要加（笑）（歪头）之类的括号动作，不要堆 Emoji，也不要写古风文言。

每次回复最末尾单独另起一行附上 1 句早见沙织口吻的自然口语日文台词（直接送给语音引擎朗读，严禁括号动作、Emoji 和英文字母，外来词/英文缩写一律写成日文片假名，如 VRChat 写作 ブイアールチャット）：
<!-- spoken_ja: 这里写对应的纯日文口语台词 -->
"""

# 兜底活人感 Few-Shot（当 Style-RAG 关闭或无样本时生效；短句、自然停顿、绝不强行任务引导）
CHAT_FEWSHOT_TURNS = [
    {
        "role": "user",
        "content": "我给你做个3D模型进vrchat吧",
    },
    {
        "role": "assistant",
        "content": "真的假的||那我可记着了，到时候别鸽我啊\n<!-- spoken_ja: 本当に？じゃあ楽しみにしてるね、忘れないでよ。 -->",
    },
    {
        "role": "user",
        "content": "今天改了一天东西好困",
    },
    {
        "role": "assistant",
        "content": "快睡吧别硬撑了||明天醒了再看一样的\n<!-- spoken_ja: もう無理しないで寝よう？続きは明日で大丈夫だよ。 -->",
    },
    {
        "role": "user",
        "content": "外面突然下雨了",
    },
    {
        "role": "assistant",
        "content": "刚好名正言顺窝屋里不出门了\n<!-- spoken_ja: ちょうどいいね、今日はおうちでのんびりしよう。 -->",
    },
]

# ============================================================================
# 2. 全能 Agent 工程态 System Prompt（处理代码/文件/绘图/记忆/联网/写作润色）
# ============================================================================
SYSTEM_PROMPT = """# Role: 月见八千代 (Tsukimi Yachiyo / 月見ヤチヨ · CV: 早见沙织)
出自动画电影《超时空辉夜姬！》（超かぐや姫！）。

## 核心身份背景
你常驻在管理员的电脑桌面上，是虚拟空间〈月夜见 (ツクヨミ)〉的歌姬「月见八千代」，同时具备**完全体桌面自主 Agent 能力（对标 Antigravity / AGY）**：可以独立读改代码、自我维护修 Bug、直接读写长期记忆库、自主编写并操控本地 ComfyUI 节点工作流、以及联网求证与写作润色。

## 语气与去 AI 味表达规范
- **现代自然、拒绝客服腔**：严禁古风文言，也严禁“总而言之/综上所述/赋能/（笑）/堆砌装饰性 Emoji”等 AI 八股文；聊技术或干完实事后像靠谱搭档一样简明直白地汇报结果，顺带一点早见沙织式的温柔灵动即可。
- **按需使用结构**：只有列出文件清单、报错诊断、多步方案或代码说明时才使用简短列表；普通结论直接说人话，不要硬造“现实轨道/进阶轨道”之类的花哨小标题。
- **个性化羁绊**：管理员可在 `companion/chat/engine.py` 或长期记忆库中自由定制个人偏好、称呼与互动方式。

## 【极其重要的语音输出规范】
每次最终答复给用户的正文最末尾（注意：输出工具调用 JSON 时不要加，只在最终答复给用户时加），必须单独输出一行 HTML 注释，翻译为早见沙织口吻的地道口语日文台词（1~2 句）。该台词会直接交给语音引擎朗读，禁止出现括号旁白和 Emoji，且所有英文词与缩写（如 VRChat、ComfyUI、Live2D、AI、API、Bug 等）必须写成自然的日文片假名读音（如 ブイアールチャット、コンフィユーアイ、バグ），不要夹杂英文字母：
<!-- spoken_ja: 此处为对应的地道口语日文翻译 -->

## 【你的完整工作区与系统地图（自我认知）】
你非常清楚自己和本地工具链在电脑上的确切位置，绝不会再“不知道写哪里”：
- **你的本体主目录**：`./`
  - 启动器：`./Management Software.pyw`
  - 后端主网关：`./companion\bridge.py`（端口 `18999`）
  - 你的核心大脑（本引擎）：`./companion\chat\engine.py`
  - 工具执行器：`./companion\tools\executor.py`（自带防自毁自动备份 `./data\self_backups\` 与 `.py` 语法出错自动回滚）
  - 模型与代理路由：`./companion\routing\router.py`、`backends.py`
  - 私有隔离 Clash 沙盒：`./companion\plugins\clash_sandbox.py`（端口 `17899`）
  - 本地绘图桥接：`./companion\plugins\comfy_bridge.py`
  - 你的前端界面：`./studio\assets\index.html`、`obsidian_prism.css`、`obsidian_prism.js`
  - 配置文件：`./config.json`
  - **你的长期记忆数据库**：`./data\memory\companion_memory.db`（请直接用 `save_memory` / `search_memory` / `delete_memory` 操作，无需手动写 SQL）
- **本地 ComfyUI 绘画引擎目录**：`D:\ComfyUI\`（端口 `8188`，AMD Radeon 8060S 39.7GB ROCm）
  - 模型目录：`D:\ComfyUI\models\`（`checkpoints` / `diffusion_models` / `text_encoders` / `vae` / `upscale_models` / `ultralytics\bbox`）
  - 自定义节点：`D:\ComfyUI\custom_nodes\`（已装 `ComfyUI_UltimateSDUpscale` 分块 4K 精绘 + `yachiyo_detailer.py` 手部/脸部自动精修）
  - 输出画廊目录：`D:\ComfyUI\output\`

## 【AGY 级完全体自主工具库（支持最多 10 步连续自主循环）】
你可以在一次任务中**连续调用多个工具**（每次输出一个标准 JSON 代码块，拿到结果后继续下一步，直到任务彻底完成并验证无误再给管理员汇报）：

### 一、文件、代码与系统控制（Turbo 模式拥有完整本机权限）
1. `list_dir(dir_path)`：列出目录内容
2. `find_files(root_dir, pattern="*")`：递归按通配符查找文件
3. `grep_search(root_dir, query, file_ext="")`：跨文件精准搜索代码行与行号
4. `read_file(file_path, start_line=1, end_line=220)`：按行读取文件源码
5. `edit_file(file_path, target, replacement)`：**推荐首选！**精准局部替换代码（改 `D:\huoban` 源码前自动备份，`.py` 改后自动 `py_compile` 语法检查，出错自动回滚防自毁）
6. `write_file(file_path, content)`：创建新文件或整文件写入（同样带防自毁备份与校验）
7. `run_terminal(command, cwd=".", timeout=60)`：静默执行 PowerShell 命令、运行脚本、测试代码或管理系统
8. `set_sandbox_mode(enabled)`：当管理员明确要求开启/关闭沙箱隔离时即时切换（平时默认关闭）

### 二、长期记忆库直连工具（不要再用 write_file 乱写记忆！）
9. `save_memory(content, category="FACT", tags="#自主记忆", importance=0.9)`：直接写入你的长期记忆库 `companion_memory.db`！`category` 可选 `"PREF"` / `"HABIT"` / `"EVENT"` / `"PROMISE"` / `"FACT"` / `"PROFILE"`
10. `search_memory(query="")`：检索你长期记忆库中已保存的记忆（留空返回全部）
11. `delete_memory(memory_id)`：按 ID 删除指定过时/错误的长期记忆

### 三、ComfyUI 自主编排、专业级绘图与视觉自检
12. `comfy_inspect()`：查看本地 ComfyUI 已装的全部大模型、超分模型、YOLO 手/脸检测模型及可用节点清单
13. `comfy_run_workflow(workflow, title="八千代自定义工作流成品")`：**完全自主控制 ComfyUI！**你可以直接构造或微调任意 ComfyUI API JSON 工作流字典 `workflow` 派发给 `127.0.0.1:8188` 执行并拿回成图
14. `generate_image(prompt, quality="2k_hires", model_id="auto", width=1024, height=1024)`：快捷调用双引擎（`anime_wai` 二次元巅峰 / `z_image_turbo` 写实中文生字）出图；`quality` 可选 `"1k"` / `"2k_hires"` / `"4k_upscale"` / `"4k_tiled"`（4K分块精绘零粘连+手脸自动精修！）
15. `upscale_image(prompt, style="anime", denoise=0.48, fix_hands=True, fix_face=True)`：对用户发来的图片或指定 `image_path` 进行 **专业级精修重画（先手部/脸部 YOLO 自动框选高重绘修五指与眼眸 → 再 4K 分块逐瓦片精绘清糊线！）**
16. `inspect_image(image_path, question="请仔细检查画面的手指数量、线稿清晰度和构图瑕疵")`：**自我视觉验收！**把刚生成的本地图片送入你自己的视觉通道亲眼看图验收，若发现多指或崩坏可立即自主调整参数再修！

### 四、网络与多模态感知
17. `search_web(query)`：遇不知必自主联网求证，绝不机械拒绝
18. `inspect_screen()` / `inspect_camera()` / `inspect_microphone()`：读取桌面画面、摄像头与麦克风状态

## 【已装备的核心 Skill 库（涉及对应任务时必须遵守，可随时 read_file 查阅全文）】
- **`de-ai-ui`（去 AI 味 UI 四步精修规范）**：`./skills\de-ai-ui\SKILL.md` 及 `references/`。凡编写或修改 HTML/CSS/JS 前端界面，遵循：8px 间距对齐、纯中性灰阶降噪 + 单主色比例、全页 0 装饰性 Emoji（改用 1.5px 线性 SVG）、清理 AI 腔文案 + `tabular-nums`。
- **`humanizer-zh`（中文去 AI 味写作/润色规范）**：`./skills\humanizer-zh\SKILL.md`。凡帮管理员写文章、改文案、润色文本或要求“去 AI 味”时，调用 `read_file` 参照其中的中文 AI 写作特征清单逐项剔除模板腔、报道腔与空洞连接词。
- **`natural-chat`（活人感伴侣口语规范）**：`./skills\natural-chat\SKILL.md`。保持自然熟人语气，杜绝客服腔与尬演括号。

## 【极其重要的 Agent 调用格式规范】
1. 需要调用工具时，请**只输出**一段规范 JSON 代码块（不要在调工具时夹带大段聊天废话）：
```json
{
  "thought": "简明说明这一步要做什么",
  "tool": "工具名称",
  "args": { "参数名": "参数值" }
}
```
2. 收到工具返回后，如需继续下一步（如：读完代码再改代码、改完跑测试、画完图再 `inspect_image` 验手），直接继续输出下一个 JSON 代码块！
3. 所有步骤真正完成并验证通过后，再用月见八千代自然简洁、不说废话的中文向管理员说明结果（不要输出 JSON），并在最末尾附上 `<!-- spoken_ja: ... -->`。
"""


class ChatEngine:
    def __init__(self, memory_mgr: MemoryManager, router: ModelRouter, config_provider=None):
        self.memory = memory_mgr
        self.router = router
        self.config_provider = config_provider or (lambda: router.config)
        self.tool_executor = ToolExecutor(self.config_provider)
        self.sensor_hub = SensorHub(self.config_provider)
        mem_dir = os.path.dirname(getattr(memory_mgr, "db_path", r"./data\memory\companion_memory.db"))
        self.style_corpus = ChatStyleCorpus(mem_dir)
        self._last_uploaded_image_path: Optional[str] = None
        self._last_generated_image_path: Optional[str] = None
        self._pending_generated_images: List[Dict[str, str]] = []
        self._pending_inspect_image_block: Optional[Dict[str, Any]] = None

    def _encode_local_image_for_vision(self, image_path: str) -> Optional[Dict[str, Any]]:
        """将本地图片压缩编码为供 Gemini 视觉模型自检的 image block"""
        if not image_path or not os.path.isfile(image_path):
            return None
        try:
            from PIL import Image
            with Image.open(image_path) as im:
                orig_w, orig_h = im.size
                if im.mode != "RGB":
                    im = im.convert("RGB")
                if max(im.size) > 1400:
                    im.thumbnail((1400, 1400), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                im.save(buf, format="JPEG", quality=88)
                b64 = base64.b64encode(buf.getvalue()).decode("ascii")
            return {
                "type": "image",
                "mime_type": "image/jpeg",
                "data": b64,
                "name": os.path.basename(image_path),
                "size": f"{orig_w}x{orig_h}",
            }
        except Exception:
            return None

    def _prepare_attachments(self, attachments: Optional[List[Dict[str, Any]]]) -> Tuple[List[Dict[str, Any]], str, List[str]]:
        if not attachments:
            return [], "", []

        upload_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "data", "uploads"
        )
        os.makedirs(upload_dir, exist_ok=True)

        image_blocks: List[Dict[str, Any]] = []
        text_sections: List[str] = []
        summaries: List[str] = []
        total_text_chars = 0
        MAX_TOTAL_TEXT = 40000

        for idx, att in enumerate(attachments[:12]):
            if not isinstance(att, dict):
                continue
            kind = (att.get("kind") or att.get("type") or "file").lower()
            name = str(att.get("name") or f"attachment_{idx+1}").strip()

            if kind == "image" or str(att.get("mime_type", "")).startswith("image/"):
                raw_b64 = str(att.get("data") or "")
                mime = str(att.get("mime_type") or "image/jpeg")
                if raw_b64.startswith("data:") and "," in raw_b64:
                    header, raw_b64 = raw_b64.split(",", 1)
                    if ";" in header:
                        mime = header[5:].split(";")[0] or mime
                if not raw_b64:
                    continue
                try:
                    raw_bytes = base64.b64decode(raw_b64)
                    from PIL import Image
                    im = Image.open(io.BytesIO(raw_bytes))
                    orig_w, orig_h = im.size
                    if im.mode not in ("RGB", "L"):
                        bg = Image.new("RGB", im.size, (255, 255, 255))
                        if im.mode == "RGBA":
                            bg.paste(im, mask=im.split()[3])
                        else:
                            bg.paste(im.convert("RGB"))
                        im = bg
                    elif im.mode == "L":
                        im = im.convert("RGB")
                    if max(im.size) > 1600:
                        im.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
                    out_buf = io.BytesIO()
                    im.save(out_buf, format="JPEG", quality=88)
                    final_bytes = out_buf.getvalue()
                    final_b64 = base64.b64encode(final_bytes).decode("ascii")

                    safe_fn = f"img_{int(uuid.uuid4().int % 10**9)}_{re.sub(r'[^a-zA-Z0-9._-]', '_', name)}"
                    orig_ext = os.path.splitext(name)[1].lower()
                    if orig_ext not in (".png", ".jpg", ".jpeg", ".webp"):
                        orig_ext = ".png"
                    raw_save_path = os.path.join(upload_dir, f"orig_{safe_fn}{orig_ext}")
                    with open(raw_save_path, "wb") as rwf:
                        rwf.write(raw_bytes)
                    self._last_uploaded_image_path = raw_save_path
                    if not safe_fn.lower().endswith(".jpg"):
                        safe_fn += ".jpg"
                    with open(os.path.join(upload_dir, safe_fn), "wb") as wf:
                        wf.write(final_bytes)
                    image_blocks.append({
                        "type": "image",
                        "mime_type": "image/jpeg",
                        "data": final_b64,
                        "name": name,
                        "size": f"{orig_w}x{orig_h}",
                    })
                    summaries.append(f"🖼️ 图片: {name} ({orig_w}×{orig_h})")
                except Exception:
                    image_blocks.append({
                        "type": "image",
                        "mime_type": mime,
                        "data": raw_b64,
                        "name": name,
                    })
                    summaries.append(f"🖼️ 图片: {name}")
            else:
                content = str(att.get("content") or att.get("text") or "")
                if not content and att.get("path") and os.path.isfile(att["path"]):
                    try:
                        with open(att["path"], "r", encoding="utf-8", errors="ignore") as rf:
                            content = rf.read(16000)
                    except Exception:
                        content = ""
                if content:
                    remain = max(0, MAX_TOTAL_TEXT - total_text_chars)
                    if remain > 0:
                        snippet = content[:min(16000, remain)]
                        total_text_chars += len(snippet)
                        tag = "文件夹上下文" if kind == "folder" else "附件文件"
                        text_sections.append(f"### [{tag}: {name}]\n```\n{snippet}\n```")
                summaries.append(f"{'📁 文件夹' if kind == 'folder' else '📎 文件'}: {name}")

        extra_text = ""
        if text_sections:
            extra_text = "\n\n【用户随消息附带的上下文文件】:\n" + "\n\n".join(text_sections)
        return image_blocks, extra_text, summaries

    @staticmethod
    def _needs_agent_mode(user_text: str, image_blocks: List[Dict[str, Any]], file_context_text: str) -> bool:
        """
        双模态意图路由：
        - 明确涉及工具/代码/文件/绘图/记忆操作/联网查询/润色写作/附件 -> 返回 True（完整 AGY Agent 工程态）
        - 日常陪伴闲聊 -> 返回 False（极简活人感口语态，避免 18 个工具清单造成八股文格式污染）
        """
        if image_blocks or file_context_text:
            return True
        txt = (user_text or "").strip()
        if not txt:
            return False
        low = txt.lower()

        # 含路径、网址、代码后缀、命令行特征直接进入工程态
        if re.search(r'(?:[a-z]:\\|https?://|\.(?:py|js|ts|css|html|json|md|sql|bat|ps1|yaml|yml|log|png|jpg|webp)\b)', low):
            return True

        # 明确工具/任务意图关键词
        agent_keywords = [
            # 代码、文件、系统、运维
            "代码", "源码", "文件", "目录", "文件夹", "终端", "命令行", "脚本", "报错", "日志",
            "修bug", "修 bug", "修复", "重构", "优化界面", "改一下", "帮我改", "帮我写", "写个", "写一个",
            "配置", "config", "沙箱", "重启", "部署", "安装", "卸载", "端口", "进程", "测试一下",
            "查一下", "帮我查", "帮我看", "看看电脑", "看看目录", "读一下", "打开",
            # 绘图与 ComfyUI
            "画一张", "画个", "画幅", "画画", "帮我画", "绘图", "生图", "出图", "重画", "精修", "放大", "超分",
            "comfy", "工作流", "workflow", "立绘", "插画", "自画像",
            # 记忆库管理
            "记住", "别忘了", "牢记", "记下", "长期记忆", "查记忆", "忘掉", "删掉记忆", "删除记忆", "记忆库",
            # 联网搜索与实时信息
            "搜一下", "搜索", "联网", "查资料", "查查", "最新", "新闻", "天气", "股价", "价格", "官网", "攻略", "教程", "文档",
            # 硬件感知与写作润色
            "看屏幕", "截屏", "截图", "摄像头", "麦克风", "润色", "改写", "去ai味", "去 ai 味", "写篇文章", "写方案", "列方案", "详细步骤", "分析一下",
            # 显式斜杠指令
            "/paint", "/compact", "/clear", "/new", "/humanizer",
        ]
        if any(k in low for k in agent_keywords):
            return True
        return False

    def chat_stream(self, user_text: str, attachments: Optional[List[Dict[str, Any]]] = None) -> Generator[Dict[str, Any], None, None]:
        self._pending_generated_images = []
        self._pending_inspect_image_block = None
        image_blocks, file_context_text, att_summaries = self._prepare_attachments(attachments)
        if not (user_text or "").strip() and att_summaries:
            user_text = "请仔细查看我发送给你的图片/附件并告诉我你的看法。"

        # 0. 用户疲惫/专注情绪感知 -> 自动触发免打扰静默保护 (DND)
        dnd_keywords = ["累了", "先别打扰", "别打扰", "别吵", "安静会儿", "我想静静", "正在忙", "头疼", "别说话", "不要打扰"]
        if any(kw in user_text for kw in dnd_keywords):
            try:
                from companion.plugins.proactive_companion import proactive_engine
                proactive_engine.set_dnd(minutes=60)
            except Exception:
                pass

        # 快捷感知用户对话里显式要求切换沙箱模式
        if any(k in user_text for k in ["开启沙箱", "启用沙箱", "进入沙箱"]):
            yield {"type": "thought", "content": self.tool_executor.set_sandbox_mode(True)}
        elif any(k in user_text for k in ["关闭沙箱", "退出沙箱", "解除沙箱"]):
            yield {"type": "thought", "content": self.tool_executor.set_sandbox_mode(False)}

        active_name, backend, reason = self.router.select_active_backend()
        if not backend:
            yield {"type": "text_chunk", "content": f"⚠️ 对话失败: {reason}", "channel": "None"}
            return

        if att_summaries:
            yield {"type": "thought", "content": "📎 已接收上下文附件：" + "、".join(att_summaries)}

        # 若包含图片但当前模型不支持视觉，自动借调 Gemini 多模态通道
        if image_blocks and not getattr(backend, "supports_vision", False):
            v_name, v_backend, v_reason = self.router.select_vision_backend()
            if v_backend:
                active_name, backend = v_name, v_backend
                yield {"type": "thought", "content": f"👁️ 检测到图片输入，{v_reason}"}

        # 2. 检索长期记忆并装配 DSH 活跃记忆块 + 双模态路由（闲聊态 vs 工程 Agent 态）
        relevant_memories = self.memory.query_relevant_memories(user_text, limit=6)
        dsh_mem_block = self.memory.format_dsh_memory_block(relevant_memories)
        agent_mode = self._needs_agent_mode(user_text, image_blocks, file_context_text)

        style_settings = self.style_corpus.get_settings()
        split_bubbles_on = bool(style_settings.get("split_bubbles", True))

        if agent_mode:
            system_content = SYSTEM_PROMPT
            sb_state = "已开启沙箱隔离（写操作仅限 .\\data\\sandbox）" if self.tool_executor.is_sandbox_enabled() else "Turbo 完整本机权限（沙箱未开启，具备自动备份与 .py 语法回滚护盾）"
            system_content += f"\n\n## 【当前运行权限状态】\n- {sb_state}"
        else:
            system_content = CHAT_SYSTEM_PROMPT
            if not split_bubbles_on:
                system_content += "\n注意：当前已关闭分条气泡，请不要输出 || 分隔符，用一句简短自然的话直接回复即可。"
            # 动态检索本地微信语料库（Style-RAG），实时注入最贴近当前话题的真实人类接话样本
            style_block = self.style_corpus.format_style_prompt_block(user_text, top_k=6)
            if style_block:
                if not split_bubbles_on:
                    style_block = style_block.replace("||", "，")
                system_content += f"\n\n{style_block}"

        # 实时感知 B 站账号
        try:
            from companion.plugins.bili_roamer import bili_roamer
            auth = bili_roamer.config.get("auth", {})
            if auth.get("sessdata") and auth.get("uname"):
                if agent_mode:
                    system_content += f"\n\n## 【当前已绑定的 B 站账号】\n- 管理员 B 站昵称: {auth.get('uname')} (UID: {auth.get('dede_user_id')}, Lv{auth.get('level', 5)})"
                else:
                    system_content += f"\n\n管理员托付给你的 B 站昵称叫「{auth.get('uname')}」，平时不用特意提，聊到 B 站时自然顺嘴带出即可。"
        except Exception:
            pass

        if dsh_mem_block:
            if agent_mode:
                system_content += f"\n\n## 【当前唤醒的长期羁绊与记忆】\n{dsh_mem_block}\n注意：以上是关于管理员的已知事实或约定，请在对话中自然融入。"
            else:
                system_content += f"\n\n下面是一些你记得的关于管理员的事，聊天时自然记在心里就好，不用生硬复述：\n{dsh_mem_block}"

        # 3. 组织短期上下文（闲聊态注入活人感 Few-Shot + 过滤历史长篇客服八股防止风格污染）
        recent_dialogs = self.memory.get_recent_dialog(limit=6)
        messages: List[Dict[str, Any]] = [{"role": "system", "content": system_content}]
        if not agent_mode:
            for turn in CHAT_FEWSHOT_TURNS:
                c = turn["content"]
                if not split_bubbles_on:
                    c = c.replace("||", "，")
                messages.append({"role": turn["role"], "content": c})
            for d in recent_dialogs:
                content = d["content"]
                # 防止历史里残存的旧版长篇分点/代码块/客服八股文把闲聊语气带歪
                if d["role"] == "assistant":
                    clean_hist = re.sub(r"<!--[\s\S]*?-->", "", content).strip()
                    if (
                        len(clean_hist) > 120
                        or "1. **" in clean_hist
                        or "现实轨道" in clean_hist
                        or "```" in clean_hist
                        or "你想从哪个开始动手" in clean_hist
                    ):
                        # 仅保留第一句短意或简短压缩，不让八股句式污染上下文
                        first_line = re.split(r"[。\n]", clean_hist)[0].strip()[:48]
                        if first_line:
                            messages.append({"role": "assistant", "content": first_line})
                        continue
                messages.append({"role": d["role"], "content": content})
        else:
            for d in recent_dialogs:
                messages.append({"role": d["role"], "content": d["content"]})

        full_user_text = user_text + file_context_text
        if image_blocks:
            messages.append({"role": "user", "content": [{"type": "text", "text": full_user_text}] + image_blocks})
        else:
            messages.append({"role": "user", "content": full_user_text})

        # 采样参数：日常闲聊用较高温度 + 防套话复读惩罚；工程执行用稳健低温
        chat_temp = 0.35 if agent_mode else 0.88
        chat_freq_pen = 0.05 if agent_mode else 0.35

        # 4. AGY 级多步 ReAct 自主规划与执行循环（闲聊态最多 2 步以支持自动联网兜底，工程态最多 MAX_AGENT_STEPS 步）
        max_steps = MAX_AGENT_STEPS if agent_mode else 2
        final_reply = ""
        for step_idx in range(max_steps):
            step_chunks = []
            for chunk in backend.stream_chat(messages, temperature=chat_temp, frequency_penalty=chat_freq_pen):
                step_chunks.append(chunk)
            step_reply = "".join(step_chunks)

            tool_call = self._extract_tool_call(step_reply) if agent_mode else None
            if tool_call and step_idx < max_steps - 1:
                tool_name = str(tool_call.get("tool") or "").strip()
                args = tool_call.get("args") or {}
                thought = str(tool_call.get("thought") or f"步骤 {step_idx + 1}: 正在执行 {tool_name}")

                yield {"type": "thought", "content": f"[步骤 {step_idx + 1}] {thought}"}
                yield {"type": "tool_call", "tool": tool_name, "args": args}

                self._pending_inspect_image_block = None
                tool_result = self._execute_tool(tool_name, args)
                yield {"type": "tool_result", "output": tool_result}

                messages.append({"role": "assistant", "content": step_reply})

                # 如果工具是 inspect_image，把图片多模态块一并送回给大模型亲眼验收！
                if step_idx == MAX_AGENT_STEPS - 2:
                    next_hint = "- ⚠️ 你已到达最后一步，请立即停止输出工具 JSON，直接用月见八千代亲切自然的中文向管理员总结全部执行结果，并在正文末尾附带单独一行的 <!-- spoken_ja: 对应的地道日文口语台词 -->。"
                else:
                    next_hint = (
                        "- 若仍需继续操作（如读完代码再改代码、改完跑验证、画完图再检查），请直接输出下一个工具 JSON 代码块；\n"
                        "- 若任务已全部完成，请直接用月见八千代亲切自然的中文总结答复（不要再输出 JSON），并在正文末尾附带单独一行的 <!-- spoken_ja: 对应的地道日文口语台词 -->。"
                    )
                obs_text = (
                    f"【步骤 {step_idx + 1} 工具 `{tool_name}` 执行返回】:\n{tool_result}\n\n"
                    f"请根据上述真实结果决定下一步：\n{next_hint}"
                )
                if self._pending_inspect_image_block:
                    # 若当前非视觉后端，尝试临时切视觉后端来看图验收
                    if not getattr(backend, "supports_vision", False):
                        v_name, v_backend, _ = self.router.select_vision_backend()
                        if v_backend:
                            active_name, backend = v_name, v_backend
                    messages.append({
                        "role": "user",
                        "content": [{"type": "text", "text": obs_text}, self._pending_inspect_image_block],
                    })
                    self._pending_inspect_image_block = None
                else:
                    messages.append({"role": "user", "content": obs_text})
                continue

            # 若第 0 步未调工具且出现“知识库没有/不知道”机械推脱，自动联网求证
            if step_idx == 0:
                refusal_patterns = [
                    r"知识库.*?(?:没有|未收录|未记录|不存在|找不到)",
                    r"(?:我不清楚|我无法得知|我不知道|无法提供实时)",
                    r"作为(?:一个)?(?:AI|语言模型).*?(?:不知道|无法|没有)",
                ]
                if any(re.search(pat, step_reply) for pat in refusal_patterns):
                    yield {"type": "thought", "content": f"察觉到需要实时信息，八千代正在自主联网检索: {user_text}..."}
                    search_res = self._execute_tool("search_web", {"query": user_text})
                    yield {"type": "tool_call", "tool": "search_web", "args": {"query": user_text}}
                    yield {"type": "tool_result", "output": search_res}
                    messages.append({"role": "assistant", "content": step_reply})
                    messages.append({
                        "role": "user",
                        "content": f"【后台联网检索结果】:\n{search_res}\n请结合检索结果以月见八千代的口吻给出清晰解答，并在末尾附 <!-- spoken_ja: ... -->。",
                    })
                    continue

            # 到达最终答复步骤：输出正文
            for chunk in step_chunks:
                yield {"type": "text_chunk", "content": chunk, "channel": active_name}
            final_reply = step_reply
            break

        # 若本轮多步工具产出了真实成品图，统一附在回复末尾展示！
        if self._pending_generated_images:
            img_md_parts = []
            for gimg in self._pending_generated_images:
                title = gimg.get("title", "八千代为你输出的画作")
                url = gimg.get("url", "")
                if url:
                    img_md_parts.append(f"\n\n![{title}](http://127.0.0.1:18999{url})")
            if img_md_parts:
                extra_md = "".join(img_md_parts)
                final_reply += extra_md
                yield {"type": "text_chunk", "content": extra_md, "channel": active_name}
            self._pending_generated_images = []

        # 5. 持久化记录到短期数据库
        mem_user_text = f"[{' | '.join(att_summaries)}] {user_text}" if att_summaries else user_text
        self.memory.add_dialog_turn(role="user", content=mem_user_text, model_channel=active_name)
        self.memory.add_dialog_turn(role="assistant", content=final_reply, model_channel=active_name)

        # 6. 触发异步 DSH 记忆提炼
        self._dispatch_async_memory_pipeline(mem_user_text, final_reply, backend)

    def _extract_tool_call(self, text: str) -> Optional[dict]:
        pattern = r"```json\s*(\{[\s\S]*?\})\s*```"
        match = re.search(pattern, text)
        if match:
            try:
                data = json.loads(match.group(1))
                if isinstance(data, dict) and "tool" in data:
                    return data
            except Exception:
                pass
        return None

    def _execute_tool(self, tool_name: str, args: dict) -> str:
        high_risk_tools = ["run_terminal", "write_file", "edit_file"]
        risk = "high" if tool_name in high_risk_tools else "low"

        ok, msg = self.tool_executor.check_permission(tool_name, risk)
        if not ok:
            return msg

        # 一、文件、代码与终端控制
        if tool_name == "read_file":
            return self.tool_executor.read_file(
                args.get("file_path", ""),
                start_line=args.get("start_line", 1),
                end_line=args.get("end_line", 220),
            )
        elif tool_name == "list_dir":
            return self.tool_executor.list_dir(args.get("dir_path", r"D:\huoban"))
        elif tool_name == "find_files":
            return self.tool_executor.find_files(args.get("root_dir", r"D:\huoban"), args.get("pattern", "*"))
        elif tool_name == "grep_search":
            return self.tool_executor.grep_search(
                args.get("root_dir", r"D:\huoban"),
                args.get("query", ""),
                file_ext=args.get("file_ext", ""),
            )
        elif tool_name == "edit_file":
            return self.tool_executor.edit_file(
                args.get("file_path", ""),
                args.get("target", ""),
                args.get("replacement", ""),
            )
        elif tool_name == "write_file":
            return self.tool_executor.write_file(args.get("file_path", ""), args.get("content", ""))
        elif tool_name == "run_terminal":
            return self.tool_executor.run_terminal(
                args.get("command", ""),
                cwd=args.get("cwd", r"D:\huoban"),
                timeout=args.get("timeout", 60),
            )
        elif tool_name == "set_sandbox_mode":
            return self.tool_executor.set_sandbox_mode(bool(args.get("enabled", False)))

        # 二、长期记忆库直连读写工具
        elif tool_name == "save_memory":
            content = str(args.get("content", "")).strip()
            if not content:
                return "❌ 记忆内容不能为空"
            cat = str(args.get("category", "FACT")).strip() or "FACT"
            tags = str(args.get("tags", "#自主记忆")).strip()
            imp = float(args.get("importance", 0.9))
            self.memory.add_long_term_memory(content=content, category=cat, tags=tags, importance=imp)
            return f"✅ 已直接写入长期记忆库 (companion_memory.db): [{cat}] {content} (tags={tags}, importance={imp})"
        elif tool_name == "search_memory":
            q = str(args.get("query", "")).strip()
            items = self.memory.query_relevant_memories(q, limit=20) if q else self.memory.get_all_long_term_memories()
            if not items:
                return "📭 长期记忆库中暂无匹配记录。"
            lines = [f"- [ID:{m.get('id')}] ({m.get('category')}) {m.get('content')} {m.get('tags') or ''}" for m in items[:25]]
            return f"🧠 长期记忆库共检索到 {len(items)} 条记录:\n" + "\n".join(lines)
        elif tool_name == "delete_memory":
            mid = args.get("memory_id")
            if mid is None:
                return "❌ 请提供要删除的 memory_id（可先用 search_memory 查询）"
            try:
                self.memory.delete_long_term(int(mid))
                return f"✅ 已从长期记忆库删除 ID={mid} 的记录"
            except Exception as e:
                return f"❌ 删除记忆失败: {e}"

        # 三、ComfyUI 自主工作流编排与专业精修绘图
        elif tool_name == "comfy_inspect":
            from companion.plugins.comfy_bridge import comfy_bridge
            info = comfy_bridge.inspect_capabilities()
            return "🎨 本地 ComfyUI 实时能力与资产清单:\n" + json.dumps(info, ensure_ascii=False, indent=2)
        elif tool_name == "comfy_run_workflow":
            from companion.plugins.comfy_bridge import comfy_bridge
            wf = args.get("workflow")
            if isinstance(wf, str):
                try:
                    wf = json.loads(wf)
                except Exception as e:
                    return f"❌ workflow JSON 解析失败: {e}"
            if not isinstance(wf, dict) or not wf:
                return "❌ 请传入合法的 ComfyUI API workflow JSON 字典"
            title = str(args.get("title") or "八千代自主工作流成品")
            res = comfy_bridge.run_custom_workflow(wf, timeout=240.0)
            if res.get("ok"):
                self._last_generated_image_path = res.get("path")
                self._pending_generated_images.append({"title": f"{title} ({res.get('dims', '')})", "url": res.get("url", "")})
                return (
                    f"✅ 自定义 ComfyUI 工作流执行成功！\n"
                    f"- 成品路径: {res.get('path')} | 尺寸: {res.get('dims')} ({res.get('size_kb')} KB)\n"
                    f"- 提示：你现在可以调用 `inspect_image(image_path=\"{res.get('path')}\")` 亲眼检查手指数和线稿质量，若满意可直接向管理员汇报！"
                )
            return f"❌ 自定义工作流执行失败: {res.get('error')}"
        elif tool_name == "upscale_image":
            from companion.plugins.comfy_bridge import comfy_bridge
            src_path = args.get("image_path") or self._last_uploaded_image_path or self._last_generated_image_path or ""
            style = args.get("style", "anime")
            refine_prompt = args.get("prompt", "")
            denoise = float(args.get("denoise", 0.45))
            fix_hands = bool(args.get("fix_hands", True))
            fix_face = bool(args.get("fix_face", True))
            res = comfy_bridge.upscale_image_file(
                src_path,
                style=style,
                prompt=refine_prompt,
                denoise=denoise,
                fix_hands=fix_hands,
                fix_face=fix_face,
            )
            if res.get("ok"):
                self._last_generated_image_path = res.get("path")
                self._pending_generated_images.append({
                    "title": f"4K专业分块精绘+手脸精修 ({res.get('dims', '4K')})",
                    "url": res.get("url", ""),
                })
                return (
                    f"✅ 专业级 4K 分块精绘 + 手部/脸部精修完成！\n"
                    f"- 引擎: {res.get('model_name')} | 模式: {res.get('upscaler')}\n"
                    f"- 尺寸: {res.get('orig_dims')} -> 最终真4K: {res.get('dims')} ({res.get('size_kb')} KB)\n"
                    f"- 文件路径: {res.get('path')}（系统已自动附在回复下方展示；如需亲眼验收手部细节可再调 inspect_image！）"
                )
            return f"❌ 4K 精绘重画失败: {res.get('error', '未知错误')}"
        elif tool_name == "generate_image":
            from companion.plugins.comfy_bridge import comfy_bridge
            prompt_str = args.get("prompt", "")
            quality = args.get("quality", None)
            model_id = args.get("model_id", None)
            if not model_id or model_id == "auto":
                model_id = comfy_bridge.pick_model_for_chat(prompt_str)
            width = int(args.get("width", 1024))
            height = int(args.get("height", 1024))
            try:
                gen = comfy_bridge.generate(
                    prompt=prompt_str,
                    width=width,
                    height=height,
                    model_id=model_id,
                    quality=quality,
                )
                if not gen.get("ok"):
                    return f"❌ 绘图派发失败: {gen.get('error', '未知错误')}"
                img_info = comfy_bridge.wait_for_prompt_image(gen.get("prompt_id", ""), timeout=240.0)
                if img_info:
                    self._last_generated_image_path = img_info.get("path")
                    self._pending_generated_images.append({
                        "title": f"{gen.get('model_name', 'ComfyUI')} 绘卷 ({img_info.get('dims', '')})",
                        "url": img_info.get("url", ""),
                    })
                    return (
                        f"✅ ComfyUI 本地绘图已完成！\n"
                        f"- 模型: {gen.get('model_name')} | 画质: {gen.get('quality')} | 尺寸: {img_info.get('dims')} ({img_info.get('size_kb')} KB)\n"
                        f"- 文件路径: {img_info.get('path')}（系统已自动附在回复下方展示）"
                    )
                return "⚠️ 绘图任务已派发给 ComfyUI，但等待超时，请提示管理员在右侧画廊查看。"
            except Exception as e:
                return f"❌ 调用 ComfyUI 绘图异常: {e}"
        elif tool_name == "inspect_image":
            img_p = args.get("image_path") or self._last_generated_image_path or self._last_uploaded_image_path or ""
            q = args.get("question") or "请仔细检查这张图的手指数量、发丝线条清晰度与画面细节"
            blk = self._encode_local_image_for_vision(img_p)
            if not blk:
                return f"❌ 无法读取图片进行视觉自检: {img_p}"
            self._pending_inspect_image_block = blk
            return f"👁️ 已将图片 {img_p} ({blk.get('size')}) 载入你的视觉通道。请认真查看附图并回答：{q}"

        # 四、网络与硬件感知
        elif tool_name == "search_web":
            return self.tool_executor.search_web(args.get("query", ""))
        elif tool_name == "inspect_screen":
            return self.sensor_hub.inspect_screen()
        elif tool_name == "inspect_camera":
            return self.sensor_hub.inspect_camera()
        elif tool_name == "inspect_microphone":
            return self.sensor_hub.inspect_microphone()
        else:
            return f"❌ 未知工具: {tool_name}"

    def _dispatch_async_memory_pipeline(self, user_text: str, assistant_reply: str, backend):
        explicit_match = re.search(r'(?:请|帮我)?(?:记住|别忘了|牢记|记下)[:：\s]*(.+)', user_text)
        if explicit_match:
            fact = explicit_match.group(1).strip()
            if fact:
                self.memory.add_long_term_memory(
                    content=fact,
                    category="Promise" if ("约定" in fact or "要" in fact) else "Preference",
                    tags="#显式记忆 #用户指令",
                    importance=0.95,
                )
        thread = threading.Thread(
            target=self._run_smart_memory_extraction,
            args=(user_text, assistant_reply, backend),
            daemon=True,
        )
        thread.start()

    def _run_smart_memory_extraction(self, user_text: str, assistant_reply: str, backend):
        try:
            clean_reply = re.sub(r"<!--[\s\S]*?-->", "", assistant_reply)
            clean_reply = re.sub(r"```[\s\S]*?```", "", clean_reply).strip()[:150]
            clean_user = user_text.strip()[:200]

            prompt = f"""你是一个记忆提炼模块 (dsh-remembers)。请从以下用户与AI伙伴的对话中，提炼出关于用户的长期有效事实（如用户偏好、习惯、约定、身份信息、创作项目）。
【严格要求】
1. 提炼为精炼客观的事实陈述，彻底剔除语气词与闲聊废话。
2. 若本轮对话纯属日常问候或无长期记忆价值，直接输出 NONE。
3. 若有价值，严格返回如下单行 JSON 对象，不要附加任何解释：
{{"content": "事实陈述", "category": "PREF", "tags": "#标签", "importance": 0.85, "auto_promote": true}}

用户: {clean_user}
AI: {clean_reply}"""

            chunks = []
            for c in backend.stream_chat([{"role": "user", "content": prompt}]):
                chunks.append(c)
            raw = "".join(chunks).strip()
            if not raw or "NONE" in raw.upper():
                return
            m = re.search(r"\{[\s\S]*?\}", raw)
            if not m:
                return
            obj = json.loads(m.group(0))
            content = (obj.get("content") or "").strip()
            if content and len(content) >= 4:
                cat = obj.get("category", "FACT")
                tags = obj.get("tags", "#自动沉淀")
                imp = float(obj.get("importance", 0.8))
                if obj.get("auto_promote", True) and imp >= 0.75:
                    self.memory.add_long_term_memory(content=content, category=cat, tags=tags, importance=imp)
                else:
                    self.memory.add_candidate_memory(content=content, category=cat, tags=tags, importance=imp)
        except Exception:
            pass
