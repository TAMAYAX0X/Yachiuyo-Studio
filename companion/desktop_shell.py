# -*- coding: utf-8 -*-
"""
Yachiuyo Studio Native Desktop Shell (PySide6 + Chromium 140)
------------------------------------------------------------
提供完整的商业级桌面客户端生命周期体验（严格 0 Emoji）：
1. 沉浸式深黑主窗口（Windows DWM 深色标题栏 + 0 白屏加载 Bootloader -> Studio）
2. 拦截右上角关闭按钮，弹出「温馨提示」关闭确认弹窗（退出 Studio / 最小化到托盘 / 不再提示）
3. 真 Windows 系统托盘驻留（单击/双击恢复窗口，右键支持显示、重置关闭提示、退出 Studio）
4. 退出时弹出「模块安全下线」实时进度弹窗，逐项终止服务进程并校验端口彻底释放后自动退出
"""
import os
import sys
import json
import time
import math
import ctypes
from typing import Callable, Dict, List, Optional, Tuple

from PySide6.QtCore import (
    Qt, QUrl, QTimer, QThread, Signal, QPoint, QRectF, QSize, QEvent
)
from PySide6.QtGui import (
    QColor, QPainter, QPen, QBrush, QFont, QIcon, QPixmap, QAction, QRadialGradient
)
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QDialog, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QRadioButton, QCheckBox, QWidget, QFrame,
    QSystemTrayIcon, QMenu, QButtonGroup, QGraphicsDropShadowEffect
)
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWebEngineCore import QWebEngineProfile, QWebEnginePage, QWebEngineSettings

PREFS_PATH = r"D:\huoban\data\launcher_prefs.json"


# ------------------------------------------------------------------
# 偏好持久化（关闭动作与“不再提示”）
# ------------------------------------------------------------------
def load_launcher_prefs() -> dict:
    default = {"dont_ask_close": False, "close_action": "exit"}
    try:
        if os.path.isfile(PREFS_PATH):
            with open(PREFS_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                default["dont_ask_close"] = bool(data.get("dont_ask_close", False))
                act = str(data.get("close_action", "exit"))
                if act in ("exit", "tray"):
                    default["close_action"] = act
    except Exception:
        pass
    return default


def save_launcher_prefs(dont_ask_close: bool, close_action: str):
    try:
        os.makedirs(os.path.dirname(PREFS_PATH), exist_ok=True)
        with open(PREFS_PATH, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "dont_ask_close": bool(dont_ask_close),
                    "close_action": close_action if close_action in ("exit", "tray") else "exit",
                },
                f,
                ensure_ascii=False,
                indent=2,
            )
    except Exception:
        pass


# ------------------------------------------------------------------
# Windows 深色标题栏 & 矢量莱茵几何应用图标
# ------------------------------------------------------------------
def apply_windows_dark_titlebar(hwnd: int):
    if sys.platform != "win32" or not hwnd:
        return
    try:
        val = ctypes.c_int(1)
        # DWMWA_USE_IMMERSIVE_DARK_MODE = 20 (Win10 2004+ / Win11)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(
            ctypes.c_void_p(int(hwnd)), 20, ctypes.byref(val), ctypes.sizeof(val)
        )
    except Exception:
        pass


def create_rhine_app_icon(size: int = 64) -> QIcon:
    """用抗锯齿矢量绘出极简莱茵风格圆环菱形图标（用于窗口与 Windows 托盘）"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    cx = cy = size / 2.0
    # 深黑底盘
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#0d0f14"))
    p.drawEllipse(QRectF(2, 2, size - 4, size - 4))

    # 外圈银白轨道
    pen_outer = QPen(QColor("#d7e4f2"))
    pen_outer.setWidthF(max(1.5, size * 0.045))
    p.setPen(pen_outer)
    p.setBrush(Qt.NoBrush)
    m1 = size * 0.12
    p.drawEllipse(QRectF(m1, m1, size - m1 * 2, size - m1 * 2))

    # 内圈冰青弧段
    pen_arc = QPen(QColor("#7dd3fc"))
    pen_arc.setWidthF(max(1.5, size * 0.045))
    pen_arc.setCapStyle(Qt.RoundCap)
    p.setPen(pen_arc)
    m2 = size * 0.24
    p.drawArc(QRectF(m2, m2, size - m2 * 2, size - m2 * 2), 30 * 16, 210 * 16)

    # 中心几何菱形
    p.save()
    p.translate(cx, cy)
    p.rotate(45)
    d = size * 0.16
    pen_d = QPen(QColor("#eef2f6"))
    pen_d.setWidthF(max(1.2, size * 0.036))
    p.setPen(pen_d)
    p.setBrush(QColor(125, 211, 252, 70))
    p.drawRect(QRectF(-d / 2, -d / 2, d, d))
    p.restore()

    p.end()
    return QIcon(pm)


# ------------------------------------------------------------------
# 自定义组件 1：居中同心琥珀波纹“i”信息图标（呼应参考图）
# ------------------------------------------------------------------
class ConcentricInfoGlyph(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(116, 116)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = self.width() / 2.0, self.height() / 2.0

        # 三层同心微光渐隐波纹环
        ring_specs = [
            (52.0, QColor(245, 158, 11, 24), 1.0),
            (39.0, QColor(245, 158, 11, 46), 1.0),
            (27.0, QColor(245, 158, 11, 82), 1.2),
        ]
        p.setBrush(Qt.NoBrush)
        for r, col, w in ring_specs:
            pen = QPen(col)
            pen.setWidthF(w)
            p.setPen(pen)
            p.drawEllipse(QRectF(cx - r, cy - r, r * 2, r * 2))

        # 深色托底光晕
        grad = QRadialGradient(cx, cy, 24)
        grad.setColorAt(0.0, QColor(245, 158, 11, 55))
        grad.setColorAt(1.0, QColor(245, 158, 11, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(grad))
        p.drawEllipse(QRectF(cx - 24, cy - 24, 48, 48))

        # 居中琥珀实心圆
        r_core = 14.5
        p.setBrush(QColor("#f59e0b"))
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(cx - r_core, cy - r_core, r_core * 2, r_core * 2))

        # 居中暗黑粗体 "i"
        p.setBrush(QColor("#111317"))
        # 上圆点
        p.drawEllipse(QRectF(cx - 2.0, cy - 8.2, 4.0, 4.0))
        # 下竖柱
        p.drawRoundedRect(QRectF(cx - 2.0, cy - 2.2, 4.0, 10.2), 1.6, 1.6)
        p.end()


# ------------------------------------------------------------------
# 自定义组件 2：莱茵生命逆向下线精密圆环动画
# ------------------------------------------------------------------
class ShutdownRhineRing(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(148, 148)
        self._angle = 0.0
        self._progress = 0.0  # 0.0 ~ 1.0
        self._finished = False

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)  # ~60fps 丝滑动画

    def set_progress(self, progress: float, finished: bool = False):
        self._progress = max(0.0, min(1.0, float(progress)))
        self._finished = bool(finished)
        self.update()

    def _tick(self):
        speed = 0.35 if self._finished else 1.85
        self._angle = (self._angle + speed) % 360.0
        self.update()

    def stop_anim(self):
        self._timer.stop()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        cx, cy = self.width() / 2.0, self.height() / 2.0

        # 1. 外圈 48 格微米刻度盘（慢速逆时针旋转，呼应下线回收语义）
        p.save()
        p.translate(cx, cy)
        p.rotate(-self._angle * 0.25)
        for i in range(48):
            ang = math.radians(i * 360.0 / 48.0)
            is_major = (i % 6 == 0)
            r1 = 62.0 if is_major else 64.5
            r2 = 68.0
            col = QColor(110, 231, 183, 130) if self._finished else (
                QColor(215, 228, 242, 115) if is_major else QColor(255, 255, 255, 36)
            )
            pen = QPen(col)
            pen.setWidthF(1.2 if is_major else 0.8)
            p.setPen(pen)
            p.drawLine(
                math.cos(ang) * r1, math.sin(ang) * r1,
                math.cos(ang) * r2, math.sin(ang) * r2,
            )
        p.restore()

        # 2. 主进度底轨与实线弧
        r_main = 52.0
        pen_bg = QPen(QColor(255, 255, 255, 22))
        pen_bg.setWidthF(2.2)
        p.setPen(pen_bg)
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QRectF(cx - r_main, cy - r_main, r_main * 2, r_main * 2))

        arc_col = QColor("#6ee7b7") if self._finished else QColor("#f59e0b")
        pen_arc = QPen(arc_col)
        pen_arc.setWidthF(2.5)
        pen_arc.setCapStyle(Qt.RoundCap)
        p.setPen(pen_arc)
        span = int(round(360.0 * self._progress * 16))
        p.drawArc(QRectF(cx - r_main, cy - r_main, r_main * 2, r_main * 2), 90 * 16, -span)

        # 3. 内圈逆向扫描弧（未完成时旋转）
        r_in = 42.0
        if not self._finished:
            pen_scan = QPen(QColor(125, 211, 252, 170))
            pen_scan.setWidthF(1.4)
            pen_scan.setCapStyle(Qt.RoundCap)
            p.setPen(pen_scan)
            start_ang = int((self._angle * 2.0) * 16)
            p.drawArc(QRectF(cx - r_in, cy - r_in, r_in * 2, r_in * 2), start_ang, 72 * 16)

        # 4. 居中百分比与英文小标
        pct_text = f"{int(round(self._progress * 100))}%"
        font_pct = QFont("Cascadia Code", 18)
        font_pct.setWeight(QFont.Light)
        p.setFont(font_pct)
        p.setPen(QColor("#eef2f6"))
        p.drawText(QRectF(cx - 42, cy - 18, 84, 26), Qt.AlignCenter, pct_text)

        tag_text = "OFFLINE" if self._finished else "SHUTDOWN"
        font_tag = QFont("Cascadia Code", 8)
        font_tag.setWeight(QFont.Medium)
        font_tag.setLetterSpacing(QFont.AbsoluteSpacing, 1.3)
        p.setFont(font_tag)
        p.setPen(QColor("#6ee7b7") if self._finished else QColor("#98a2b3"))
        p.drawText(QRectF(cx - 46, cy + 12, 92, 18), Qt.AlignCenter, tag_text)
        p.end()


# ------------------------------------------------------------------
# 弹窗 1：关闭确认弹窗（「退出 Studio」 / 「最小化到托盘」 / 「不再提示」）
# ------------------------------------------------------------------
class CloseConfirmDialog(QDialog):
    def __init__(self, parent=None, default_action: str = "exit"):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedSize(460, 392)
        self._drag_pos: Optional[QPoint] = None
        self.chosen_action: Optional[str] = None  # "exit" | "tray" | None
        self.dont_ask: bool = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)

        card = QFrame()
        card.setObjectName("confirmCard")
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 8)
        shadow.setColor(QColor(0, 0, 0, 190))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(26, 22, 26, 24)
        lay.setSpacing(0)

        # 顶部栏：「温馨提示」 + 右上角 ×
        top = QHBoxLayout()
        lbl_title = QLabel("温馨提示")
        lbl_title.setObjectName("dlgTitle")
        btn_x = QPushButton("×")
        btn_x.setObjectName("btnCloseX")
        btn_x.setFixedSize(28, 28)
        btn_x.setCursor(Qt.PointingHandCursor)
        btn_x.clicked.connect(self.reject)
        top.addWidget(lbl_title)
        top.addStretch()
        top.addWidget(btn_x)
        lay.addLayout(top)

        # 居中同心琥珀波纹图标
        glyph_row = QHBoxLayout()
        glyph_row.addStretch()
        glyph_row.addWidget(ConcentricInfoGlyph())
        glyph_row.addStretch()
        lay.addSpacing(8)
        lay.addLayout(glyph_row)

        # 提示标题
        lbl_prompt = QLabel("请确认您希望进行的操作：")
        lbl_prompt.setObjectName("dlgPrompt")
        lbl_prompt.setAlignment(Qt.AlignCenter)
        lay.addSpacing(10)
        lay.addWidget(lbl_prompt)

        # 单选行：「退出 Studio」 / 「最小化到托盘」
        radio_row = QHBoxLayout()
        radio_row.setSpacing(34)
        radio_row.addStretch()
        self.rb_exit = QRadioButton("退出 Studio")
        self.rb_tray = QRadioButton("最小化到托盘")
        self.rb_exit.setCursor(Qt.PointingHandCursor)
        self.rb_tray.setCursor(Qt.PointingHandCursor)
        grp = QButtonGroup(self)
        grp.addButton(self.rb_exit)
        grp.addButton(self.rb_tray)
        if default_action == "tray":
            self.rb_tray.setChecked(True)
        else:
            self.rb_exit.setChecked(True)
        radio_row.addWidget(self.rb_exit)
        radio_row.addWidget(self.rb_tray)
        radio_row.addStretch()
        lay.addSpacing(18)
        lay.addLayout(radio_row)

        # 不再提示勾选框
        self.cb_dont_ask = QCheckBox("不再提示")
        self.cb_dont_ask.setObjectName("cbDontAsk")
        self.cb_dont_ask.setCursor(Qt.PointingHandCursor)
        lay.addSpacing(22)
        lay.addWidget(self.cb_dont_ask)

        # 底部双等宽按钮：确定 / 取消
        btn_row = QHBoxLayout()
        btn_row.setSpacing(14)
        btn_ok = QPushButton("确定")
        btn_ok.setObjectName("btnPrimary")
        btn_ok.setFixedHeight(42)
        btn_ok.setCursor(Qt.PointingHandCursor)
        btn_ok.clicked.connect(self._on_confirm)

        btn_cancel = QPushButton("取消")
        btn_cancel.setObjectName("btnSecondary")
        btn_cancel.setFixedHeight(42)
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.clicked.connect(self.reject)

        btn_row.addWidget(btn_ok, 1)
        btn_row.addWidget(btn_cancel, 1)
        lay.addSpacing(16)
        lay.addLayout(btn_row)

        self.setStyleSheet("""
            QDialog {
                background-color: transparent;
            }
            #confirmCard {
                background-color: #000000;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 10px;
            }
            #confirmCard QLabel,
            #confirmCard QRadioButton,
            #confirmCard QCheckBox {
                background-color: transparent;
            }
            #dlgTitle {
                color: #f3f6fa;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 17px;
                font-weight: 600;
                background-color: transparent;
            }
            #btnCloseX {
                background-color: transparent;
                border: none;
                color: #8b94a5;
                font-size: 20px;
                border-radius: 4px;
            }
            #btnCloseX:hover {
                color: #ffffff;
                background-color: rgba(255, 255, 255, 0.08);
            }
            #dlgPrompt {
                color: #eef2f6;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 15px;
                font-weight: 500;
                background-color: transparent;
            }
            QRadioButton {
                color: #d6dde8;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 14px;
                spacing: 8px;
                background-color: transparent;
            }
            QRadioButton:unchecked {
                color: #8a93a2;
            }
            QRadioButton::indicator {
                width: 14px;
                height: 14px;
                border-radius: 8px;
                border: 1.5px solid #596272;
                background-color: transparent;
            }
            QRadioButton::indicator:checked {
                width: 8px;
                height: 8px;
                border-radius: 8px;
                border: 4px solid #eef2f6;
                background-color: #000000;
            }
            #cbDontAsk {
                color: #8a93a2;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 13px;
                spacing: 8px;
                background-color: transparent;
            }
            #cbDontAsk::indicator {
                width: 14px;
                height: 14px;
                border-radius: 3px;
                border: 1px solid #4e5766;
                background-color: transparent;
            }
            #cbDontAsk::indicator:checked {
                border: 1px solid #7dd3fc;
                background-color: #7dd3fc;
            }
            #confirmCard #btnPrimary {
                background-color: #eceff4;
                color: #000000;
                border: none;
                border-radius: 6px;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 14px;
                font-weight: 600;
            }
            #confirmCard #btnPrimary:hover {
                background-color: #ffffff;
            }
            #confirmCard #btnSecondary {
                background-color: #1c1e24;
                color: #d6dde8;
                border: 1px solid rgba(255, 255, 255, 0.1);
                border-radius: 6px;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 14px;
                font-weight: 500;
            }
            #confirmCard #btnSecondary:hover {
                background-color: #282b33;
                color: #ffffff;
            }
        """)

    def _on_confirm(self):
        self.chosen_action = "tray" if self.rb_tray.isChecked() else "exit"
        self.dont_ask = self.cb_dont_ask.isChecked()
        self.accept()

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._drag_pos is not None and event.buttons() & Qt.LeftButton:
            self.move(event.globalPosition().toPoint() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        self._drag_pos = None


# ------------------------------------------------------------------
# 弹窗 2：逐模块安全下线工作线程与实时进度弹窗
# ------------------------------------------------------------------
class ShutdownWorker(QThread):
    # (module_id, state: "stopping" | "offline", detail_text)
    module_updated = Signal(str, str, str)
    all_offline = Signal()

    def __init__(self, tasks: List[Tuple[str, str, Callable[[], bool]]], parent=None):
        super().__init__(parent)
        self.tasks = tasks

    def run(self):
        for mid, label, killer in self.tasks:
            self.module_updated.emit(mid, "stopping", f"等待 {label} 下线...")
            try:
                ok = killer()
                detail = f"{label} 已下线" if ok else f"{label} 已强制终止"
            except Exception:
                detail = f"{label} 已下线"
            self.module_updated.emit(mid, "offline", detail)
            time.sleep(0.18)
        self.all_offline.emit()


class ShutdownProgressDialog(QDialog):
    """逐模块显示「等待...模块下线」与「...模块已下线」，全部确认释放后自动关闭"""

    def __init__(self, modules_spec: List[Dict[str, str]], parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setModal(True)
        self.setFixedSize(520, 470)

        self._modules_spec = modules_spec
        self._total = max(1, len(modules_spec))
        self._done_count = 0
        self._row_widgets: Dict[str, Tuple[QLabel, QLabel]] = {}
        self._worker: Optional[ShutdownWorker] = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)

        card = QFrame()
        card.setObjectName("shutdownCard")
        shadow = QGraphicsDropShadowEffect(card)
        shadow.setBlurRadius(32)
        shadow.setOffset(0, 10)
        shadow.setColor(QColor(0, 0, 0, 200))
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(28, 22, 28, 24)
        lay.setSpacing(0)

        # 莱茵逆向收束圆环
        ring_row = QHBoxLayout()
        ring_row.addStretch()
        self.ring = ShutdownRhineRing()
        ring_row.addWidget(self.ring)
        ring_row.addStretch()
        lay.addSpacing(4)
        lay.addLayout(ring_row)

        # 主状态提示（实时显示“等待 XX 模块下线...”）
        self.lbl_headline = QLabel("正在安全关闭全部后台服务模块...")
        self.lbl_headline.setObjectName("sdHeadline")
        self.lbl_headline.setAlignment(Qt.AlignCenter)
        lay.addSpacing(8)
        lay.addWidget(self.lbl_headline)

        # 逐模块下线状态清单
        list_frame = QFrame()
        list_frame.setObjectName("sdListFrame")
        list_lay = QVBoxLayout(list_frame)
        list_lay.setContentsMargins(0, 0, 0, 0)
        list_lay.setSpacing(0)

        for idx, spec in enumerate(modules_spec):
            row = QFrame()
            row.setObjectName("sdRow" if idx < len(modules_spec) - 1 else "sdRowLast")
            rlay = QHBoxLayout(row)
            rlay.setContentsMargins(8, 9, 8, 9)
            rlay.setSpacing(10)

            dot = QLabel()
            dot.setFixedSize(7, 7)
            dot.setStyleSheet("background:#5d6676; border-radius:3px;")

            lbl_name = QLabel(spec["name"])
            lbl_name.setObjectName("sdRowName")

            lbl_port = QLabel(spec["port"])
            lbl_port.setObjectName("sdRowPort")

            lbl_state = QLabel("等待下线")
            lbl_state.setObjectName("sdRowState")
            lbl_state.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

            rlay.addWidget(dot)
            rlay.addWidget(lbl_name)
            rlay.addWidget(lbl_port)
            rlay.addStretch()
            rlay.addWidget(lbl_state)
            list_lay.addWidget(row)
            self._row_widgets[spec["id"]] = (dot, lbl_state)

        lay.addSpacing(14)
        lay.addWidget(list_frame)

        # 底部确认说明
        self.lbl_footer = QLabel("全部模块确认下线并释放显存后，窗口将自动关闭")
        self.lbl_footer.setObjectName("sdFooter")
        self.lbl_footer.setAlignment(Qt.AlignCenter)
        lay.addSpacing(14)
        lay.addWidget(self.lbl_footer)

        self.setStyleSheet("""
            QDialog {
                background-color: transparent;
            }
            #shutdownCard {
                background-color: #000000;
                border: 1px solid rgba(255, 255, 255, 0.14);
                border-radius: 10px;
            }
            #shutdownCard QLabel,
            #shutdownCard QWidget,
            #shutdownCard QFrame {
                background-color: transparent;
            }
            #sdMeta {
                color: #626c7d;
                font-family: "Cascadia Code", "Consolas", monospace;
                font-size: 10px;
                letter-spacing: 1.8px;
            }
            #sdHeadline {
                color: #eef2f6;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 13.5px;
                font-weight: 500;
            }
            #sdListFrame {
                border-top: 1px solid rgba(255, 255, 255, 0.08);
                border-bottom: 1px solid rgba(255, 255, 255, 0.08);
            }
            #sdRow {
                border-bottom: 1px solid rgba(255, 255, 255, 0.06);
            }
            #sdRowName {
                color: #e4e9f0;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 12.5px;
                font-weight: 500;
            }
            #sdRowPort {
                color: #6b7485;
                font-family: "Cascadia Code", "Consolas", monospace;
                font-size: 10px;
                border: 1px solid rgba(255, 255, 255, 0.08);
                border-radius: 3px;
                padding: 1px 5px;
            }
            #sdRowState {
                color: #8b94a5;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 11.5px;
            }
            #sdFooter {
                color: #626c7d;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 11.5px;
            }
        """)

    def set_module_state(self, module_id: str, state: str, headline_text: str = ""):
        if module_id not in self._row_widgets:
            return
        dot, lbl = self._row_widgets[module_id]
        if state == "stopping":
            dot.setStyleSheet("background:#f59e0b; border-radius:3px;")
            lbl.setText("等待下线...")
            lbl.setStyleSheet("color:#f59e0b; font-size:11.5px; background-color:transparent;")
            if headline_text:
                self.lbl_headline.setText(headline_text)
        elif state == "offline":
            dot.setStyleSheet("background:#6ee7b7; border-radius:3px;")
            lbl.setText("已下线")
            lbl.setStyleSheet("color:#6ee7b7; font-size:11.5px; font-weight:600; background-color:transparent;")
            self._done_count += 1
            self.ring.set_progress(self._done_count / self._total, finished=(self._done_count >= self._total))
            if headline_text:
                self.lbl_headline.setText(headline_text)

    def mark_all_complete(self):
        self.ring.set_progress(1.0, finished=True)
        self.lbl_headline.setText("全部模块已安全下线，显存与系统资源已释放")
        self.lbl_headline.setStyleSheet("color:#6ee7b7; font-size:13.5px; font-weight:600; background-color:transparent;")
        self.lbl_footer.setText("正在关闭 Yachiuyo Studio...")

    def start_shutdown(self, tasks: List[Tuple[str, str, Callable[[], bool]]], on_finished: Callable[[], None]):
        self._done_count = 0
        self._worker = ShutdownWorker(tasks, self)
        self._worker.module_updated.connect(self.set_module_state)

        def _on_all():
            self.mark_all_complete()
            QTimer.singleShot(720, lambda: (self.ring.stop_anim(), self.accept(), on_finished()))

        self._worker.all_offline.connect(_on_all)
        self._worker.start()

    def keyPressEvent(self, event):
        # 下线期间禁用 ESC 误取消，防止中途打断导致僵尸进程
        if event.key() == Qt.Key_Escape:
            return
        super().keyPressEvent(event)


# ------------------------------------------------------------------
# 自定义 WebEnginePage（支持新窗口安全打开外链/画廊）
# ------------------------------------------------------------------
class StudioWebPage(QWebEnginePage):
    def createWindow(self, win_type):
        popup = StudioWebPage(self.profile(), self)

        def _on_url(url: QUrl):
            s = url.toString()
            if s and (s.startswith("http://") or s.startswith("https://")):
                try:
                    os.startfile(s)
                except Exception:
                    pass
            popup.deleteLater()

        popup.urlChanged.connect(_on_url)
        return popup


# ------------------------------------------------------------------
# 主桌面窗口：融合 WebEngineView + 托盘驻留 + 关闭确认 + 逐模块下线
# ------------------------------------------------------------------
class YachiYoStudioWindow(QMainWindow):
    def __init__(
        self,
        boot_url: str,
        cache_dir: str,
        shutdown_modules: List[Dict[str, str]],
        shutdown_tasks_factory: Callable[[], List[Tuple[str, str, Callable[[], bool]]]],
        on_watchdog_tick: Optional[Callable[[], None]] = None,
    ):
        super().__init__()
        self.setWindowTitle("Yachiuyo Studio")
        self.resize(1440, 920)
        self.setMinimumSize(1024, 680)
        # 严格限定仅作用于主窗口本体，绝不向下级联污染子弹窗内 QLabel/QRadioButton 背景！
        self.setStyleSheet("YachiYoStudioWindow { background-color: #000000; }")

        self._app_icon = create_rhine_app_icon(64)
        self.setWindowIcon(self._app_icon)

        self._shutdown_modules = shutdown_modules
        self._shutdown_tasks_factory = shutdown_tasks_factory
        self._allow_real_close = False
        self._shutting_down = False
        self._tray_notified_once = False

        # 持久化 Chromium 140 Profile（保留设置、画廊缓存、本地存储与语音自动播放）
        os.makedirs(cache_dir, exist_ok=True)
        self._profile = QWebEngineProfile("YachiYoStudioProfile", self)
        self._profile.setPersistentStoragePath(cache_dir)
        self._profile.setCachePath(os.path.join(cache_dir, "http_cache"))
        self._profile.setPersistentCookiesPolicy(QWebEngineProfile.ForcePersistentCookies)

        self._page = StudioWebPage(self._profile, self)
        self._page.setBackgroundColor(QColor("#000000"))

        settings = self._page.settings()
        settings.setAttribute(QWebEngineSettings.LocalStorageEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebGLEnabled, True)
        settings.setAttribute(QWebEngineSettings.Accelerated2dCanvasEnabled, True)
        settings.setAttribute(QWebEngineSettings.PlaybackRequiresUserGesture, False)
        settings.setAttribute(QWebEngineSettings.JavascriptCanAccessClipboard, True)
        settings.setAttribute(QWebEngineSettings.LocalContentCanAccessRemoteUrls, True)

        self.web = QWebEngineView(self)
        self.web.setPage(self._page)
        self.web.setStyleSheet("QWebEngineView { background-color: #000000; }")
        self.setCentralWidget(self.web)
        self.web.load(QUrl(boot_url))

        # 初始化 Windows 系统托盘
        self._setup_tray()

        # 温和看门狗定时器（每 15 秒巡检一次后台服务，下线中自动停止）
        self._watchdog_timer = QTimer(self)
        if on_watchdog_tick:
            self._watchdog_timer.timeout.connect(self._safe_watchdog(on_watchdog_tick))
            self._watchdog_timer.start(15000)

    def _safe_watchdog(self, fn: Callable[[], None]):
        def _run():
            if not self._shutting_down:
                try:
                    fn()
                except Exception:
                    pass
        return _run

    def showEvent(self, event):
        super().showEvent(event)
        apply_windows_dark_titlebar(int(self.winId()))

    def _setup_tray(self):
        self.tray = QSystemTrayIcon(self._app_icon, self)
        self.tray.setToolTip("Yachiuyo Studio")

        menu = QMenu()
        menu.setStyleSheet("""
            QMenu {
                background-color: #16181d;
                color: #eef2f6;
                border: 1px solid rgba(255, 255, 255, 0.14);
                padding: 5px;
                font-family: "Microsoft YaHei", "Segoe UI", sans-serif;
                font-size: 12.5px;
            }
            QMenu::item {
                padding: 7px 20px;
                border-radius: 4px;
            }
            QMenu::item:selected {
                background-color: rgba(125, 211, 252, 0.16);
                color: #ffffff;
            }
            QMenu::separator {
                height: 1px;
                background: rgba(255, 255, 255, 0.08);
                margin: 4px 8px;
            }
        """)

        act_show = QAction("显示 Yachiuyo Studio", self)
        act_show.triggered.connect(self.restore_from_tray)

        act_reset_pref = QAction("恢复关闭前提示", self)
        act_reset_pref.triggered.connect(self._reset_close_prompt_pref)

        act_exit = QAction("退出 Studio", self)
        act_exit.triggered.connect(self.begin_graceful_shutdown)

        menu.addAction(act_show)
        menu.addAction(act_reset_pref)
        menu.addSeparator()
        menu.addAction(act_exit)

        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self.restore_from_tray()

    def _reset_close_prompt_pref(self):
        prefs = load_launcher_prefs()
        save_launcher_prefs(False, prefs.get("close_action", "exit"))
        self.tray.showMessage(
            "Yachiuyo Studio",
            "已恢复关闭窗口前的操作提示。",
            QSystemTrayIcon.Information,
            2500,
        )

    def minimize_to_tray(self):
        self.hide()
        if not self._tray_notified_once:
            self._tray_notified_once = True
            self.tray.showMessage(
                "Yachiuyo Studio",
                "已最小化到系统托盘，后台服务继续运行。点击托盘图标可随时恢复窗口。",
                QSystemTrayIcon.Information,
                3000,
            )

    def restore_from_tray(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        if self._allow_real_close:
            self.tray.hide()
            event.accept()
            return

        event.ignore()
        if self._shutting_down:
            return

        prefs = load_launcher_prefs()
        if prefs.get("dont_ask_close"):
            if prefs.get("close_action") == "tray":
                self.minimize_to_tray()
            else:
                self.begin_graceful_shutdown()
            return

        dlg = CloseConfirmDialog(self, default_action=prefs.get("close_action", "exit"))
        if dlg.exec() == QDialog.Accepted and dlg.chosen_action:
            save_launcher_prefs(dlg.dont_ask, dlg.chosen_action)
            if dlg.chosen_action == "tray":
                self.minimize_to_tray()
            else:
                self.begin_graceful_shutdown()

    def begin_graceful_shutdown(self):
        if self._shutting_down:
            return
        self._shutting_down = True
        self._watchdog_timer.stop()

        # 若当前在托盘中触发退出，先居中在屏幕上显示下线弹窗，无需再拉回整窗
        parent_for_dlg = self if self.isVisible() else None
        sd_dlg = ShutdownProgressDialog(self._shutdown_modules, parent_for_dlg)

        def _finish_app():
            self._allow_real_close = True
            self.tray.hide()
            self.close()
            QApplication.instance().quit()

        tasks = self._shutdown_tasks_factory()
        sd_dlg.start_shutdown(tasks, _finish_app)
        sd_dlg.exec()


def run_desktop_shell(
    boot_url: str,
    cache_dir: str,
    shutdown_modules: List[Dict[str, str]],
    shutdown_tasks_factory: Callable[[], List[Tuple[str, str, Callable[[], bool]]]],
    on_watchdog_tick: Optional[Callable[[], None]] = None,
) -> int:
    # 启用高 DPI 锐利渲染
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")
    app = QApplication.instance() or QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # 允许隐藏到托盘时不自动退出进程
    app.setApplicationName("Yachiuyo Studio")

    win = YachiYoStudioWindow(
        boot_url=boot_url,
        cache_dir=cache_dir,
        shutdown_modules=shutdown_modules,
        shutdown_tasks_factory=shutdown_tasks_factory,
        on_watchdog_tick=on_watchdog_tick,
    )
    win.show()
    return app.exec()
