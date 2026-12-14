# 小窗版（Windows / Linux 预览）

置顶半透明小窗，按热键截屏识别 ban 位并推荐流派。纯 Python，离线，复用同一套检测算法与数据。

## 功能
- 停在全屏无边框的游戏 ban 位界面，按 **Ctrl+Alt+B** 截屏识别（也可点窗口右上「识别」）。
- 小窗默认在**右上角、半透明、置顶**；Windows 下默认**点击穿透**（不抢游戏焦点）。
- 标题栏三个按钮：**穿透 / 识别 / ✕**，与快捷键等价：

| 操作 | 快捷键 | 按钮 |
| --- | --- | --- |
| 截屏识别 | `Ctrl+Alt+B` | 「识别」 |
| 退出 | `Ctrl+Alt+Q` | 「✕」 |
| 切换点击穿透 | `Ctrl+Alt+T` | 「穿透」（仅 Windows） |

> ⚠️ 开启「点击穿透」后，窗口上的按钮会点不到（鼠标直接穿透到游戏），此时只能用快捷键；按 `Ctrl+Alt+T` 可关闭穿透后再用按钮。

## 在 Windows 上运行 / 打包
需要先装 Python 3.10+（安装时勾选 Add Python to PATH）。

- 直接运行（方便调试）：双击 `run_windows.bat`
- 打包成 exe（推荐分发）：双击 `build_exe.bat`，完成后得到 `dist\ban_scanner.exe`，以后双击它即可，无需 Python。

依赖：`pillow numpy pynput`（截屏用 Pillow 的 ImageGrab，Windows 原生可用）。

## 在 Ubuntu 上预览（无需游戏）
```bash
cd desktop
python3 ban_scanner.py --image /home/robot/图片/wei/test.jpg
```
有截图界面时也可直接 `python3 ban_scanner.py` 后按 Ctrl+Alt+B（需 `pip install pynput`）。

## 图标
- `app.png`：窗口/任务栏图标（**透明 PNG**，建议 256×256 或 512×512，正方形）。
- `app.ico`：Windows exe 图标（由 `app.png` 转出，支持透明）。
- 想换成自己的图标：替换 `app.png` 后，用 Python 生成 ico：
  ```python
  from PIL import Image
  Image.open('app.png').save('app.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
  ```
  然后重新打包 `build_exe.bat` 即可。图片需要**正方形、透明背景**，否则边缘会有底色方块。

## 说明
- 截屏用全屏抓取，检测自动在画面里定位盟约面板；小窗识别前会先隐藏，避免拍到自身。
- 数据文件：`templates.json`（26 个图标模板）、`playstyles.json`、`operators.json`。
- 若换了赛季/新增盟约，需要同步更新这三个数据文件。
- 版面定位是**自适应**的：不依赖固定宽高比或 70% 宽度裁切，1920×1080 / 2560×1440 / 21:9 带鱼屏等任意分辨率都能自动找出行列；Windows 高 DPI（125%/150%）会自动按真实像素截屏。
- 若主屏没截到完整面板（例如游戏在副屏），会再抓一次整个虚拟桌面重试。
- 识别失败排查：确认游戏是**无边框全屏**、ban 位三行图标完整露出、没有被其他窗口遮挡；窗口化模式下若桌面背景有大块绿色元素，可能干扰定位。
