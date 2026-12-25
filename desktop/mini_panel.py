#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""悬浮置顶小条 · 两键遥控器（方案 A）

[截屏识别] 隐藏小条 → 截全屏 → 图片写入剪贴板 → 切到「卫戍协议」网页 → 模拟 Ctrl+V 自动识别
[切  屏]   在「网页」与「游戏」之间来回切换

- 小条：无边框 / 置顶 / 不进任务栏 / 可拖动，位置记在 %LOCALAPPDATA%/ban-mini/mini_panel.json
- 热键：Ctrl+Alt+B = 截屏识别，Ctrl+Alt+T = 切屏，Ctrl+Alt+Q = 退出；右键小条也有「退出」
- 不改 index.html：网页里已有 document 级 paste 监听，Ctrl+V 走它原来的识别流程
- 依赖：pillow、numpy、pynput（剪贴板用 ctypes 写 CF_DIB，无需额外库）
"""
import os, sys, json, time, ctypes, struct, webbrowser, threading, queue
from ctypes import wintypes

import numpy as np
from PIL import Image, ImageGrab
import tkinter as tk

# ---------------- 高 DPI：拿真实像素（1920x1080 而不是被缩放的 1536x864） ----------------
if sys.platform == 'win32':
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)       # PER_MONITOR_DPI_AWARE
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass

HERE = os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
CFG_DIR = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'ban-mini')
CFG_PATH = os.path.join(CFG_DIR, 'mini_panel.json')
MUTEX_NAME = 'Local\\ban_mini_panel_single_instance'

HTML_URL = 'https://muguang264.github.io/arknights-ban-advisor/'
HTML_TITLE_HINTS = ['卫戍协议', 'ban位流派推荐']          # 网页标签页标题关键字
GAME_TITLE_HINTS = ['明日方舟', 'arknights']              # 游戏窗口标题/进程名关键字
BROWSER_PROCS = {'msedge.exe', 'chrome.exe', 'firefox.exe', 'brave.exe', 'opera.exe', '360se.exe', '360chrome.exe'}

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# ---------------- Win32 函数签名（64 位下 HWND 必须显式声明，否则会被截断成 32 位） ----------------
user32.IsWindowVisible.argtypes = [wintypes.HWND]; user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]; user32.IsIconic.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]; user32.IsWindow.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]; user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]; user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]; user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetForegroundWindow.argtypes = []; user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]; user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]; user32.BringWindowToTop.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]; user32.ShowWindow.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]; user32.GetWindowRect.restype = wintypes.BOOL
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]; user32.AttachThreadInput.restype = wintypes.BOOL
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]; user32.GetWindowLongW.restype = ctypes.c_long
user32.SetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_long]; user32.SetWindowLongW.restype = ctypes.c_long
user32.GetParent.argtypes = [wintypes.HWND]; user32.GetParent.restype = wintypes.HWND
user32.OpenClipboard.argtypes = [wintypes.HWND]; user32.OpenClipboard.restype = wintypes.BOOL
user32.EmptyClipboard.argtypes = []; user32.EmptyClipboard.restype = wintypes.BOOL
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]; user32.SetClipboardData.restype = wintypes.HANDLE
user32.CloseClipboard.argtypes = []; user32.CloseClipboard.restype = wintypes.BOOL
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_size_t]; user32.keybd_event.restype = None
user32.GetSystemMetrics.argtypes = [ctypes.c_int]; user32.GetSystemMetrics.restype = ctypes.c_int
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]; user32.GetAncestor.restype = wintypes.HWND
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]; kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]; kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]; kernel32.GlobalUnlock.restype = wintypes.BOOL
kernel32.GetCurrentThreadId.argtypes = []; kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]; kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)


def _note(msg):
    """把每次截屏识别的关键步骤写进 %LOCALAPPDATA%/ban-mini/shot.log，失败时便于排查。"""
    try:
        os.makedirs(CFG_DIR, exist_ok=True)
        p = os.path.join(CFG_DIR, 'shot.log')
        try:
            if os.path.getsize(p) > 300 * 1024:            # 太大就只留后半段
                data = open(p, 'rb').read()[-100 * 1024:]
                open(p, 'wb').write(data)
        except Exception:
            pass
        with open(p, 'a', encoding='utf-8') as f:
            f.write(time.strftime('%m-%d %H:%M:%S ') + msg + '\n')
    except Exception:
        pass


def _fg_is(hwnd):
    """当前前台窗口是否就是这个窗口（或其顶层根窗口）。"""
    try:
        fg = user32.GetForegroundWindow()
        if not fg:
            return False
        if fg == hwnd:
            return True
        a = user32.GetAncestor(fg, 2)                    # GA_ROOT
        b = user32.GetAncestor(hwnd, 2)
        return bool(a) and a == b
    except Exception:
        return False


# ================================ 窗口工具 ================================
def _enum_windows():
    out = []

    def _cb(hwnd, _):
        out.append(hwnd)
        return True

    user32.EnumWindows(EnumWindowsProc(_cb), 0)
    return out


def _win_text(hwnd):
    n = user32.GetWindowTextLengthW(hwnd)
    if n <= 0:
        return ''
    buf = ctypes.create_unicode_buffer(n + 2)
    user32.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def _win_pid(hwnd):
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


_pid_name_cache = {}


def _proc_name(pid):
    if pid in _pid_name_cache:
        return _pid_name_cache[pid]
    name = ''
    try:
        h = kernel32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
        if h:
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)):
                    name = os.path.basename(buf.value).lower()
            finally:
                kernel32.CloseHandle(h)
    except Exception:
        pass
    _pid_name_cache[pid] = name
    return name


def _is_alive_hwnd(hwnd):
    return bool(hwnd) and bool(user32.IsWindow(hwnd))


def activate(hwnd):
    """把窗口带到前台（点按钮时本进程就是前台，有 SetForegroundWindow 权限）。"""
    if not _is_alive_hwnd(hwnd):
        return False
    try:
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)                     # SW_RESTORE
        fg = user32.GetForegroundWindow()
        if _fg_is(hwnd):
            return True
        tid_fg = user32.GetWindowThreadProcessId(fg, None) if fg else 0
        tid_me = kernel32.GetCurrentThreadId()
        attached = False
        if tid_fg and tid_fg != tid_me:
            attached = bool(user32.AttachThreadInput(tid_me, tid_fg, True))
        try:
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
        finally:
            if attached:
                user32.AttachThreadInput(tid_me, tid_fg, False)
        if not _fg_is(hwnd):
            # 兜底：模拟一次 Alt 键，绕过前台锁
            user32.keybd_event(0x12, 0, 0, 0)
            user32.SetForegroundWindow(hwnd)
            user32.keybd_event(0x12, 0, 2, 0)
        return _fg_is(hwnd)
    except Exception:
        return False


def _visible_windows(min_w=60, min_h=30):
    wins = []
    for h in _enum_windows():
        if not user32.IsWindowVisible(h):
            continue
        r = wintypes.RECT()
        if not user32.GetWindowRect(h, ctypes.byref(r)):
            continue
        w, hh = r.right - r.left, r.bottom - r.top
        if w < min_w or hh < min_h:
            continue
        wins.append({'hwnd': h, 'title': _win_text(h), 'pid': _win_pid(h),
                     'w': w, 'h': hh})
    return wins


def find_browser_window(self_pid=None):
    """找「卫戍协议」网页所在的浏览器窗口（按窗口标题匹配，取最靠前的一个）。

    注意：最小化的窗口 GetWindowRect 只有几十像素高，所以这里不按尺寸过滤。
    """
    wins = _visible_windows(0, 0)
    hit = [w for w in wins if any(k in w['title'] for k in HTML_TITLE_HINTS)]
    hit.sort(key=lambda w: 0 if _proc_name(w['pid']) in BROWSER_PROCS else 1)
    return hit[0]['hwnd'] if hit else 0


def guess_game_window(self_pid):
    """猜游戏窗口：标题/进程名含关键字 → 否则取占满屏幕的可见大窗口。"""
    wins = _visible_windows()
    for w in wins:
        if w['pid'] == self_pid:
            continue
        t = w['title'].lower()
        p = _proc_name(w['pid'])
        if any(k.lower() in t for k in GAME_TITLE_HINTS) or any(k.lower() in p for k in GAME_TITLE_HINTS):
            return w['hwnd']
    sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
    big = [w for w in wins if w['pid'] != self_pid and _proc_name(w['pid']) not in BROWSER_PROCS
           and w['w'] >= sw * 0.8 and w['h'] >= sh * 0.8]
    return max(big, key=lambda w: w['w'] * w['h'])['hwnd'] if big else 0


# ================================ 剪贴板 & 粘贴 ================================
def set_clipboard_image(img):
    """把 PIL 图像以 CF_DIB(24bpp, bottom-up BGR) 写入 Windows 剪贴板。"""
    img = img.convert('RGB')
    w, h = img.size
    a = np.asarray(img)
    row = (w * 3 + 3) & ~3
    buf = np.zeros((h, row), dtype=np.uint8)
    buf[:, :w * 3] = a[::-1, :, ::-1].reshape(h, w * 3)      # 上下翻转 + RGB→BGR
    data = buf.tobytes()
    # BITMAPINFOHEADER (40 bytes)
    hdr = struct.pack('<IiiHHIIiiII', 40, w, h, 1, 24, 0, len(data), 0, 0, 0, 0)
    blob = hdr + data
    GMEM_MOVEABLE, CF_DIB = 0x0002, 8
    for _ in range(15):                                       # 剪贴板被别的程序占用时重试
        if user32.OpenClipboard(None):
            break
        time.sleep(0.04)
    else:
        raise OSError('打开剪贴板失败')
    try:
        user32.EmptyClipboard()
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(blob))
        if not hmem:
            raise OSError('GlobalAlloc 失败')
        ptr = kernel32.GlobalLock(hmem)
        ctypes.memmove(ptr, blob, len(blob))
        kernel32.GlobalUnlock(hmem)
        if not user32.SetClipboardData(CF_DIB, hmem):
            raise OSError('SetClipboardData 失败')
    finally:
        user32.CloseClipboard()


def _click_at(x, y):
    """在屏幕 (x,y) 左键点一下并把鼠标挪回原处。

    用于把浏览器的键盘焦点从地址栏 / 工具栏拉回网页内容：SetForegroundWindow 只激活窗口，
    如果之前焦点停在地址栏（比如刚改完 URL / 点过刷新），Ctrl+V 会落进地址栏，页面收不到 paste。
    """
    try:
        user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        user32.GetCursorPos.argtypes = [ctypes.POINTER(_POINT)]
        user32.mouse_event.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, wintypes.DWORD, ctypes.c_size_t]
        old = _POINT()
        user32.GetCursorPos(ctypes.byref(old))
        user32.SetCursorPos(int(x), int(y))
        time.sleep(0.05)
        user32.mouse_event(0x0002, 0, 0, 0, 0)          # LEFTDOWN
        time.sleep(0.03)
        user32.mouse_event(0x0004, 0, 0, 0, 0)          # LEFTUP
        time.sleep(0.04)
        user32.SetCursorPos(old.x, old.y)
        return True
    except Exception:
        return False


def send_paste():
    """向当前前台窗口发 Ctrl+V。"""
    try:
        from pynput.keyboard import Controller, Key
        kb = Controller()
        kb.press(Key.ctrl)
        kb.press('v')
        kb.release('v')
        kb.release(Key.ctrl)
        return True
    except Exception:
        pass
    try:                                                        # 兜底：keybd_event
        user32.keybd_event(0x11, 0, 0, 0)                      # Ctrl down
        user32.keybd_event(0x56, 0, 0, 0)                      # V down
        user32.keybd_event(0x56, 0, 2, 0)                      # V up
        user32.keybd_event(0x11, 0, 2, 0)                      # Ctrl up
        return True
    except Exception:
        return False


def _local_html_candidates():
    """本地 index.html 的候选位置（按优先级）：exe / 脚本所在目录及相邻的项目文件夹、用户桌面。"""
    cands = []
    if getattr(sys, 'frozen', False):
        base = HERE                                         # exe 所在目录（例如桌面）
        cands.append(os.path.join(base, 'index.html'))      # exe 旁边放了 index.html
        cands.append(os.path.join(base, 'arknights-ban-advisor-main', 'index.html'))   # 桌面\arknights-ban-advisor-main\index.html
        cands.append(os.path.join(os.path.dirname(base), 'arknights-ban-advisor-main', 'index.html'))
        cands.append(os.path.join(os.path.expanduser('~'), 'Desktop', 'arknights-ban-advisor-main', 'index.html'))
    else:
        cands.append(os.path.join(os.path.dirname(HERE), 'index.html'))   # 仓库根目录\index.html
        cands.append(os.path.join(HERE, 'index.html'))
    out, seen = [], set()
    for p in cands:
        ap = os.path.abspath(p)
        if ap not in seen:
            seen.add(ap); out.append(ap)
    return out


def _open_html_page():
    """没找到已打开的网页窗口时：优先打开本地 index.html（秒开、离线），找不到再打开 HTML_URL。"""
    for p in _local_html_candidates():
        if os.path.isfile(p):
            try:
                import pathlib
                webbrowser.open(pathlib.Path(p).as_uri())
            except Exception:
                webbrowser.open('file:///' + p.replace('\\', '/'))
            return p
    webbrowser.open(HTML_URL)
    return ''


# ================================ 全局热键（RegisterHotKey） ================================
class _WNDCLASSW(ctypes.Structure):
    _fields_ = [('style', wintypes.UINT), ('lpfnWndProc', ctypes.c_void_p),
                ('cbClsExtra', ctypes.c_int), ('cbWndExtra', ctypes.c_int),
                ('hInstance', wintypes.HANDLE), ('hIcon', wintypes.HANDLE),
                ('hCursor', wintypes.HANDLE), ('hbrBackground', wintypes.HANDLE),
                ('lpszMenuName', wintypes.LPCWSTR), ('lpszClassName', wintypes.LPCWSTR)]


class _POINT(ctypes.Structure):
    _fields_ = [('x', ctypes.c_long), ('y', ctypes.c_long)]


class _MSG(ctypes.Structure):
    _fields_ = [('hwnd', wintypes.HWND), ('message', wintypes.UINT), ('wParam', wintypes.WPARAM),
                ('lParam', wintypes.LPARAM), ('time', wintypes.DWORD), ('pt', _POINT)]


_WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)


class _HotkeyThread(threading.Thread):
    """用 Win32 RegisterHotKey + 独立消息循环注册全局热键。

    不依赖 pynput 的键盘钩子（新版 pynput 在部分环境下收不到按键），
    系统级热键对真实按键与注入按键都有效。
    """
    MOD_ALT, MOD_CONTROL, MOD_NOREPEAT = 0x0001, 0x0002, 0x4000
    WM_HOTKEY = 0x0312

    def __init__(self, hotkeys):
        super().__init__()
        self.hotkeys = hotkeys
        self._proc = None

    def _note(self, msg):
        try:
            os.makedirs(CFG_DIR, exist_ok=True)
            with open(os.path.join(CFG_DIR, 'hotkey.log'), 'a', encoding='utf-8') as f:
                f.write(time.strftime('%m-%d %H:%M:%S ') + msg + '\n')
        except Exception:
            pass

    def run(self):
        try:
            u = ctypes.WinDLL('user32', use_last_error=True)
            k = ctypes.WinDLL('kernel32', use_last_error=True)
            u.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            u.DefWindowProcW.restype = ctypes.c_ssize_t
            self._proc = _WNDPROC(lambda h, m, w, l: u.DefWindowProcW(h, m, w, l))
            k.GetModuleHandleW.restype = ctypes.c_void_p
            hinst = k.GetModuleHandleW(None)
            cls = 'BanMiniHotkeyWnd%d' % os.getpid()
            wc = _WNDCLASSW()
            wc.lpfnWndProc = ctypes.cast(self._proc, ctypes.c_void_p).value
            wc.hInstance = hinst
            wc.lpszClassName = cls
            u.RegisterClassW.argtypes = [ctypes.POINTER(_WNDCLASSW)]
            u.RegisterClassW.restype = wintypes.ATOM
            u.RegisterClassW(ctypes.byref(wc))
            u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
                                          ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                          wintypes.HWND, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
            u.CreateWindowExW.restype = wintypes.HWND
            hwnd = u.CreateWindowExW(0, cls, 'ban_mini_hotkey', 0, 0, 0, 0, 0,
                                     wintypes.HWND(-3), None, hinst, None)   # HWND_MESSAGE
            u.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
            u.RegisterHotKey.restype = wintypes.BOOL
            res = []
            for hid, (mods, vk, _cb) in self.hotkeys.items():
                ok = bool(u.RegisterHotKey(hwnd, hid, mods | self.MOD_NOREPEAT, vk))
                res.append('%d:%s' % (hid, 'ok' if ok else 'FAIL(err=%d)' % ctypes.get_last_error()))
            self._note('RegisterHotKey ' + ' '.join(res))
            u.GetMessageW.argtypes = [ctypes.POINTER(_MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
            u.GetMessageW.restype = ctypes.c_int
            msg = _MSG()
            while True:
                r = u.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if r == 0 or r == -1:
                    break
                if msg.message == self.WM_HOTKEY:
                    item = self.hotkeys.get(int(msg.wParam))
                    if item:
                        try:
                            item[2]()
                        except Exception:
                            pass
        except Exception as e:
            self._note('hotkey thread error: %r' % (e,))


# ================================ 悬浮小条 ================================
class MiniPanel:
    W_STRIP = 168
    H_STRIP = 30

    def __init__(self, test_shot=False):
        self.root = tk.Tk()
        self.root.title('ban 小条')
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True)
        try:
            self.root.attributes('-alpha', 0.95)
        except Exception:
            pass
        self.root.configure(bg='#10161d')

        self.self_pid = os.getpid()
        self._q = queue.Queue()      # 热键线程 → Tk 主线程的事件队列（Tk 不能跨线程直接调用）
        self.busy = False
        self.last_other = 0          # 最近一次「非本小条」的前台窗口（游戏或网页）
        self.game_hwnd = 0
        self._flash_job = None
        self._flash_text = ('截屏识别', '切屏')

        # 位置：读配置 → 夹在屏幕内 → 默认右上角
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        cfg = self._load_cfg()
        x = int(cfg.get('x', sw - self.W_STRIP - 20))
        y = int(cfg.get('y', 18))
        x = max(0, min(sw - self.W_STRIP, x))
        y = max(0, min(sh - self.H_STRIP, y))
        self.x, self.y = x, y
        self._build_ui()
        self.root.geometry('%dx%d+%d+%d' % (self.W_STRIP, self.H_STRIP, x, y))
        self.root.update_idletasks()
        self.self_hwnd = self._top_hwnd()
        self._tool_window()           # 不进任务栏 / Alt+Tab 列表
        self._force_top()
        self._bind_hotkeys()
        self.root.after(80, self._pump)
        self.root.after(250, self._watch)
        self.root.after(2000, self._keep_top)
        if test_shot:
            self.root.after(700, self.shot_flow)

    # ---------- 配置 ----------
    def _load_cfg(self):
        try:
            with open(CFG_PATH, encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_cfg(self):
        try:
            os.makedirs(CFG_DIR, exist_ok=True)
            with open(CFG_PATH, 'w', encoding='utf-8') as f:
                json.dump({'x': self.x, 'y': self.y}, f)
        except Exception:
            pass

    # ---------- 窗口句柄 / 置顶 ----------
    def _top_hwnd(self):
        try:
            h = int(self.root.winfo_id())
            return int(user32.GetParent(h) or h)
        except Exception:
            return 0

    def _tool_window(self):
        try:
            GWL_EXSTYLE = -20
            WS_EX_TOOLWINDOW, WS_EX_TOPMOST = 0x00000080, 0x00000008
            st = user32.GetWindowLongW(self.self_hwnd, GWL_EXSTYLE)
            user32.SetWindowLongW(self.self_hwnd, GWL_EXSTYLE, st | WS_EX_TOOLWINDOW | WS_EX_TOPMOST)
        except Exception:
            pass

    def _force_top(self):
        try:
            HWND_TOPMOST = -1
            SWP_NOMOVE, SWP_NOSIZE, SWP_NOACTIVATE, SWP_SHOWWINDOW = 0x0002, 0x0001, 0x0010, 0x0040
            user32.SetWindowPos(self.self_hwnd, HWND_TOPMOST, 0, 0, 0, 0,
                                SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
        except Exception:
            pass

    def _keep_top(self):
        try:
            if self.root.state() != 'withdrawn':
                self.root.attributes('-topmost', True)
                self._force_top()
        except Exception:
            pass
        try:
            self.root.after(2000, self._keep_top)
        except Exception:
            pass

    # ---------- 界面 ----------
    def _build_ui(self):
        fam = self._pick_font()
        outer = tk.Frame(self.root, bg='#2a3542', padx=1, pady=1)
        outer.pack(fill='both', expand=True)
        bar = tk.Frame(outer, bg='#151b23')
        bar.pack(fill='both', expand=True)

        self.grip = tk.Label(bar, text='⠿', bg='#151b23', fg='#5f6b78',
                             font=('Segoe UI', 9), padx=5, cursor='fleur')
        self.grip.pack(side='left', fill='y')
        for w in (self.grip, bar, outer):
            w.bind('<Button-1>', self._drag_start)
            w.bind('<B1-Motion>', self._drag_move)
            w.bind('<ButtonRelease-1>', self._drag_end)

        self.btn_sw = tk.Button(bar, text='切屏', command=self.toggle, width=4,
                                bg='#1a2330', fg='#9fd9ff', activebackground='#243247',
                                activeforeground='#d4f3ff', relief='flat', bd=0,
                                highlightthickness=0, font=(fam, 9, 'bold'), cursor='hand2', pady=3)
        self.btn_sw.pack(side='right', fill='y', padx=(0, 3), pady=3)

        self.btn_shot = tk.Button(bar, text='截屏识别', command=self.shot_flow, width=8,
                                  bg='#103b36', fg='#c7fff5', activebackground='#16554d',
                                  activeforeground='#ffffff', relief='flat', bd=0,
                                  highlightthickness=0, font=(fam, 9, 'bold'), cursor='hand2', pady=3)
        self.btn_shot.pack(side='right', fill='y', padx=(0, 2), pady=3)

        self.menu = tk.Menu(self.root, tearoff=0)
        self.menu.add_command(label='截屏识别 (Ctrl+Alt+B)', command=self.shot_flow)
        self.menu.add_command(label='切屏 (Ctrl+Alt+T)', command=self.toggle)
        self.menu.add_separator()
        self.menu.add_command(label='退出 (Ctrl+Alt+Q)', command=self.quit)
        for w in (self.grip, bar, outer, self.btn_shot, self.btn_sw, self.root):
            w.bind('<Button-3>', self._popup)

    def _pick_font(self):
        try:
            import tkinter.font as tkfont
            fams = set(tkfont.families())
            for f in ('Microsoft YaHei UI', 'Microsoft YaHei', 'Noto Sans CJK SC', 'Noto Sans CJK JP', 'DejaVu Sans'):
                if f in fams:
                    return f
        except Exception:
            pass
        return 'TkDefaultFont'

    def _popup(self, e):
        try:
            self.menu.tk_popup(e.x_root, e.y_root)
        finally:
            try:
                self.menu.grab_release()
            except Exception:
                pass

    # ---------- 拖动 ----------
    def _drag_start(self, e):
        self._ox, self._oy = e.x_root - self.x, e.y_root - self.y

    def _drag_move(self, e):
        sw, sh = user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)
        nx = max(0, min(sw - self.W_STRIP, e.x_root - self._ox))
        ny = max(0, min(sh - self.H_STRIP, e.y_root - self._oy))
        if (nx, ny) != (self.x, self.y):
            self.x, self.y = nx, ny
            self.root.geometry('+%d+%d' % (nx, ny))

    def _drag_end(self, e):
        self._save_cfg()

    # ---------- 状态提示（按钮文字临时闪一下） ----------
    def flash(self, msg, ok=True):
        try:
            if self._flash_job:
                self.root.after_cancel(self._flash_job)
        except Exception:
            pass
        self.btn_shot.config(text=msg[:8], bg='#103b36' if ok else '#3a1f24',
                             fg='#c7fff5' if ok else '#ff9a9a')

        def _back():
            self.btn_shot.config(text='截屏识别', bg='#103b36', fg='#c7fff5')
            self._flash_job = None

        self._flash_job = self.root.after(1600, _back)

    # ---------- 焦点跟踪：记住「上一个小条以外的前台窗口」 ----------
    def _watch(self):
        try:
            fg = user32.GetForegroundWindow()
            me_child = int(self.root.winfo_id())
            if fg and fg not in (self.self_hwnd, me_child) and user32.IsWindowVisible(fg):
                if _win_text(fg):
                    self.last_other = int(fg)
        except Exception:
            pass
        try:
            self.root.after(220, self._watch)
        except Exception:
            pass

    def _is_browser(self, hwnd):
        try:
            return _proc_name(_win_pid(hwnd)) in BROWSER_PROCS
        except Exception:
            return False

    # ---------- 按钮 1：截屏 → 剪贴板 → 切网页 → Ctrl+V ----------
    def shot_flow(self):
        if self.busy:
            return
        self.busy = True
        self.root.withdraw()                 # 截屏前先躲起来，别把自己截进去
        self.root.after(140, self._do_shot)

    def _restore(self):
        try:
            self.root.deiconify()
            self.root.attributes('-topmost', True)
            self.root.geometry('%dx%d+%d+%d' % (self.W_STRIP, self.H_STRIP, self.x, self.y))
            self.root.update_idletasks()
            self.self_hwnd = self._top_hwnd() or self.self_hwnd
            self._force_top()
        except Exception:
            pass

    def _wait_foreground(self, hwnd, timeout=1.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if _fg_is(hwnd):
                return True
            time.sleep(0.04)
        return _fg_is(hwnd)

    def _wait_browser_window(self, timeout=6.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            b = find_browser_window(self.self_pid)
            if b:
                return b
            time.sleep(0.2)
        return 0

    def _do_shot(self):
        ok, msg = False, '未找到网页'
        tr = []
        try:
            img = ImageGrab.grab()                       # 主屏全屏（DPI aware → 真实像素）
            tr.append('grab %dx%d' % img.size)
            set_clipboard_image(img)
            tr.append('clip ok')
            b = find_browser_window(self.self_pid)
            if b:
                tr.append('title-match hwnd=%s' % b)
            else:
                # 当前标签页不是「卫戍协议」：优先打开本地 index.html（没有才开 GitHub Pages），
                # 轮询等窗口出现，再留 ~0.9s 让页面把 paste 监听挂好
                p = _open_html_page()
                tr.append('opened=%s' % (os.path.basename(p) if p else HTML_URL))
                b = self._wait_browser_window(6.0)
                tr.append('wait-browser hwnd=%s' % b)
                if b:
                    time.sleep(0.9)
            if b:
                fgok, tries = False, 0
                for tries in range(1, 4):
                    activate(b)
                    fgok = self._wait_foreground(b, 1.0)
                    if fgok:
                        break
                    time.sleep(0.12)
                tr.append('fg=%s try=%d' % (fgok, tries))
                if fgok:
                    time.sleep(0.40)                     # 等 Edge 从被游戏遮挡状态恢复
                    # 关键：把键盘焦点从地址栏/工具栏拉回网页内容
                    # （否则 Ctrl+V 落进地址栏 → 看起来"跳转了但页面没更新"）
                    r = wintypes.RECT()
                    cx = cy = 0
                    if user32.GetWindowRect(b, ctypes.byref(r)):
                        cx = r.left + 20                 # 网页左侧留白 / .wrap 的 18px 内边距，不触发任何按钮
                        cy = (r.top + r.bottom) // 2
                        cok = _click_at(cx, cy)
                        tr.append('focus-click=%s(%d,%d)' % (cok, cx, cy))
                        time.sleep(0.08)
                    ok = send_paste()
                    tr.append('paste=%s' % ok)
                    if ok:
                        time.sleep(0.12)
                        fg2 = _fg_is(b)
                        tr.append('fg2=%s' % fg2)
                        if not fg2 and cx:
                            for _k in range(2):          # 粘贴瞬间前台被抢走 → 重新置前、点焦点、再粘一次
                                activate(b)
                                if self._wait_foreground(b, 0.6):
                                    _click_at(cx, cy); time.sleep(0.08)
                                    tr.append('repaste=%s' % send_paste())
                                    break
                        time.sleep(0.30)                 # 让 Ctrl+V 先被网页收到，再恢复小条（避免小条抢回焦点）
                    else:
                        msg = '粘贴失败'
                else:
                    msg = '切网页失败'
        except Exception as e:
            msg = '失败'
            tr.append('ERR %r' % (e,))
        self._restore()
        self.flash('已发送 ✓' if ok else msg, ok)
        _note('shot_flow %s | %s' % ('OK' if ok else 'FAIL:' + msg, ' ; '.join(tr)))
        self.busy = False

    # ---------- 按钮 2：网页 ⇄ 游戏 ----------
    def toggle(self):
        if self.busy:
            return
        cur = self.last_other
        if cur and self._is_browser(cur):
            # 当前停在网页 → 回游戏
            g = self.game_hwnd if _is_alive_hwnd(self.game_hwnd) else guess_game_window(self.self_pid)
            if g and activate(g):
                self.flash('→ 游戏', True)
            else:
                self.flash('未找到游戏', False)
            return
        # 当前不是网页（游戏/桌面）→ 记住它，再切去网页
        if cur and cur not in (self.self_hwnd, 0):
            self.game_hwnd = cur
        b = find_browser_window(self.self_pid)
        if b and activate(b):
            self.flash('→ 网页', True)
        else:
            _open_html_page()
            self.flash('已打开网页', True)

    # ---------- 热键 ----------
    def _bind_hotkeys(self):
        try:
            hk = _HotkeyThread({
                1: (_HotkeyThread.MOD_CONTROL | _HotkeyThread.MOD_ALT, 0x42,
                    lambda: self._q.put('shot')),                     # Ctrl+Alt+B 截屏识别
                2: (_HotkeyThread.MOD_CONTROL | _HotkeyThread.MOD_ALT, 0x54,
                    lambda: self._q.put('toggle')),                   # Ctrl+Alt+T 切屏
                3: (_HotkeyThread.MOD_CONTROL | _HotkeyThread.MOD_ALT, 0x51,
                    lambda: self._q.put('quit')),                     # Ctrl+Alt+Q 退出
            })
            hk.daemon = True
            hk.start()
            self._hk = hk
        except Exception as e:
            print('hotkeys unavailable:', e, file=sys.stderr)

    def _pump(self):
        """Tk 主线程每 80ms 取一次热键事件（避免跨线程调用 Tk 导致热键偶发失效）。"""
        try:
            while True:
                ev = self._q.get_nowait()
                _note('hotkey ' + ev)
                if ev == 'shot':
                    self.shot_flow()
                elif ev == 'toggle':
                    self.toggle()
                elif ev == 'quit':
                    self.quit()
                    return
        except queue.Empty:
            pass
        except Exception as e:
            print('pump error:', e, file=sys.stderr)
        try:
            self.root.after(80, self._pump)
        except Exception:
            pass

    # ---------- 退出 ----------
    def quit(self):
        self._save_cfg()
        try:
            self.root.destroy()
        except Exception:
            pass

    def run(self):
        self.root.mainloop()


_MUTEX_HANDLE = None


def _single_instance():
    """只允许同时开一个小条；重复双击 exe 时直接退出。"""
    global _MUTEX_HANDLE
    try:
        k32 = ctypes.WinDLL('kernel32', use_last_error=True)
        k32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
        k32.CreateMutexW.restype = wintypes.HANDLE
        h = k32.CreateMutexW(None, False, MUTEX_NAME)
        if not h:
            return True
        if ctypes.get_last_error() == 183:          # ERROR_ALREADY_EXISTS
            return False
        _MUTEX_HANDLE = h
        return True
    except Exception:
        return True


if __name__ == '__main__':
    if not _single_instance():
        sys.exit(0)
    MiniPanel(test_shot=('--test-shot' in sys.argv)).run()
