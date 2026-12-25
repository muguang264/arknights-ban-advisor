@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/2] 检查依赖 ...
python -m pip install -r requirements.txt
echo [2/2] 启动悬浮小条 ...
python mini_panel.py
pause
