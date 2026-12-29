@echo off
chcp 65001 >nul
cd /d "%~dp0"
python "tools\paint_installer_gui.py"
if errorlevel 1 pause
