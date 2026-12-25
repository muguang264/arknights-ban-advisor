@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/2] 安装/检查 PyInstaller ...
python -m pip install pyinstaller
echo [2/2] 打包 ban_mini.exe（单文件、无控制台、图标 app.ico）...
python -m PyInstaller --noconfirm --clean --onefile --noconsole ^
  --name ban_mini ^
  --icon app.ico ^
  --hidden-import pynput.keyboard ^
  --hidden-import pynput.mouse ^
  --hidden-import pynput.keyboard._win32 ^
  --hidden-import pynput.mouse._win32 ^
  mini_panel.py
echo.
echo 完成：dist\ban_mini.exe  （可改名为 卫戍小条.exe 放到桌面双击使用）
pause
