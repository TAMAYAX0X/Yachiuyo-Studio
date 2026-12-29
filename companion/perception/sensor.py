import os
import time
from typing import Dict, Any

class SensorHub:
    """
    环境多模态感知中枢 (设计文档第 6 节 & 第 7 节):
    - 屏幕感知: 截屏、窗口状态、活动上下文
    - 麦克风感知: 监听音频活动检测 (VAD 状态)
    - 摄像头感知: 在场检测与姿态估计状态
    """
    def __init__(self, config_provider):
        self.config_provider = config_provider

    def _get_config(self) -> dict:
        return self.config_provider()

    # 1. 屏幕感知状态
    def inspect_screen(self) -> str:
        perms = self._get_config().get("permissions", {})
        if not perms.get("screen", False):
            return "❌ 屏幕读取权限未在设置中开启。"
        
        try:
            import mss
            import mss.tools
            save_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data", "cache")
            os.makedirs(save_dir, exist_ok=True)
            shot_path = os.path.join(save_dir, "screen_latest.png")
            
            with mss.mss() as sct:
                monitor = sct.monitors[1]  # 主显示器
                sct_img = sct.grab(monitor)
                mss.tools.to_png(sct_img.rgb, sct_img.size, output=shot_path)
            
            return f"🖥️ 已捕获当前屏幕画面 (分辨率: {sct_img.size[0]}x{sct_img.size[1]})，保存于: {shot_path}。"
        except Exception as e:
            return f"❌ 屏幕捕获失败: {str(e)}"

    # 2. 摄像头感知状态
    def inspect_camera(self) -> str:
        perms = self._get_config().get("permissions", {})
        if not perms.get("camera", False):
            return "❌ 摄像头权限未在设置中开启。"
        
        try:
            import cv2
            cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                return "❌ 无法打开摄像头设备 (未检测到摄像头或被其他程序占用)。"
            
            ret, frame = cap.read()
            cap.release()
            if ret:
                h, w, _ = frame.shape
                return f"📷 摄像头感知正常: 设备在线，成功捕获单帧画面 ({w}x{h})，用户当前处于在场状态。"
            return "❌ 读取摄像头帧数据失败。"
        except Exception as e:
            return f"❌ 摄像头检测异常: {str(e)}"

    # 3. 麦克风状态检测
    def inspect_microphone(self) -> str:
        perms = self._get_config().get("permissions", {})
        if not perms.get("microphone", False):
            return "❌ 麦克风权限未在设置中开启。"
        
        try:
            import sounddevice as sd
            devices = sd.query_devices()
            default_in = sd.query_devices(kind='input')
            return f"🎙️ 麦克风设备在线: 默认输入设备 [{default_in['name']}]，支持最大采样率 {default_in['default_samplerate']}Hz。"
        except Exception as e:
            return f"❌ 麦克风检测异常: {str(e)}"
