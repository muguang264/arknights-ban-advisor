@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo === 安装依赖 ===
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
echo === 打包 ===
pyinstaller --noconfirm --onefile --noconsole --name ban_scanner ^
  --icon "app.ico" ^
  --add-data "app.png;." ^
  --add-data "templates.json;." ^
  --add-data "playstyles.json;." ^
  --add-data "operators.json;." ^
  ban_scanner.py
echo.
if exist dist\ban_scanner.exe (
  echo 打包完成：%~dp0dist\ban_scanner.exe
) else (
  echo 打包似乎失败，请把上面的报错截图发我。
)
pause
