import html
import re

def render_gemini_markdown(text: str) -> str:
    """
    轻量原生 Markdown 渲染器 (对齐 Gemini / Antigravity 样式):
    - 支持 ```language ... ``` 代码块带暗黑背景、边框、语言标识与可读字体
    - 支持 `inline code` 高亮
    - 支持 **加粗** 与 *斜体*
    - 支持引用块 >
    - 支持项目列表 - 与数字列表
    - 支持换行与段落
    """
    if not text:
        return ""

    # 1. 提取并保护代码块
    code_blocks = []
    def code_block_sub(match):
        lang = match.group(1).strip() or "code"
        code_content = match.group(2)
        idx = len(code_blocks)
        escaped_code = html.escape(code_content.strip())
        
        block_html = (
            f"<div style='background-color: #18181b; border: 1px solid #2e2e34; border-radius: 8px; margin: 10px 0; overflow: hidden;'>"
            f"  <div style='background-color: #202024; padding: 4px 12px; font-size: 11px; color: #a1a1aa; font-family: monospace; border-bottom: 1px solid #2e2e34;'>"
            f"    {html.escape(lang)}"
            f"  </div>"
            f"  <pre style='margin: 0; padding: 12px; font-family: Consolas, Monaco, monospace; font-size: 13px; color: #f4f4f5; line-height: 1.5; white-space: pre-wrap; word-wrap: break-word;'>"
            f"{escaped_code}"
            f"  </pre>"
            f"</div>"
        )
        code_blocks.append(block_html)
        return f"__CODE_BLOCK_{idx}__"

    text = re.sub(r'```([a-zA-Z0-9_\-\+]*)\n([\s\S]*?)```', code_block_sub, text)

    # 2. 保护行内代码
    inline_codes = []
    def inline_code_sub(match):
        code_text = match.group(1)
        idx = len(inline_codes)
        escaped = html.escape(code_text)
        tag = f"<code style='background-color: #27272a; color: #60a5fa; padding: 2px 6px; border-radius: 4px; font-family: Consolas, monospace; font-size: 12px;'>{escaped}</code>"
        inline_codes.append(tag)
        return f"__INLINE_CODE_{idx}__"

    text = re.sub(r'`([^`]+)`', inline_code_sub, text)

    # 3. HTML 转义非代码普通文本
    text = html.escape(text)

    # 4. 加粗与斜体
    text = re.sub(r'\*\*(.+?)\*\*', r'<b style="color: #f4f4f5;">\1</b>', text)
    text = re.sub(r'\*(.+?)\*', r'<i>\1</i>', text)

    # 5. 引用块
    lines = text.split("\n")
    processed_lines = []
    in_quote = False
    quote_buf = []

    for line in lines:
        if line.startswith("&gt; "):
            quote_buf.append(line[5:])
            in_quote = True
        else:
            if in_quote:
                quote_text = "<br>".join(quote_buf)
                processed_lines.append(
                    f"<div style='border-left: 3px solid #3b82f6; padding: 4px 12px; margin: 6px 0; color: #94a3b8; background-color: #1a1a1f; border-radius: 0 4px 4px 0;'>{quote_text}</div>"
                )
                quote_buf = []
                in_quote = False
            
            # 列表支持
            if line.strip().startswith("- "):
                processed_lines.append(f"<div style='margin: 3px 0 3px 12px;'>• {line.strip()[2:]}</div>")
            elif re.match(r'^\d+\.\s', line.strip()):
                processed_lines.append(f"<div style='margin: 3px 0 3px 12px;'>{line.strip()}</div>")
            elif not line.strip():
                processed_lines.append("<div style='height: 8px;'></div>")
            else:
                processed_lines.append(line)

    if in_quote:
        quote_text = "<br>".join(quote_buf)
        processed_lines.append(
            f"<div style='border-left: 3px solid #3b82f6; padding: 4px 12px; margin: 6px 0; color: #94a3b8; background-color: #1a1a1f; border-radius: 0 4px 4px 0;'>{quote_text}</div>"
        )

    res = "<br>".join(processed_lines)

    # 6. 还原行内代码与代码块
    for i, ic in enumerate(inline_codes):
        res = res.replace(f"__INLINE_CODE_{i}__", ic)

    for i, cb in enumerate(code_blocks):
        res = res.replace(f"__CODE_BLOCK_{i}__", cb)

    return res
