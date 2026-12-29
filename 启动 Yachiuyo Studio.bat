@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "config.json" (
  copy /y "config.example.json" "config.json" >nul
  echo [初始化] 已从 config.example.json 生成默认 config.json，请在启动后的设置中填入你的 API Key。
)
start "" pythonw "Management Software.pyw"
