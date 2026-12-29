import os
import subprocess
import threading

def speak_offline(text: str, rate: int = 0, volume: int = 100):
    """
    使用 Windows 原生 PowerShell System.Speech 进行完全离线、免依赖的文本朗读
    text: 要朗读的文本
    rate: 语速 (-10 到 10，默认 0)
    volume: 音量 (0 到 100，默认 100)
    """
    if not text:
        return
    try:
        from companion.voice.sovits import sanitize_tts_text
        text = sanitize_tts_text(text)
    except Exception:
        pass
    if not text:
        return

    # 简单转义双引号和特殊字符
    clean_text = text.replace('"', '""').replace('`', '``').replace('$', '`$')
    ps_cmd = f"""
    Add-Type -AssemblyName System.Speech;
    $s = New-Object System.Speech.Synthesis.SpeechSynthesizer;
    $s.Rate = {rate};
    $s.Volume = {volume};
    $s.Speak("{clean_text}");
    """
    
    def _run():
        CREATE_NO_WINDOW = 0x08000000
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        startupinfo.wShowWindow = subprocess.SW_HIDE
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            creationflags=CREATE_NO_WINDOW,
            startupinfo=startupinfo
        )

    # 在后台独立线程中播放，不阻塞主服务
    t = threading.Thread(target=_run, daemon=True)
    t.start()

def get_installed_system_voices():
    """获取 Windows 系统已安装的 TTS 语音清单"""
    ps_cmd = """
    Add-Type -AssemblyName System.Speech;
    $s = New-Object System.Speech.Synthesis.SpeechSynthesizer;
    foreach ($v in $s.GetInstalledVoices()) {
        Write-Output "$($v.VoiceInfo.Name)|$($v.VoiceInfo.Culture.Name)|$($v.VoiceInfo.Gender)"
    }
    """
    CREATE_NO_WINDOW = 0x08000000
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            creationflags=CREATE_NO_WINDOW
        )
        voices = []
        for line in res.stdout.strip().splitlines():
            parts = line.strip().split("|")
            if len(parts) >= 3:
                voices.append({
                    "name": parts[0],
                    "culture": parts[1],
                    "gender": parts[2]
                })
        return voices
    except Exception:
        return []
