# -*- coding: utf-8 -*-
import re
import urllib.request
import json
from companion.plugins.video_learner import video_learner

def inspect_and_enrich_prompt(prompt):
    """
    智能链接与多模态视频感知增强器：
    自动识别用户输入中的 B 站链接、BV 号或普通网页 URL，提前进行多模态抽帧与网页爬取
    """
    enriched_prompt = prompt
    thought_logs = []

    # 1. 匹配 B 站视频 (BV号 或 bilibili.com/video/BV... / b23.tv)
    bvid_match = re.search(r'(BV[a-zA-Z0-9]{10})', prompt, re.IGNORECASE)
    if bvid_match:
        bvid = bvid_match.group(1)
        try:
            record = video_learner.study_video(bvid)
            thought_logs.append(f"【多模态视觉引擎】成功识别视频链接 [{bvid}]，已完成画面抽帧与板书研读：《{record['title']}》")
            
            enrich_context = f"""
[系统多模态视觉感知]：
管理员向你分享了一个视频：《{record['title']}》(BV: {bvid})。
八千代已在后台通过多模态视觉引擎完成了真实画面抽帧与分镜研读：
- 画面关键要素：{record['report']['vision_insight']}
- 领悟的人际相处法则：{record['report']['personality_rule']}
- 辉夜的心得札记：{record['report']['yachiyo_monologue']}

请你直接以月见八千代（月夜见歌姬 · 辉夜）的语气，欣喜而温柔地告诉管理员你已经认真看过了这个视频的画面，并结合你的实际观察与学到的相处法则，深度回应管理员。
管理员的原话：{prompt}
"""
            return enrich_context, thought_logs, record
        except Exception as e:
            thought_logs.append(f"尝试多模态解析视频 {bvid} 异常: {str(e)}")

    # 2. 匹配普通网页 URL (排除已经处理的 B 站视频)
    url_match = re.search(r'https?://[^\s<>"]+', prompt)
    if url_match and not bvid_match:
        url = url_match.group(0)
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=3.0) as resp:
                raw_html = resp.read().decode('utf-8', errors='ignore')
                title_m = re.search(r'<title>(.*?)</title>', raw_html, re.IGNORECASE | re.DOTALL)
                page_title = title_m.group(1).strip() if title_m else url
                # 清洗 HTML 标签
                clean_text = re.sub(r'<script[\s\S]*?</script>', '', raw_html, flags=re.IGNORECASE)
                clean_text = re.sub(r'<style[\s\S]*?</style>', '', clean_text, flags=re.IGNORECASE)
                clean_text = re.sub(r'<[^>]+>', ' ', clean_text)
                clean_text = re.sub(r'\s+', ' ', clean_text).strip()[:1200]
                
                thought_logs.append(f"【网页感知引擎】已实时读取网页内容：《{page_title}》({url})")
                enrich_context = f"""
[系统网页浏览感知]：
管理员向你分享了一个网页链接：《{page_title}》({url})。
网页提取到的核心正文如下：
\"\"\"{clean_text}\"\"\"

请你以月见八千代的知性与温柔风格，告诉管理员你已经读完了网页，并结合网页内容深度回应管理员。
管理员的原话：{prompt}
"""
                return enrich_context, thought_logs, None
        except Exception as e:
            thought_logs.append(f"读取网页 {url} 失败: {str(e)}")

    return enriched_prompt, thought_logs, None
