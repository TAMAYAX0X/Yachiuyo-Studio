#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os
import sys
import time
import socket
import subprocess
import urllib.request
from datetime import datetime

# ---------------------------------------------------------
# 1. 工作目录锁定与 Python 环境自适应守护
# ---------------------------------------------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE_DIR)

TARGET_PY = sys.executable
if False and os.path.exists(TARGET_PY):
    flags = 0x08000000  # CREATE_NO_WINDOW
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    subprocess.Popen(
        [TARGET_PY, os.path.abspath(__file__)] + sys.argv[1:],
        cwd=BASE_DIR,
        creationflags=flags,
        startupinfo=startupinfo
    )
    sys.exit(0)

LAUNCHER_LOG = os.path.join(BASE_DIR, "launcher.log")

# 全局进程与熔断注册表：彻底杜绝重复拉起进程炸弹
SERVICES = {
    "bridge":  {"proc": None, "port": 18999, "last_start": 0.0, "cooldown": 15.0, "fails": 0, "max_fails": 3, "tripped": False},
    "sovits":  {"proc": None, "port": 9880,  "last_start": 0.0, "cooldown": 50.0, "fails": 0, "max_fails": 3, "tripped": False},
    "comfyui": {"proc": None, "port": 8188,  "last_start": 0.0, "cooldown": 50.0, "fails": 0, "max_fails": 3, "tripped": False},
}

def log(msg: str):
    try:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(LAUNCHER_LOG, "a", encoding="utf-8") as f:
            f.write(f"[{now}] {msg}\n")
    except Exception:
        pass

def is_port_in_use(port: int) -> bool:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(0.4)
            return s.connect_ex(('127.0.0.1', port)) == 0
    except Exception:
        return False

def is_service_alive_or_starting(name: str) -> bool:
    """只要端口已就绪、或者由本启动器拉起的子进程仍存活、或者仍在冷启动冷却期内，一律不重复拉起"""
    svc = SERVICES[name]
    if is_port_in_use(svc["port"]):
        svc["fails"] = 0
        return True
    proc = svc["proc"]
    if proc is not None and proc.poll() is None:
        return True
    now = time.time()
    if svc["last_start"] > 0 and (now - svc["last_start"]) < svc["cooldown"]:
        return True
    return False

def record_crash_if_exited(name: str) -> bool:
    """若进程已异常退出则计数，连续失败达上限自动熔断防止死循环卡死电脑"""
    svc = SERVICES[name]
    proc = svc["proc"]
    if proc is not None and proc.poll() is not None:
        code = proc.returncode
        svc["proc"] = None
        if not is_port_in_use(svc["port"]):
            svc["fails"] += 1
            log(f"警告: 服务 [{name}] 已退出 (code={code})，连续失败 {svc['fails']}/{svc['max_fails']} 次")
            if svc["fails"] >= svc["max_fails"]:
                svc["tripped"] = True
                log(f"熔断保护触发: 服务 [{name}] 连续失败达上限，已停止自动重启以保护系统稳定！")
                return True
    return svc["tripped"]

def get_py310_exec():
    py_dir = os.path.dirname(sys.executable)
    py_exe = os.path.join(py_dir, "python.exe")
    return py_exe if os.path.exists(py_exe) else sys.executable

def _spawn_hidden(cmd, cwd, env, log_path):
    flags = 0x08000000  # CREATE_NO_WINDOW
    startupinfo = subprocess.STARTUPINFO()
    startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    startupinfo.wShowWindow = subprocess.SW_HIDE
    with open(log_path, "a", encoding="utf-8", errors="ignore") as lf:
        return subprocess.Popen(
            cmd,
            creationflags=flags,
            startupinfo=startupinfo,
            cwd=cwd,
            env=env,
            stdout=lf,
            stderr=subprocess.STDOUT
        )

def start_backend_bridge():
    """启动伴侣管理端 18999 端口网关"""
    if SERVICES["bridge"]["tripped"] or is_service_alive_or_starting("bridge"):
        return

    bridge_script = os.path.abspath(os.path.join(BASE_DIR, "companion", "bridge.py"))
    py_exec = get_py310_exec()
    log_path = os.path.join(BASE_DIR, "bridge_service.log")

    log("正在静默拉起伴侣网关 (18999)...")
    SERVICES["bridge"]["last_start"] = time.time()
    proc = _spawn_hidden([py_exec, bridge_script], BASE_DIR, os.environ.copy(), log_path)
    SERVICES["bridge"]["proc"] = proc
    log(f"网关进程已创建 (PID: {proc.pid})")

    for _ in range(30):
        if is_port_in_use(18999):
            log("网关服务 (18999) 端口已成功就绪！")
            break
        if proc.poll() is not None:
            break
        time.sleep(0.25)

def start_sovits_engine():
    """静默拉起 GPT-SoVITS V2 本地推理服务 (9880 端口，合理限制 12 线程防系统卡顿)"""
    if SERVICES["sovits"]["tripped"] or is_service_alive_or_starting("sovits"):
        return

    gpt_root = os.path.abspath(os.path.join(BASE_DIR, "GPT-SoVITS"))
    api_script = os.path.join(gpt_root, "api_v2.py")
    config_path = os.path.join(gpt_root, "GPT_SoVITS", "configs", "tts_infer.yaml")
    if not os.path.exists(api_script):
        log("未找到 GPT-SoVITS api_v2.py，跳过拉起")
        SERVICES["sovits"]["tripped"] = True
        return

    py_exec = get_py310_exec()
    env = os.environ.copy()
    # 限制为 12 线程：兼顾极速推理与桌面流畅度，避免吃满全部逻辑核拖卡系统
    env["TORCH_NUM_THREADS"] = "12"
    env["OMP_NUM_THREADS"] = "12"
    env["MKL_NUM_THREADS"] = "12"
    env["PYTHONUNBUFFERED"] = "1"

    cmd = [py_exec, api_script, "-a", "127.0.0.1", "-p", "9880", "-c", config_path]
    log_path = os.path.join(BASE_DIR, "sovits_service.log")

    log("正在静默拉起 GPT-SoVITS 推理服务 (9880, 12 线程平衡加速)...")
    SERVICES["sovits"]["last_start"] = time.time()
    proc = _spawn_hidden(cmd, gpt_root, env, log_path)
    SERVICES["sovits"]["proc"] = proc
    log(f"GPT-SoVITS 进程已拉起 (PID: {proc.pid})，后台异步加载权重中...")

def start_comfyui_engine():
    """静默拉起 ComfyUI + SDXL 绘图推理引擎 (8188 端口，严格单实例防进程炸弹)"""
    if SERVICES["comfyui"]["tripped"] or is_service_alive_or_starting("comfyui"):
        return

    comfy_dir = r"D:\ComfyUI"
    main_py = os.path.join(comfy_dir, "main.py")
    venv_py = os.path.join(comfy_dir, ".venv", "Scripts", "python.exe")
    if not os.path.exists(main_py) or not os.path.exists(venv_py):
        log("未找到 ComfyUI 环境，跳过拉起")
        SERVICES["comfyui"]["tripped"] = True
        return

    env = os.environ.copy()
    env["UV_LINK_MODE"] = "copy"
    # 防止多核 APU 上 OpenBLAS 默认开 32 线程缓冲区吃爆 Windows 虚拟提交内存
    env["OPENBLAS_NUM_THREADS"] = "1"
    env["OMP_NUM_THREADS"] = "2"
    env["MKL_NUM_THREADS"] = "1"

    cmd = [
        venv_py,
        main_py,
        "--listen", "127.0.0.1",
        "--port", "8188",
        "--disable-auto-launch",
        "--preview-method", "auto"
    ]
    log_path = os.path.join(comfy_dir, "comfyui_service.log")

    log("正在静默拉起 ComfyUI (8188, AMD ROCm SDXL 绘图引擎)...")
    SERVICES["comfyui"]["last_start"] = time.time()
    proc = _spawn_hidden(cmd, comfy_dir, env, log_path)
    SERVICES["comfyui"]["proc"] = proc
    log(f"ComfyUI 进程已拉起 (PID: {proc.pid})，后台异步初始化中...")

def kill_pid_tree(pid: int):
    if not pid or pid <= 0:
        return
    try:
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            creationflags=0x08000000,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5
        )
    except Exception:
        pass

def kill_process_by_port(port: int):
    """根据端口号静默极速终止占用该端口的后台进程树（无窗口、无 PowerShell 启动开销）"""
    try:
        out = subprocess.check_output(
            ["netstat", "-ano", "-p", "TCP"],
            creationflags=0x08000000,
            text=True,
            errors="ignore",
            timeout=5
        )
        pids = set()
        token = f":{port} "
        for line in out.splitlines():
            if token in line and "LISTENING" in line:
                parts = line.split()
                if parts and parts[-1].isdigit():
                    pid = int(parts[-1])
                    if pid > 0 and pid != os.getpid():
                        pids.add(pid)
        for pid in pids:
            log(f"正在级联终止端口 {port} 对应的后台进程树 (PID: {pid})...")
            kill_pid_tree(pid)
    except Exception as e:
        log(f"终止端口 {port} 进程异常: {e}")

def stop_single_service(name: str, ports, timeout: float = 8.0) -> bool:
    """逐个安全下线指定模块，并轮询确认端口彻底释放，杜绝僵尸进程占用电脑资源"""
    if name in SERVICES:
        proc = SERVICES[name]["proc"]
        if proc is not None and proc.poll() is None:
            log(f"正在下线注册子进程 [{name}] (PID: {proc.pid})...")
            kill_pid_tree(proc.pid)
        SERVICES[name]["proc"] = None

    for port in ports:
        if is_port_in_use(port):
            kill_process_by_port(port)

    t0 = time.time()
    while time.time() - t0 < timeout:
        if all(not is_port_in_use(p) for p in ports):
            log(f"模块 [{name}] 已确认彻底下线，端口 {ports} 全部释放。")
            return True
        time.sleep(0.2)

    # 超时前再补刀一次
    for port in ports:
        if is_port_in_use(port):
            kill_process_by_port(port)
    return all(not is_port_in_use(p) for p in ports)

def shutdown_all_services():
    """彻底关闭所有关联后台服务（进程句柄 + 端口双重清理，0 僵尸进程残留）"""
    log("=== 开始级联关闭所有后台服务 ===")
    stop_single_service("comfyui", [8188])
    stop_single_service("sovits", [9880])
    stop_single_service("clash", [17899, 19099])
    stop_single_service("bridge", [18999])
    log("=== 所有后台服务已全部干净关闭（含八千代内嵌隔离代理），显存与内存已彻底释放 ===")

def launch_desktop(target_url: str = None):
    html_path = os.path.abspath(os.path.join(BASE_DIR, "studio", "assets", "index.html"))
    edge_path = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
    chrome_path = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

    target_browser = None
    if os.path.exists(edge_path):
        target_browser = edge_path
    elif os.path.exists(chrome_path):
        target_browser = chrome_path

    if not target_url:
        target_url = "http://127.0.0.1:18999/" if is_port_in_use(18999) else f"file:///{html_path.replace(os.sep, '/')}"
    log(f"正在唤起桌面应用工作台: {target_url}")

    if target_browser:
        profile_dir = os.path.abspath(os.path.join(BASE_DIR, "cache", "edge_studio_profile"))
        os.makedirs(profile_dir, exist_ok=True)
        cmd = [
            target_browser,
            f"--app={target_url}",
            f"--user-data-dir={profile_dir}",
            "--no-first-run",
            "--no-default-browser-check",
            "--window-size=1440,920",
            "--allow-file-access-from-files"
        ]
        return subprocess.Popen(cmd)
    else:
        os.startfile(target_url)
        return None

if __name__ == "__main__":
    import ctypes
    # 屏蔽子进程可能触发的 Windows 临界错误模态弹窗，防止静默后台被对话框卡死
    try:
        ctypes.windll.kernel32.SetErrorMode(0x0001 | 0x0002)
    except Exception:
        pass

    ERROR_ALREADY_EXISTS = 183
    _h_mutex = ctypes.windll.kernel32.CreateMutexW(None, False, "HuobanManagementSoftwareLauncher")
    if ctypes.windll.kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        log("已有运行中的启动器守护实例，当前实例自动退出")
        sys.exit(0)

    log("=== 启动器已启动 (Management Software.pyw · 莱茵精密自检门控版) ===")

    # 1. 启动极速 Bootloader 加载自检服务 (18998)，秒开加载界面并门控所有服务拉起
    if BASE_DIR not in sys.path:
        sys.path.insert(0, BASE_DIR)
    from companion.bootloader import BootCoordinator, BootloaderServer

    boot_html = os.path.abspath(os.path.join(BASE_DIR, "studio", "assets", "boot.html"))
    coordinator = BootCoordinator(
        base_dir=BASE_DIR,
        comfy_dir=r"D:\ComfyUI",
        starters={
            "bridge": start_backend_bridge,
            "sovits": start_sovits_engine,
            "comfyui": start_comfyui_engine,
        },
        logger=log,
    )
    boot_server = BootloaderServer(coordinator, boot_html, port=18998)
    boot_port = boot_server.start()
    boot_url = f"http://127.0.0.1:{boot_port}/"
    log(f"Bootloader 自检页面已就绪: {boot_url}")

    # 2. 启动全模块自检与错峰拉起流水线
    coordinator.start_sequence()

    # 3. 优先使用 PySide6 原生桌面壳（支持关闭前弹窗、最小化到托盘、逐模块真实下线确认弹窗）
    def _watchdog_tick():
        if not coordinator.all_ready:
            return
        for name, starter in (
            ("bridge", start_backend_bridge),
            ("sovits", start_sovits_engine),
            ("comfyui", start_comfyui_engine),
        ):
            if name in coordinator._skipped_ids:
                continue
            if record_crash_if_exited(name):
                continue
            if not is_service_alive_or_starting(name):
                log(f"巡检发现服务 [{name}] 已离线，按冷却策略安全拉起...")
                starter()

    shutdown_modules = [
        {"id": "comfyui",    "name": "ComfyUI 神经绘卷引擎", "port": "8188"},
        {"id": "sovits",     "name": "GPT-SoVITS 语音引擎", "port": "9880"},
        {"id": "clash",      "name": "内嵌隔离代理沙盒",     "port": "17899"},
        {"id": "bridge",     "name": "伴侣核心网关",         "port": "18999"},
        {"id": "bootloader", "name": "启动引导服务",         "port": str(boot_port)},
    ]

    def _shutdown_tasks_factory():
        def _stop_bootloader():
            boot_server.shutdown()
            for _ in range(20):
                if not is_port_in_use(boot_port):
                    return True
                time.sleep(0.1)
            return True

        return [
            ("comfyui",    "ComfyUI 神经绘卷引擎", lambda: stop_single_service("comfyui", [8188])),
            ("sovits",     "GPT-SoVITS 语音引擎", lambda: stop_single_service("sovits", [9880])),
            ("clash",      "内嵌隔离代理沙盒",     lambda: stop_single_service("clash", [17899, 19099])),
            ("bridge",     "伴侣核心网关",         lambda: stop_single_service("bridge", [18999])),
            ("bootloader", "启动引导服务",         _stop_bootloader),
        ]

    try:
        from companion.desktop_shell import run_desktop_shell
        cache_dir = os.path.abspath(os.path.join(BASE_DIR, "cache", "qt_studio_profile"))
        log("正在唤起 PySide6 原生桌面工作台（含托盘与安全下线保护）...")
        exit_code = run_desktop_shell(
            boot_url=boot_url,
            cache_dir=cache_dir,
            shutdown_modules=shutdown_modules,
            shutdown_tasks_factory=_shutdown_tasks_factory,
            on_watchdog_tick=_watchdog_tick,
        )
        # 兜底确保无任何残留服务
        boot_server.shutdown()
        shutdown_all_services()
        log(f"所有服务已彻底退出，启动器守护正常终止 (exit_code={exit_code})。")
        sys.exit(exit_code)
    except Exception as shell_err:
        log(f"PySide6 桌面外壳启动失败，回退至 Edge App 模式: {shell_err}")
        desktop_proc = launch_desktop(target_url=boot_url)
        last_health_check = time.time()
        while True:
            try:
                if desktop_proc and desktop_proc.poll() is not None:
                    log(f"检测到 Studio 桌面主窗口已关闭 (退出码: {desktop_proc.returncode})，开始清理退出...")
                    boot_server.shutdown()
                    shutdown_all_services()
                    log("所有服务已彻底退出，启动器守护正常终止。")
                    sys.exit(0)

                now = time.time()
                if coordinator.all_ready and (now - last_health_check >= 15.0):
                    last_health_check = now
                    _watchdog_tick()
            except Exception as e:
                log(f"守护循环异常: {e}")
            time.sleep(2)
