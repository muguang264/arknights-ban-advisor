#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""卫戍协议 · ban 位流派推荐 —— 置顶小窗版
Ctrl+Alt+B 截屏识别 | Ctrl+Alt+Q 退出 | Ctrl+Alt+T 切换点击穿透(Windows)
支持 --image 预览本地图片（无需热键/截屏）。
"""
import os, sys, json, base64, argparse, threading
import numpy as np
from PIL import Image, ImageGrab
import tkinter as tk
import tkinter.font as tkfont

BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
import detector as D

# Windows 高 DPI：让截屏拿到真实像素，避免 125%/150% 缩放把游戏画面downscale后识别失真
if sys.platform == 'win32':
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)   # PER_MONITOR_DPI_AWARE
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

BG="#0e141b"; PANEL="#141c26"; FG="#dbe6f0"; DIM="#8a9aab"
OKC="#37e2c8"; AMBER="#ffb454"; RED="#ff7a7a"; LINE="#243140"

ID2CN={'kjeragShip':'谢拉格','siracusaShip':'叙拉古','kazimierzShip':'卡西米尔','ursusShip':'乌萨斯','lethaniaShip':'莱塔尼亚','yanShip':'炎','sargonShip':'萨尔贡','victoriaShip':'维多利亚','egirShip':'阿戈尔','iberiaShip':'伊比利亚','skillfulShip':'灵巧','steadShip':'坚守','miraShip':'奇迹','investShip':'投资人','raidShip':'突袭','indomShip':'不屈','maniShip':'调和','emptyShip':'协防干员','soloShip':'独行','suntShip':'绝技','docShip':'聚合','preciShip':'精准','swiftShip':'迅捷','deputShip':'助力','visiShip':'远见','arcaneShip':'奥术'}
CORE=set(['炎','萨尔贡','维多利亚','谢拉格','阿戈尔','叙拉古','卡西米尔','乌萨斯','伊比利亚','莱塔尼亚'])

def load_json(name):
    with open(os.path.join(BASE, name), encoding='utf-8') as f:
        return json.load(f)

def load_templates():
    raw=load_json('templates.json')
    return {k: np.frombuffer(base64.b64decode(v), dtype=np.uint8).reshape(128,128) for k,v in raw.items()}

PLAYSTYLES = load_json('playstyles.json')['playstyles']
OPERATORS = load_json('operators.json')
TEMPLATES = load_templates()

def op_ban_reason(op, bset):
    cores=[b for b in op.get('bonds',[]) if b in CORE]
    if cores:
        hit=[b for b in cores if b in bset]
        return ('核心「%s」被 ban' % '、'.join(hit)) if hit else None
    bonds=op.get('bonds',[])
    if bonds and all(b in bset for b in bonds):
        return '依赖盟约均已 ban'
    return None

def op_banned(op, bset): return op_ban_reason(op, bset) is not None

def op_groups(ps, bset):
    used=set(); out=[]
    for cov in ps.get('secondaryBonds', []):
        lst=[]
        for o in OPERATORS:
            if o.get('board') is False or o.get('universal') or o['name'] in used: continue
            if o.get('group'):
                if o['group'] != cov: continue
            else:
                if cov not in o.get('bonds', []): continue
            used.add(o['name']); lst.append(o)
        lst.sort(key=lambda o: o.get('tier', 99))
        if lst: out.append((cov, lst))
    return out

def compute_recs(bset):
    full=[]; deg=[]; ex=[]
    for idx, ps in enumerate(PLAYSTYLES):
        if ps['coreBond'] in bset:
            ex.append({'ps':ps, 'idx':idx}); continue
        hit=[b for b in ps.get('secondaryBonds', []) if b in bset]
        if not hit: full.append({'ps':ps, 'idx':idx})
        else: deg.append({'ps':ps, 'idx':idx, 'hit':hit})
    deg.sort(key=lambda it: (len(it['hit']), it['idx']))
    return full, deg, ex

def banned_set_from(res):
    s=set()
    for c in res['cells']:
        if not c['green']:
            s.add(ID2CN.get(c['id'], c['id']))
    return s

def capture_rgb(all_screens=False):
    im = ImageGrab.grab(all_screens=all_screens)
    return np.asarray(im.convert('RGB'))

def detect_image_path(path):
    a = np.asarray(Image.open(path).convert('RGB'))
    return D.detect(a, TEMPLATES)

class App:
    def __init__(self, image=None, clickthrough=None):
        self.root = tk.Tk()
        self.root.title('卫戍 ban 推荐')
        self.root.overrideredirect(True)
        self.root.attributes('-topmost', True)
        try: self.root.attributes('-alpha', 0.94)
        except Exception: pass
        self.root.configure(bg=BG)
        self._icon_img=None
        try:
            _ip=os.path.join(BASE,'app.png')
            if os.path.exists(_ip):
                self._icon_img=tk.PhotoImage(file=_ip)
                self.root.iconphoto(True,self._icon_img)
        except Exception:
            pass
        self.clickthrough = clickthrough
        self.busy=False
        self.fam = self.pick_font()
        self.W=384
        self.H=min(820, self.root.winfo_screenheight()-40)
        sw=self.root.winfo_screenwidth()
        self.root.geometry('%dx%d+%d+%d' % (self.W, self.H, sw-self.W-16, 18))
        self.build_ui()
        self.bind_hotkeys()
        if sys.platform=='win32' and clickthrough:
            self.root.after(300, lambda: self.set_clickthrough(True))
        if image:
            self.root.after(120, lambda: self.scan_image(image))

    def pick_font(self):
        fams=set(tkfont.families())
        for f in ['Microsoft YaHei UI','Microsoft YaHei','Noto Sans CJK SC','Noto Sans CJK JP','WenQuanYi Micro Hei','Source Han Sans SC','PingFang SC','DejaVu Sans']:
            if f in fams: return f
        return 'TkDefaultFont'

    def build_ui(self):
        hdr=tk.Frame(self.root,bg=PANEL,height=38); hdr.pack(fill='x',side='top')
        hdr.pack_propagate(False)
        title=tk.Label(hdr,text='卫戍 ban 推荐',bg=PANEL,fg=OKC,font=(self.fam,11,'bold'),anchor='w',padx=10)
        title.pack(side='left',fill='y')
        btn_q=tk.Button(hdr,text='✕',bg=PANEL,fg=DIM,activebackground=PANEL,activeforeground=RED,border=0,font=(self.fam,11),command=self.quit,width=2)
        btn_q.pack(side='right')
        btn_s=tk.Button(hdr,text='识别',bg=PANEL,fg=FG,activebackground=LINE,activeforeground=OKC,border=0,font=(self.fam,10),command=self.scan,padx=8)
        btn_s.pack(side='right')
        btn_t=tk.Button(hdr,text='穿透',bg=PANEL,fg=DIM,activebackground=LINE,activeforeground=AMBER,border=0,font=(self.fam,9),command=self.toggle_click,padx=8)
        btn_t.pack(side='right')
        for w in (hdr,title):
            w.bind('<Button-1>', self.start_move); w.bind('<B1-Motion>', self.do_move)

        self.status=tk.Label(self.root,text='Ctrl+Alt+B 识别',bg=BG,fg=DIM,font=(self.fam,9),anchor='w',padx=10,pady=4)
        self.status.pack(fill='x',side='bottom')

        body=tk.Frame(self.root,bg=BG); body.pack(fill='both',expand=True)
        self.text=tk.Text(body,bg=BG,fg=FG,font=(self.fam,10),wrap='word',border=0,highlightthickness=0,padx=12,pady=10,spacing1=1,spacing3=2,cursor='arrow')
        sb=tk.Scrollbar(body,command=self.text.yview)
        self.text.configure(yscrollcommand=sb.set)
        sb.pack(side='right',fill='y'); self.text.pack(side='left',fill='both',expand=True)
        self.text.tag_configure('dim',foreground=DIM)
        self.text.tag_configure('op',foreground=FG)
        self.text.tag_configure('opban',foreground=RED,overstrike=True)
        self.text.tag_configure('banword',foreground=RED,overstrike=True)
        self.text.tag_configure('secban',foreground=AMBER,font=(self.fam,10,'bold'))
        self.text.tag_configure('h_ok',foreground=OKC,font=(self.fam,11,'bold'))
        self.text.tag_configure('h_deg',foreground=AMBER,font=(self.fam,11,'bold'))
        self.text.tag_configure('h_ex',foreground=RED,font=(self.fam,11,'bold'))
        self.text.tag_configure('t_ok',foreground=OKC,font=(self.fam,10,'bold'))
        self.text.tag_configure('t_deg',foreground=AMBER,font=(self.fam,10,'bold'))
        self.text.tag_configure('t_ex',foreground=RED,font=(self.fam,10,'bold'))
        self.text.configure(state='disabled')
        self.text.insert('end','\n  等待截屏识别…\n\n  把游戏停在 ban 位界面，按 Ctrl+Alt+B\n  或点右上角「识别」。', ('dim',))
        self.text.configure(state='disabled')

    # ---- window move ----
    def start_move(self,e): self._ox=e.x_root-self.root.winfo_x(); self._oy=e.y_root-self.root.winfo_y()
    def do_move(self,e): self.root.geometry('+%d+%d'%(e.x_root-self._ox, e.y_root-self._oy))

    # ---- click-through (Windows) ----
    def set_clickthrough(self,on):
        if sys.platform!='win32': return
        try:
            import ctypes
            hwnd=self.root.winfo_id()
            GWL_EXSTYLE=-20; WS_EX_TRANSPARENT=0x20; WS_EX_NOACTIVATE=0x08000000
            get=ctypes.windll.user32.GetWindowLongW; setw=ctypes.windll.user32.SetWindowLongW
            st=get(hwnd,GWL_EXSTYLE)
            st=(st|WS_EX_TRANSPARENT|WS_EX_NOACTIVATE) if on else (st & ~(WS_EX_TRANSPARENT|WS_EX_NOACTIVATE))
            setw(hwnd,GWL_EXSTYLE,st)
            self.clickthrough=on
            self.set_status('点击穿透：'+('开（用热键操作）' if on else '关'))
        except Exception as e:
            self.set_status('切换点击穿透失败：'+str(e))

    # ---- hotkeys ----
    def bind_hotkeys(self):
        try:
            from pynput import keyboard
            hk=keyboard.GlobalHotKeys({
                '<ctrl>+<alt>+b': lambda: self.root.after(0, self.scan),
                '<ctrl>+<alt>+q': lambda: self.root.after(0, self.quit),
                '<ctrl>+<alt>+t': lambda: self.root.after(0, self.toggle_click),
            })
            hk.daemon=True; hk.start(); self._hk=hk
            self.set_status('就绪 · Ctrl+Alt+B 识别')
        except Exception:
            self.set_status('未装 pynput，热键不可用；可点「识别」')

    def toggle_click(self):
        self.set_clickthrough(not self.clickthrough)

    def set_status(self,msg):
        try: self.status.config(text=msg)
        except Exception: pass

    # ---- capture / detect ----
    def scan(self):
        if self.busy: return
        self.busy=True
        self.set_status('识别中…')
        self.root.withdraw()
        self.root.after(140, self._capture_then_detect)

    def _capture_then_detect(self):
        try:
            try:
                a=capture_rgb()
                res=D.detect(a, TEMPLATES)
            except Exception:
                # 主屏没截到完整面板时（多显示器 / 游戏在副屏），再试一次整个虚拟桌面
                a=capture_rgb(all_screens=True)
                res=D.detect(a, TEMPLATES)
            self.render(res)
            self.set_status('识别完成 · %d 个盟约' % len(res['cells']))
        except Exception as e:
            self.set_status('识别失败：'+str(e))
        finally:
            self.root.deiconify(); self.root.attributes('-topmost', True)
            if sys.platform=='win32' and self.clickthrough: self.set_clickthrough(True)
            self.busy=False

    def scan_image(self, path):
        try:
            res=detect_image_path(path)
            self.render(res)
            self.set_status('识别完成 · '+os.path.basename(path))
        except Exception as e:
            self.set_status('识别失败：'+str(e)); raise

    # ---- render ----
    def render(self, res):
        bset=banned_set_from(res)
        full,deg,ex=compute_recs(bset)
        t=self.text; t.configure(state='normal'); t.delete('1.0','end')
        self._line_ban(t,bset)
        self._line_universal(t,bset)
        t.insert('end','\n')
        self._section(t,'● 完全可玩','ok','t_ok',full,bset,True)
        self._section(t,'● 降级可玩','deg','t_deg',deg,bset,True)
        self._section(t,'● 排除','ex','t_ex',ex,bset,False)
        t.configure(state='disabled')

    def _line_ban(self,t,bset):
        t.insert('end','本局被 ban：','dim')
        names=list(bset)
        if not names:
            t.insert('end','无','dim')
        else:
            for i,n in enumerate(names):
                t.insert('end',n,'banword')
                if i<len(names)-1: t.insert('end','  ','dim')
        t.insert('end','\n')

    def _line_universal(self,t,bset):
        uni=sorted([o for o in OPERATORS if o.get('universal') and o.get('board') is not False],key=lambda o:o.get('tier',99))
        if not uni: return
        t.insert('end','通用叠层：','dim')
        for o in uni:
            rs=op_ban_reason(o,bset)
            t.insert('end',o.get('short',o['name']), 'opban' if rs else 'op')
            t.insert('end','  ')

    def _section(self,t,title,hkey,tkey,items,bset,show_ops):
        t.insert('end',title+'\n','h_'+hkey)
        if not items:
            t.insert('end','  无\n\n','dim'); return
        for it in items:
            ps=it['ps']
            t.insert('end','  '); t.insert('end',ps['abbr'],tkey)
            t.insert('end','  '+ps.get('carry','')+'\n','dim')
            if it.get('hit'):
                t.insert('end','    被ban次要：','dim')
                for b in it['hit']: t.insert('end',b+' ','secban')
                t.insert('end','\n')
            if show_ops:
                for cov,ops in op_groups(ps,bset):
                    t.insert('end','    '+cov+'  ','dim')
                    for o in ops:
                        rs=op_ban_reason(o,bset)
                        t.insert('end',o.get('short',o['name'])+'  ', 'opban' if rs else 'op')
                    t.insert('end','\n')
            else:
                t.insert('end','    核心 '+'、'.join([ps['coreBond']])+' 被 ban\n','dim')
            t.insert('end','\n')

    def quit(self):
        try:
            if getattr(self,'_hk',None): self._hk.stop()
        except Exception: pass
        self.root.destroy()

    def run(self):
        self.root.mainloop()

def enable_dpi_awareness():
    if sys.platform!='win32': return
    try:
        import ctypes
        try: ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception: ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

def main():
    enable_dpi_awareness()
    ap=argparse.ArgumentParser()
    ap.add_argument('--image', help='预览本地图片')
    ap.add_argument('--clickthrough', dest='clickthrough', action='store_true', default=(sys.platform=='win32'))
    ap.add_argument('--no-clickthrough', dest='clickthrough', action='store_false')
    args=ap.parse_args()
    App(image=args.image, clickthrough=args.clickthrough).run()

if __name__=='__main__':
    main()
