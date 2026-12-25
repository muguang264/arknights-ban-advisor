# 桌面悬浮小条（`mini_panel.py`）

配合网页版 `index.html` 使用的一个约 168×30 的置顶小条：不自己渲染结果，只负责「截屏 + 粘贴 + 切窗口」；识别与推荐全部由浏览器里的网页版完成。

```
┌────────────────────────┐
│ ⠿  截屏识别  │  切屏   │
└────────────────────────┘
```

## 功能

| 按钮 | 行为 |
| --- | --- |
| **截屏识别** | 小条先隐藏 → 截全屏（DPI aware，真实像素）→ 图片按 CF_DIB 写入剪贴板 → 找到标题含「卫戍协议」的浏览器窗口并置前 → 模拟 Ctrl+V；网页版已有的 paste 监听会自动识别并刷新结果 |
| **切屏** | 在网页（浏览器里的「卫戍协议 · ban位流派推荐」标签页）与游戏窗口之间来回切换 |

- 热键：`Ctrl+Alt+B` 截屏识别、`Ctrl+Alt+T` 切屏、`Ctrl+Alt+Q` 退出（系统级 `RegisterHotKey`，不依赖键盘钩子）。
- 右键小条有菜单：截屏识别 / 切屏 / 退出。
- 拖动左侧 `⠿` 移动小条，位置记在 `%LOCALAPPDATA%\ban-mini\mini_panel.json`（删除即恢复默认右上角）。
- 单实例：重复双击 exe 不会再开第二个。
- 小条是无边框 tool window（不进任务栏 / Alt+Tab 列表），并周期性把自己重新置顶。

## 使用步骤

1. 先在浏览器（Edge）里打开网页版（本地 `index.html` 或 GitHub Pages 地址）；
2. 启动小条：
   - **推荐**：双击 `dist\ban_mini.exe`（或放到桌面改名 `卫戍小条.exe`）；
   - 或从源码：双击 `run_windows.bat` / `python mini_panel.py`（需 Python 3.10+ 及 `pip install -r requirements.txt`）；
3. 游戏停在 ban 位界面 → 点「截屏识别」或按 `Ctrl+Alt+B` → 自动切到网页并出结果；
4. 看完点「切屏」（或 `Ctrl+Alt+T`）回游戏。
5. **关闭**：右键小条 → 退出，或 `Ctrl+Alt+Q`。

> 游戏请用**无边框窗口 / 窗口化全屏**；独占全屏无法叠加小条。截屏识别会覆盖剪贴板。若找不到已打开的网页窗口，会优先打开本地 `index.html`（找不到才打开 GitHub Pages 链接）再粘贴。

## 打包成 exe（放桌面直接用）

需要 Python 3.10+（安装时勾选 Add Python to PATH）。双击 `build_mini_exe.bat`，或手动执行：

```bash
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --noconsole --name ban_mini --icon app.ico ^
  --hidden-import pynput.keyboard --hidden-import pynput.mouse ^
  --hidden-import pynput.keyboard._win32 --hidden-import pynput.mouse._win32 mini_panel.py
```

产物在 `desktop\dist\ban_mini.exe`（约 32 MB，图标来自 `app.ico`），可改名 `卫戍小条.exe` 放桌面。

**开机自启（可选）**：`Win+R` 输入 `shell:startup` 回车，把 exe 的快捷方式放进打开的文件夹。

## 依赖

`pillow`、`numpy`、`pynput`（见 `requirements.txt`；剪贴板写入用 ctypes 调 Win32，无需额外库）。

## 排查

每次截屏识别会往 `%LOCALAPPDATA%\ban-mini\shot.log` 写一行记录，例如：

```
12-17 21:36:21 shot_flow OK | grab 1920x1080 ; clip ok ; title-match hwnd=722202 ; fg=True try=1 ; paste=True
```

热键注册结果写在 `%LOCALAPPDATA%\ban-mini\hotkey.log`。

- **截屏识别后网页没更新**：看 `shot.log` 最后一行 —— `opened=` 说明当前标签页不是网页版（自动打开了本地 `index.html`）；`fg=... try=3` 失败说明 Edge 没能切到前台；`paste=False` 说明 Ctrl+V 发送失败。
- **按了没反应 / 切到游戏就失灵**：确认游戏是**无边框窗口**，并且不是以管理员身份运行（管理员权限的游戏会挡住普通权限程序发送的按键与截屏）。
- **识别失败**：按热键时游戏要在 ban 位界面（三行图标完整、无遮挡）；截到别的画面网页版会弹「识别失败」。
- **SmartScreen 提示“未知发布者”**：点 更多信息 → 仍要运行。
- **pip 安装慢**：`python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt`

## 说明

- 数据（`operators.json` / `playstyles.json`）只给网页版用，小条**不读取任何数据文件**，所以改数据后不用重新打包小条。
- 换图标：替换 `app.png` 后生成 `app.ico`，再重新打包：
  ```python
  from PIL import Image
  Image.open('app.png').save('app.ico', sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])
  ```
