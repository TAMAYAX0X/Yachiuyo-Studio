# -*- coding: utf-8 -*-
import os
import sys
import io
import time
import json
import urllib.request
import urllib.parse
import webbrowser

# 解决 Windows GBK 终端输出问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONFIG_FILE = os.path.join(BASE_DIR, "data", "memory", "bili_roam_config.json")

def start_qr_login():
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36'
    }

    # 1. 申请登录二维码
    gen_url = 'https://passport.bilibili.com/x/passport-login/web/qrcode/generate'
    req = urllib.request.Request(gen_url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode('utf-8'))
            if data.get('code') != 0:
                print("获取登录二维码失败:", data)
                return False
            qr_data = data['data']
            login_url = qr_data['url']
            qrcode_key = qr_data['qrcode_key']
    except Exception as e:
        print("请求B站接口异常:", e)
        return False

    print("==================================================")
    print("已成功生成 B 站官方免验证登录二维码！")
    print("==================================================")

    # 2. 生成本地 HTML 页面以便用户手机B站扫码
    qr_img_api = f"https://api.qrserver.com/v1/create-qr-code/?size=320x320&data={urllib.parse.quote(login_url)}"
    html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>月见八千代 - B站扫码登录绑定</title>
    <style>
        body {{
            background: #0f172a;
            color: #f8fafc;
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            min-height: 100vh;
            margin: 0;
        }}
        .card {{
            background: #1e293b;
            border-radius: 16px;
            padding: 32px 40px;
            box-shadow: 0 10px 25px rgba(0,0,0,0.5);
            text-align: center;
            border: 1px solid rgba(255,255,255,0.1);
        }}
        h2 {{ margin-top: 0; color: #38bdf8; font-size: 22px; }}
        p {{ color: #94a3b8; font-size: 14px; margin-bottom: 24px; }}
        .qr-box {{
            background: #fff;
            padding: 16px;
            border-radius: 12px;
            display: inline-block;
            box-shadow: 0 4px 12px rgba(0,0,0,0.2);
        }}
        .qr-box img {{ display: block; width: 280px; height: 280px; }}
        .status {{
            margin-top: 20px;
            font-size: 15px;
            color: #f59e0b;
            font-weight: bold;
        }}
    </style>
</head>
<body>
    <div class="card">
        <h2>🌙 八千代 B 站账号登录授权</h2>
        <p>请使用 <b>手机哔哩哔哩 App</b> 扫一扫下方二维码确认登录<br>（无需输入密码，完全免滑块人机验证）</p>
        <div class="qr-box">
            <img src="{qr_img_api}" alt="Bilibili Login QR Code" />
        </div>
        <div class="status" id="status-text">⏳ 等待扫码中...</div>
    </div>
</body>
</html>"""

    html_path = os.path.join(BASE_DIR, "data", "bili_login_qr.html")
    os.makedirs(os.path.dirname(html_path), exist_ok=True)
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    # 自动弹出浏览器打开
    print(f"正在自动在浏览器中打开二维码页面: {html_path}")
    webbrowser.open(f"file:///{html_path.replace(os.sep, '/')}")

    # 3. 轮询扫码状态
    poll_url = f"https://passport.bilibili.com/x/passport-login/web/qrcode/poll?qrcode_key={qrcode_key}"
    print("等待手机 B 站扫码确认中（有效时间 180 秒）...")

    start_time = time.time()
    while time.time() - start_time < 180:
        time.sleep(2)
        try:
            req_poll = urllib.request.Request(poll_url, headers=headers)
            with urllib.request.urlopen(req_poll, timeout=5) as resp:
                poll_res = json.loads(resp.read().decode('utf-8'))
                code = poll_res.get('data', {}).get('code')
                
                if code == 86101:
                    # 未扫码
                    pass
                elif code == 86090:
                    print("已扫码！请在手机上点击【确认登录】...")
                elif code == 86038:
                    print("二维码已失效，请重新运行登录。")
                    return False
                elif code == 0:
                    # 登录成功！提取 Cookies
                    print("扫码成功！正在提取授权凭证...")
                    cookie_header = resp.headers.get_all('Set-Cookie') or []
                    sessdata = ""
                    bili_jct = ""
                    dede_user_id = ""
                    
                    for ch in cookie_header:
                        for part in ch.split(';'):
                            p = part.strip()
                            if p.startswith('SESSDATA='):
                                sessdata = p.split('=', 1)[1]
                            elif p.startswith('bili_jct='):
                                bili_jct = p.split('=', 1)[1]
                            elif p.startswith('DedeUserID='):
                                dede_user_id = p.split('=', 1)[1]
                    
                    if sessdata:
                        print(f"成功捕获 B 站授权！用户 UID: {dede_user_id}")
                        # 保存到配置文件
                        cfg = {}
                        if os.path.exists(CONFIG_FILE):
                            try:
                                with open(CONFIG_FILE, "r", encoding="utf-8") as cf:
                                    cfg = json.load(cf)
                            except Exception:
                                pass
                        
                        cfg.setdefault("auth", {})
                        cfg["auth"]["sessdata"] = sessdata
                        cfg["auth"]["bili_jct"] = bili_jct
                        cfg["auth"]["dede_user_id"] = dede_user_id
                        
                        # 尝试获取用户头像和昵称 (让 Studio 显示)
                        try:
                            user_info_url = "https://api.bilibili.com/x/web-interface/nav"
                            req_nav = urllib.request.Request(user_info_url, headers={
                                'User-Agent': headers['User-Agent'],
                                'Cookie': f"SESSDATA={sessdata}; bili_jct={bili_jct}"
                            })
                            with urllib.request.urlopen(req_nav, timeout=4) as uresp:
                                udata = json.loads(uresp.read().decode('utf-8'))
                                if udata.get("code") == 0:
                                    nav_data = udata.get("data", {})
                                    cfg["auth"]["uname"] = nav_data.get("uname", "")
                                    cfg["auth"]["face"] = nav_data.get("face", "")
                                    cfg["auth"]["level"] = nav_data.get("level_info", {}).get("current_level", 0)
                                    print(f"已获取用户信息: {cfg['auth']['uname']} (Lv{cfg['auth']['level']})")
                        except Exception as ue:
                            print("获取用户信息轻微告警:", ue)
                        
                        with open(CONFIG_FILE, "w", encoding="utf-8") as cf:
                            json.dump(cfg, cf, ensure_ascii=False, indent=2)
                        
                        print(f"凭证已安全保存到配置文件: {CONFIG_FILE}")
                        print("八千代现已正式绑定您的 B 站账号！")
                        return True
                    else:
                        print("登录响应中未找到 SESSDATA。")
                        return False
        except Exception as e:
            print(f"轮询状态异常: {e}")

    print("登录超时。")
    return False

if __name__ == "__main__":
    start_qr_login()
