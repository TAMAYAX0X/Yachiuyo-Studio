# 角色人设、记忆、情绪与活人感个性化自调指南

Yachiuyo Studio 把“角色性格 / 说话方式 / 长短期记忆 / 情绪作息 / 外观模型”全部模块化拆解，方便你在克隆后按自己的审美轻松二次定制。

---

## 1. 调整角色性格、称呼与说话风格

核心文件：[companion/chat/engine.py](../companion/chat/engine.py)

- **`CHAT_SYSTEM_PROMPT`（日常闲聊态）**：
  - 决定她平时和你聊天时的性格、称呼（默认称呼你为「管理员」）、回复长度与微信式短气泡（`||` 拆条）节奏；
  - 你可以把「管理员」改成你喜欢的专属称呼，或者加上你自己的兴趣爱好与生活梗。
- **`CHAT_FEWSHOT_TURNS`（活人感对话示范）**：
  - 大模型最容易模仿示例的风格。把这里的 3 组问答改成你最舒服的说话语气，立竿见影。
- **`SYSTEM_PROMPT`（工程 / 绘图 / 联网任务态）**：
  - 仅在检测到写代码、查文件、画图、搜资料或润色请求时触发，确保干活严谨靠谱、平时闲聊绝不串味。

---

## 2. 使用本地微信语料风格学习（Style-RAG）

核心文件：[companion/memory/style_rag.py](../companion/memory/style_rag.py)

为了让 AI 彻底摆脱“客服腔 / 方案腔”，你可以直接喂给它真实人类的日常短句：
1. 在 Yachiuyo Studio 中打开 **设置 → 语料风格**；
2. 确认已勾选 **「启用微信语料动态风格检索」** 与 **「启用微信式分条短气泡连发」**；
3. 如需喂入你自己的聊天记录，可将整理好的 `.csv / .json / .jsonl / .txt` 文件点击 **「选择聊天记录导入」**（可选填某一位好友昵称只学其回复风格）；
4. 导入过程 **100% 本地离线运行**，会自动剔除手机号、身份证号、邮箱、URL、撤回通知与长转发，只存留在 `data/memory/chat_style_corpus.db`（已被 `.gitignore` 忽略）。

---

## 3. 长短期记忆整理架构（DSH Memory）

核心文件：[companion/memory/manager.py](../companion/memory/manager.py)

- **短期滑动窗口**：自动保留最近多轮对话，并在闲聊态自动过滤历史中残存的长篇代码/报告，防止污染聊天语气；
- **异步记忆提炼**：每轮对话后，后台线程自动评估对话价值，按 6 大分类（`PREF` 偏好 / `HABIT` 习惯 / `EVENT` 经历 / `PROMISE` 约定 / `FACT` 事实 / `PROFILE` 羁绊）写入 SQLite 长期记忆库；
- **手动触发**：聊天时直接说“记住我平时晚上 11 点后不喝咖啡”或“查一下你的长期记忆”，她会直接调用 `save_memory` / `search_memory` / `delete_memory` 工具管理。

---

## 4. 拟人化作息、精力与主动关怀

核心文件：[companion/plugins/proactive_companion.py](../companion/plugins/proactive_companion.py) 与 [companion/perception/whale_vision.py](../companion/perception/whale_vision.py)

- 在 Studio 右侧栏 **伴侣状态** 中可以直接调整：
  - 主动搭话频率（粘人 / 适中 / 安静）或一键开启免打扰（DND）；
  - 7 段昼夜作息时间点（晨起、专注、午休、自习、傍晚、夜守、入梦）；
  - 识屏采样间隔与单界面停留过久提醒时长。

---

## 5. 替换 Live2D 模型与参考声线

- **替换 Live2D 模型**：将任意标准 Cubism 4 模型文件夹（含 `.model3.json`、`.moc3`、`textures/`）放入 `models/` 目录下，在 Studio 的 **设置 → Live2D 模型** 中点击「重新扫描」即可热切换（仓库默认内置 `models/Yachiyo/`）。
- **替换语音声线**：将一段 5~10 秒、无背景音乐、吐字清晰的 `.wav` 音频放入 `voice_samples/`，在 **设置 → 语音播报** 中填写路径与对应的参考台词文本即可零样本切换声线。

---

## 6. 内置 AI 行为规范（Skills）

仓库 `skills/` 目录下已内置 3 套即插即用的规范，你可以直接修改它们的 `SKILL.md` 来定制八千代在特定领域的行为：
- `skills/natural-chat/SKILL.md` — 活人感伴侣口语红线与正反例
- `skills/humanizer-zh/SKILL.md` — 中文文章与文案去 AI 味润色准则
- `skills/de-ai-ui/SKILL.md` — 修改或编写前端界面时的去 AI 味设计工程规范
