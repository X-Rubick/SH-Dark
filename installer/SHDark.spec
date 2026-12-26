# PyInstaller spec - build with:  pyinstaller installer/SHDark.spec  (from the repo root)
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, '..'))

a = Analysis(
    [os.path.join(ROOT, 'installer', 'main.py')],
    pathex=[os.path.join(ROOT, 'installer')],
    datas=[
        (os.path.join(ROOT, 'theme', 'SHDark'), os.path.join('theme', 'SHDark')),
        (os.path.join(ROOT, 'theme', 'SHDark11'), os.path.join('theme', 'SHDark11')),
        (os.path.join(ROOT, 'assets', 'icon.png'), 'assets'),
        (os.path.join(ROOT, 'assets', 'preview.png'), 'assets'),
        (os.path.join(ROOT, 'assets', 'check.svg'), 'assets'),
    ],
    excludes=['numpy', 'PIL', 'tkinter', 'unittest', 'pydoc', 'email', 'http', 'xml'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas,
    name='SH Dark Setup',
    icon=os.path.join(ROOT, 'assets', 'icon.ico'),
    console=False,
    uac_admin=True,
    upx=False,
)
