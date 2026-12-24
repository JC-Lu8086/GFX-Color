# Executed after the original GUI definitions and extension module are loaded.
import ctypes, sys
from pathlib import Path
PROFILE_URL='https://www.rednote.com/user/profile/61bc9e3100000000210283c0'
def credit_link(root):
    import os
    def visit(event=None):
        os.startfile(PROFILE_URL)
    def find_label(parent):
        for child in parent.winfo_children():
            if child.winfo_class() in ('Label','TLabel') and str(child.cget('text')).strip()=='by HippsZ':
                return child
            found=find_label(child)
            if found is not None:return found
    credit=find_label(root)
    if credit is not None:
        credit.configure(text='原作者：HippsZ ↗',cursor='hand2',takefocus=True)
        credit.bind('<Button-1>',visit)
        credit.bind('<Return>',visit)
    else:
        menu=appenv['tk'].Menu(root)
        menu.add_command(label='FUJIRaw Bridge 原作者：HippsZ ↗',command=visit)
        root.configure(menu=menu)
old_convert=appenv['convert']
old_modes=appenv['UI_MODES'].copy()
appenv['CAMERAS'].update({b'GFX100':'GFX 100',b'GFX100S':'GFX 100S'})
appenv['UI_MODES']={
    'auto100':'3FR · 100 → X2D II / 50 → X1D',
    'gfx1':'3FR · 100 → X1D · 51 MP',
    'gfxt2':'直出 TIFF · X2D II · 102 MP',
    'gfxt1':'直出 TIFF · X1D · 102 MP',
    'gfxt2studio':'直出 TIFF · X2D II · 测试棚',
    'gfxt1studio':'直出 TIFF · X1D · 测试棚',
    'gfx2studio':'100 → X2D II · 测试棚白平衡',
    'gfx1studio':'100 → X1D · 测试棚白平衡',
    **old_modes}
def route(source,folder,profile='auto100',*args,**kwargs):
    is100=addon['model'](source) in (b'GFX100',b'GFX100S')
    if not is100:
        if profile=='auto100':profile='classic'
        if profile.startswith('gfx'):raise ValueError('50 系列请选自动或原版模式')
        return old_convert(source,folder,profile,*args,**kwargs)
    if profile.startswith('gfxt'):
        return addon['direct'](source,folder,'X1D' if profile.startswith('gfxt1') else 'X2D2',profile.endswith('studio'))
    if profile in ('classicii','ii'):raise ValueError('100 系列请选 X1D 或 X2D II')
    if profile not in ('auto100','gfx1','gfx2studio','gfx1studio','classic'):
        raise ValueError('100 系列不支持此旧模式')
    t='X1D' if profile in ('gfx1','gfx1studio','classic') else 'X2D2'
    return addon['convert'](source,folder,t,profile.endswith('studio'))
appenv['convert']=route
def start():
    flags={'--'+k:v for k,v in ((k,k) for k in appenv['MODES'])}
    flags.update({'--x2d2':'auto100','--x1d':'gfx1','--x2d2-studio':'gfx2studio',
                  '--x1d-studio':'gfx1studio','--original':'direct','--output':'studio'})
    flags.update({'--tiff-x2d2':'gfxt2','--tiff-x1d':'gfxt1','--tiff-x2d2-studio':'gfxt2studio','--tiff-x1d-studio':'gfxt1studio'})
    if len(sys.argv)>=4 and sys.argv[1] in flags:
        failed=False
        for filename in sys.argv[3:]:
            try:route(Path(filename),Path(sys.argv[2]),flags[sys.argv[1]])
            except Exception as error:
                failed=True
                if sys.stderr:print(error,file=sys.stderr)
        sys.exit(int(failed))
    ctypes.windll.user32.SetProcessDPIAware()
    root=appenv['tk'].Tk()
    window=appenv['Window'](root)
    root.title('FUJIRaw Bridge 原作者：HippsZ  |  GFX 100 / 100S Color 2 · experimental')
    credit_link(root)
    window.mode.configure(width=36)
    window.import_files(sys.argv[1:])
    root.mainloop()
if __name__=='__main__':start()

