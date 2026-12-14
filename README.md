# 卫戍协议 · ban 位流派推荐

《明日方舟》卫戍协议·规程的 ban 位识别 + 流派推荐工具。数据版本 `V3_1_1 / patch 1.0.1`。

本项目提供**两个版本**，它们共用同一套检测算法和数据，但文件不同：

| 版本 | 位置 | 形态 | 适用 |
| --- | --- | --- | --- |
| 版本一 · 修正版网页 | `index.html` | 单文件 HTML（内嵌逻辑/模板/数据） | 浏览器打开；可部署 GitHub Pages |
| 版本二 · 带小窗的修正版 | `desktop/` | Python 桌面程序（置顶小窗） | Windows 上玩游戏时悬浮显示；也可在 Linux 预览 |

> 注意：版本二**没有 HTML**，它是 Python 程序；两者只是共享 `operators.json` / `playstyles.json` 数据和同一套识别算法。

---

## 版本一：网页版（零安装）

直接用 Edge / Chrome / Firefox 打开 `index.html`，或部署到 GitHub Pages。

用法：
1. 打开游戏 ban 位界面截图，拖入 / 点选 / `Ctrl+V` 粘贴。
2. 自动识别被 ban 盟约，输出「完全可玩 / 降级可玩 / 排除」。
3. “次要盟约叠层 ban 位”以 **5 × 6 矩阵**展示：行为盟约（精准 / 灵巧 / 奥术 / 迅捷 / 通用），列为等阶 **Ⅰ–Ⅵ**；绿色 = 可用，红色划线 = 当前 ban 位下不可用。
4. 每张流派卡下方的 **核心** 行列出该流派的核心干员，名字后紧跟其等阶罗马数字（如 `华法琳Ⅳ`）；若某次要将盟约被 ban，卡片「次要」一栏会加灰色中划线。

---

## 版本二：Windows 小窗版安装（保姆级）

小窗版会在游戏画面上显示一个**右上角、半透明、置顶**的推荐窗；停下 ban 位界面后按热键即可识别。

### 第一步：安装 Python
1. 打开 <https://www.python.org/downloads/windows/>，下载 **Python 3.10 或更高**的 Windows 安装包。
2. 运行安装包，**务必勾选**底部的 **“Add python.exe to PATH”**，再点 **Install Now**。
3. 装完后按 `Win + R`，输入 `cmd` 回车，在命令行输入：
   ```
   python --version
   ```
   能看到版本号（如 `Python 3.12.x`）即成功。若提示找不到 `python`，重装并确认勾选了 PATH，或改用 `py --version`。

### 第二步：下载本仓库
1. 打开本仓库页面，点绿色 **Code** → **Download ZIP**。
2. 解压到一个固定文件夹（例如 `D:\arknights-ban`）。

### 第三步：运行小窗版（两种方式任选）

**方式 A：直接运行（最简单）**
1. 进入解压后的 `desktop` 文件夹。
2. 双击 **`run_windows.bat`**。
   - 首次会自动 `pip install` 依赖（需要联网，稍等一会）。
   - 之后会弹出右上角的小窗。
3. 以后每次双击 `run_windows.bat` 即可。

**方式 B：打包成 exe（推荐长期用）**
1. 进入 `desktop` 文件夹，双击 **`build_exe.bat`**。
2. 等待结束后，在 `desktop\dist\` 下得到 **`ban_scanner.exe`**。
3. 把这个 exe 复制到任意位置，以后双击它即可，**无需再装 Python**。
   - 首次启动稍慢（onefile 会先解压），属正常。

### 第四步：使用
1. 打开游戏，进入 **无边框全屏**，停在本局 ban 位界面。
2. 按 **`Ctrl+Alt+B`** 截屏识别（也可点小窗右上角「识别」）。
3. 小窗显示 ban 列表与推荐；鼠标可拖动小窗。

热键：
| 热键 | 作用 |
| --- | --- |
| `Ctrl+Alt+B` | 截屏识别 |
| `Ctrl+Alt+Q` | 退出程序 |
| `Ctrl+Alt+T` | 切换「点击穿透」（Windows） |

小窗标题栏也有 **穿透 / 识别 / ✕** 三个按钮，与快捷键等价。注意：开启点击穿透后窗口按钮点不到，只能用快捷键（按 `Ctrl+Alt+T` 可关闭穿透）。

### 换图标
`desktop/app.png` 是窗口/任务栏图标（透明 PNG，正方形，建议 256×256），`desktop/app.ico` 是 exe 图标。替换 `app.png` 后用 Pillow 转一份 `app.ico`（见 `desktop/README.md`），再重新打包即可。

### 常见问题
- **热键没反应 / 截屏是黑屏**：游戏若以“管理员身份”运行，请把本工具也**右键 → 以管理员身份运行**；并且游戏必须是**无边框全屏**（独占全屏无法叠加小窗）。
- **开了点击穿透后点不到小窗**：按 `Ctrl+Alt+T` 关闭穿透，或 `Ctrl+Alt+Q` 退出。
- **SmartScreen 提示“未知发布者”**：点 **更多信息 → 仍要运行**。
- **`python` 不是内部命令**：重装 Python 并勾选 “Add python.exe to PATH”，或改用 `py`。
- **pip 安装很慢/失败**：可换国内源，例如：
  ```
  python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
  ```
- **识别失败**：确认 ban 位界面完整可见、没有被其他窗口遮挡；本工具按全屏截图自动定位盟约面板。

---

## 目录结构

```
index.html                 版本一：网页版（单文件，数据内嵌）
operators.json             干员池（名称/盟约/等阶/是否进矩阵）
playstyles.json            流派配置（含核心干员 keyOperators）
.gitignore                 忽略本地测试截图、__pycache__、打包产物
desktop/
  ban_scanner.py           版本二主程序（置顶小窗）
  detector.py              纯 Python 识别算法
  templates.json           26 个盟约图标模板
  operators.json           干员池（副本，与根目录一致）
  playstyles.json          流派配置（副本，与根目录一致）
  requirements.txt         Python 依赖
  run_windows.bat          一键运行（Windows）
  build_exe.bat            一键打包 exe（Windows）
  app.png / app.ico        小窗与 exe 图标（透明 PNG → ico，可替换）
  README.md                小窗版说明
```

> 本地自测用的截图放在 `test/`（已在 `.gitignore` 中忽略，**不入库**）。

---

## 数据更新

赛季更新时：
1. 修改 `operators.json`、`playstyles.json`、`desktop/templates.json`；
2. 把 `operators.json` / `playstyles.json` 复制一份到 `desktop/`（两边必须一致）；
3. 同步修改 `index.html` 里内嵌的 `OPERATORS` / `PLAYSTYLES` / `CORE_OPS` 三处数据（网页版是单文件，不会自动读取 JSON）；
4. 小窗版重启生效，网页版刷新即可。

字段说明：
- `operators.json`：`tier` 为等阶（1–6，矩阵列与核心干员排序都用它）；`universal: true` 表示进「通用」行；`board: false` 表示**不进入网页版 5×6 矩阵**（例如只用来凑核心干员列表的蕾缪安），但仍参与 ban 判定与核心干员排序。
- `playstyles.json`：`keyOperators` 为推荐卡「核心」行展示的干员（按 tier 升序渲染）；小窗版暂未使用该字段。

---

## 更新记录

### 2026-12-14
- 网页版「次要盟约叠层 ban 位」重构为 **5×6 矩阵**（行 = 盟约，列 = 等阶 Ⅰ–Ⅵ）。
- 新增干员：格雷伊（Ⅱ 阶，精准+灵巧）、伊桑（Ⅲ 阶，奥术+突袭）、蕾缪安（Ⅵ 阶，精准+迅捷，不入矩阵）。
- 流派「谢精灵新能 / 新约能天使」→「**谢精迅雪猎 / 雪猎**」，次要盟约改为 精准 + 迅捷。
- 推荐卡新增「核心」干员行（`keyOperators`），并按等阶显示罗马数字。
- 推荐卡「次要」一栏：受限盟约加灰色中划线；移除标题后的「· 已变化」提示（保留闪框动画）。
- 盟约图标改为内嵌手绘 SVG（贴近游戏图标，16px 下可辨认），带阶列头改为罗马数字。
- 数据源 `operators.json` / `playstyles.json`（含 `desktop/` 副本）与网页版对齐；小窗版支持 `board: false`。
- **小窗版检测器重写版面定位**：不再依赖「宽度 70% 裁切 + 固定比例阈值」这种与宽高比绑定的做法，改为「等距链」自适应识别行/列，1920×1080、2560×1440、21:9 带鱼屏、以及 1280–3840 任意缩放均可用（三张测试图结果与网页版逐格一致）。
- 小窗版新增 Windows 高 DPI 适配（`SetProcessDpiAwareness`），并在主屏识别失败时自动改用「整个虚拟桌面」重试。

## 免责声明
非官方工具，仅供个人学习与配队参考。游戏数值与术语归原权利人所有。
