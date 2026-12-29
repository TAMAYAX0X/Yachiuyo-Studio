@echo off
chcp 65001 >nul
title Yachiuyo Studio - GPT-SoVITS V2 (NVIDIA CUDA)
setlocal
set ROOT_DIR=%~dp0..
set GSV_DIR=%ROOT_DIR%\GPT-SoVITS
set CFG_FILE=%ROOT_DIR%\configs\tts_infer_nvidia.yaml
if not exist "%GSV_DIR%\api_v2.py" (
  echo [提示] 未在 %GSV_DIR% 找到 GPT-SoVITS 源码或整合包。
  echo 请先运行根目录的「一键安装本地绘图与语音助手.bat」，或参阅 docs\GPT_SOVITS_NVIDIA_GUIDE.md。
  pause
  exit /b 1
)
cd /d "%GSV_DIR%"
if exist "%GSV_DIR%\runtime\python.exe" (
  set PY_EXE=%GSV_DIR%\runtime\python.exe
) else if exist "%GSV_DIR%\.venv\Scripts\python.exe" (
  set PY_EXE=%GSV_DIR%\.venv\Scripts\python.exe
) else (
  set PY_EXE=python
)
echo [启动] 使用 %PY_EXE% 拉起 GPT-SoVITS V2 (127.0.0.1:9880, NVIDIA CUDA)...
"%PY_EXE%" api_v2.py -a 127.0.0.1 -p 9880 -c "%CFG_FILE%"
pause
