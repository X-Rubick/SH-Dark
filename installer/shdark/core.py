"""Install / uninstall logic for SH Dark (Windows 10 and 11). Runs elevated."""
import ctypes
import io
import os
import shutil
import struct
import sys
import time
import winreg
import zipfile
from ctypes import wintypes

from . import pe
from .palette import NAV, darken_surface, recolor_saturated, family

WINDIR = os.environ.get('SystemRoot', r'C:\Windows')
THEMES = os.path.join(WINDIR, 'Resources', 'Themes')
THEME_DIR = os.path.join(THEMES, 'SHDark')
THEME_FILE = os.path.join(THEMES, 'SHDark.theme')
CURSOR_DIR = os.path.join(WINDIR, 'Cursors', 'SHDark')
SYSRES = os.path.join(WINDIR, 'SystemResources')
DATA = os.path.join(os.environ.get('ProgramData', r'C:\ProgramData'), 'SH Dark')
BACKUP = os.path.join(DATA, 'backup')
PENDING = os.path.join(DATA, 'pending')

EDITIONS = {'10': 'SHDark', '11': 'SHDark11'}

# Hard-coded light bitmaps Windows uses where no theme can reach
PANELS = {
    'shell32.dll.mun': {633: NAV, 635: NAV},    # Control Panel side pane / home header
    'Taskmgr.exe.mun': {31212: None},           # Task Manager strip
}

CURSORS = {  # registry value -> file in the cursor pack
    'Arrow': 'pointer.cur', 'Help': 'help.cur', 'AppStarting': 'working.ani', 'Wait': 'busy.ani',
    'Crosshair': 'precision.cur', 'IBeam': 'beam.cur', 'NWPen': 'handwriting.cur', 'No': 'unavailable.cur',
    'SizeNS': 'vert.cur', 'SizeWE': 'horz.cur', 'SizeNWSE': 'dgn1.cur', 'SizeNESW': 'dgn2.cur',
    'SizeAll': 'move.cur', 'UpArrow': 'alternate.cur', 'Hand': 'link.cur', 'Pin': 'pin.cur', 'Person': 'person.cur',
}
SCHEME_ORDER = ['Arrow', 'Help', 'AppStarting', 'Wait', 'Crosshair', 'IBeam', 'NWPen', 'No', 'SizeNS', 'SizeWE',
                'SizeNWSE', 'SizeNESW', 'SizeAll', 'UpArrow', 'Hand', 'Pin', 'Person']
DEFAULT_CURSORS = {
    'AppStarting': 'aero_working.ani', 'Arrow': 'aero_arrow.cur', 'Hand': 'aero_link.cur', 'Help': 'aero_helpsel.cur',
    'No': 'aero_unavail.cur', 'NWPen': 'aero_pen.cur', 'SizeAll': 'aero_move.cur', 'SizeNESW': 'aero_nesw.cur',
    'SizeNS': 'aero_ns.cur', 'SizeNWSE': 'aero_nwse.cur', 'SizeWE': 'aero_ew.cur', 'UpArrow': 'aero_up.cur',
    'Wait': 'aero_busy.ani', 'Pin': 'aero_pin.cur', 'Person': 'aero_person.cur',
}
CURSOR_PAGE = 'https://www.deviantart.com/jepricreations/art/Windows-11-Cursors-Concept-HDPI-890672103'
SECUREUX_PAGE = 'https://github.com/namazso/SecureUxTheme/releases/latest'


def resource(*parts):
    base = getattr(sys, '_MEIPASS', os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(base, *parts)


# ---------------------------------------------------------------- checks
def windows_build():
    v = sys.getwindowsversion()
    return v.major, v.build


def supported():
    major, build = windows_build()
    return major == 10


def detected_edition():
    return '11' if windows_build()[1] >= 22000 else '10'


def secureux_installed():
    try:
        k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                           r'SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\winlogon.exe')
        return 'secureuxtheme' in str(winreg.QueryValueEx(k, 'VerifierDlls')[0]).lower()
    except OSError:
        return False


def theme_installed():
    return os.path.exists(os.path.join(THEME_DIR, 'SHDark.msstyles'))


def installed():
    return theme_installed() or os.path.exists(CURSOR_DIR)


def active():
    try:
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\ThemeManager')
        return 'shdark' in str(winreg.QueryValueEx(k, 'DllName')[0]).lower()
    except OSError:
        return False


# ---------------------------------------------------------------- win32 helpers
k32 = ctypes.WinDLL('kernel32', use_last_error=True)
u32 = ctypes.WinDLL('user32', use_last_error=True)
adv = ctypes.WinDLL('advapi32', use_last_error=True)
k32.MoveFileExW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
u32.SystemParametersInfoW.argtypes = [wintypes.UINT, wintypes.UINT, ctypes.c_void_p, wintypes.UINT]
u32.SetSysColors.argtypes = [ctypes.c_int, ctypes.POINTER(ctypes.c_int), ctypes.POINTER(wintypes.DWORD)]
k32.GetCurrentProcess.restype = wintypes.HANDLE
k32.LocalFree.argtypes = [ctypes.c_void_p]
adv.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD, ctypes.POINTER(wintypes.HANDLE)]
adv.LookupPrivilegeValueW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_void_p]
adv.AdjustTokenPrivileges.argtypes = [wintypes.HANDLE, wintypes.BOOL, ctypes.c_void_p, wintypes.DWORD,
                                      ctypes.c_void_p, ctypes.c_void_p]
adv.GetNamedSecurityInfoW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, wintypes.DWORD] + [ctypes.POINTER(ctypes.c_void_p)] * 5
adv.GetNamedSecurityInfoW.restype = wintypes.DWORD
adv.SetNamedSecurityInfoW.argtypes = [wintypes.LPWSTR, ctypes.c_int, wintypes.DWORD] + [ctypes.c_void_p] * 4
adv.SetNamedSecurityInfoW.restype = wintypes.DWORD


def _set(root, path, name, value, kind=winreg.REG_SZ):
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, kind, value)


def _get(root, path, name, default=None):
    try:
        with winreg.OpenKey(root, path) as k:
            return winreg.QueryValueEx(k, name)[0]
    except OSError:
        return default


def _enable_privilege(name):
    class LUID(ctypes.Structure):
        _fields_ = [('Low', wintypes.DWORD), ('High', wintypes.LONG)]

    class TP(ctypes.Structure):
        _fields_ = [('Count', wintypes.DWORD), ('Luid', LUID), ('Attr', wintypes.DWORD)]

    tok = wintypes.HANDLE()
    adv.OpenProcessToken(k32.GetCurrentProcess(), 0x28, ctypes.byref(tok))
    tp = TP(1, LUID(), 2)
    adv.LookupPrivilegeValueW(None, name, ctypes.byref(tp.Luid))
    adv.AdjustTokenPrivileges(tok, False, ctypes.byref(tp), 0, None, None)


def _copy_security(src, dst):
    """Give dst exactly src's owner/group/DACL (needs SeRestorePrivilege)."""
    _enable_privilege('SeRestorePrivilege')
    _enable_privilege('SeTakeOwnershipPrivilege')
    sd = ctypes.c_void_p()
    owner, group, dacl = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
    info = 0x1 | 0x2 | 0x4  # OWNER | GROUP | DACL
    if adv.GetNamedSecurityInfoW(src, 1, info, ctypes.byref(owner), ctypes.byref(group), ctypes.byref(dacl),
                                 None, ctypes.byref(sd)):
        raise OSError('read permissions')
    try:
        if adv.SetNamedSecurityInfoW(dst, 1, info | 0x80000000, owner, group, dacl, None):  # PROTECTED_DACL
            raise OSError('write permissions')
    finally:
        k32.LocalFree(sd)


def _replace_on_restart(staged, target):
    _set(winreg.HKEY_LOCAL_MACHINE, r'SYSTEM\CurrentControlSet\Control\Session Manager',
         'AllowProtectedRenames', 1, winreg.REG_DWORD)
    if not k32.MoveFileExW(staged, target, 0x1 | 0x4):  # REPLACE_EXISTING | DELAY_UNTIL_REBOOT
        raise ctypes.WinError(ctypes.get_last_error())


# ---------------------------------------------------------------- theme files
def _copy_over(src, dst):
    try:
        return shutil.copy2(src, dst)
    except OSError:
        if not os.path.exists(dst):
            raise
    aside = '%s.%d.old' % (dst, time.time_ns())
    os.replace(dst, aside)
    k32.MoveFileExW(aside, None, 0x4)
    return shutil.copy2(src, dst)


def copy_theme(edition):
    shutil.copytree(resource('theme', EDITIONS[edition]), THEME_DIR, copy_function=_copy_over, dirs_exist_ok=True)


def write_theme_file(with_cursors):
    wallpaper = _get(winreg.HKEY_CURRENT_USER, r'Control Panel\Desktop', 'Wallpaper', '')
    style = _get(winreg.HKEY_CURRENT_USER, r'Control Panel\Desktop', 'WallpaperStyle', '10')
    lines = ['[Theme]', 'DisplayName=SH Dark', 'SetLogonBackground=0', '', r'[Control Panel\Cursors]']
    for key in ['AppStarting', 'Arrow', 'Crosshair', 'Hand', 'Help', 'IBeam', 'No', 'NWPen', 'SizeAll',
                'SizeNESW', 'SizeNS', 'SizeNWSE', 'SizeWE', 'UpArrow', 'Wait']:
        if with_cursors:
            lines.append('%s=%%SystemRoot%%\\Cursors\\SHDark\\%s' % (key, CURSORS[key]))
        else:
            lines.append('%s=%s' % (key, ('%SystemRoot%\\cursors\\' + DEFAULT_CURSORS[key]) if key in DEFAULT_CURSORS else ''))
    lines.append('DefaultValue=' + ('SH Dark' if with_cursors else 'Windows Default'))
    lines += ['', r'[Control Panel\Desktop]', 'Wallpaper=' + wallpaper, 'TileWallpaper=0',
              'WallpaperStyle=%s' % style, 'Pattern=', '',
              '[VisualStyles]', r'Path=%SystemRoot%\Resources\Themes\SHDark\SHDark.msstyles',
              'ColorStyle=NormalColor', 'Size=NormalSize', 'AutoColorization=0', 'ColorizationColor=0XC4292929',
              'SystemMode=Dark', 'AppMode=Dark', 'VisualStyleVersion=10', '',
              '[boot]', 'SCRNSAVE.EXE=', '', '[MasterThemeSelector]', 'MTSM=RJSPBS', '',
              '[Sounds]', 'SchemeName=@mmres.dll,-800', '']
    with open(THEME_FILE, 'w', encoding='utf-16') as f:
        f.write('\r\n'.join(lines))


# ---------------------------------------------------------------- cursors
def _cursor_files(src):
    """Read the cursor pack from a .zip or folder -> {filename: bytes}."""
    want = set(CURSORS.values())
    found = {}
    if zipfile.is_zipfile(src):
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                b = os.path.basename(n).lower()
                if b in want and b not in found:
                    found[b] = z.read(n)
    else:
        for root, _, files in os.walk(src):
            for fn in files:
                if fn.lower() in want and fn.lower() not in found:
                    with open(os.path.join(root, fn), 'rb') as f:
                        found[fn.lower()] = f.read()
    return found if want <= set(found) else None


def cursor_pack_ok(src):
    return _cursor_files(src) is not None


def _recolor_icon(d, base):
    n = struct.unpack_from('<H', d, base + 4)[0]
    for i in range(n):
        size, off = struct.unpack_from('<II', d, base + 6 + 16 * i + 8)
        o = base + off
        hs, w, h2 = struct.unpack_from('<Iii', d, o)
        if struct.unpack_from('<H', d, o + 14)[0] != 32:
            continue
        p0, cnt = o + hs, w * (h2 // 2)
        px = [(d[p0 + 4 * k + 2], d[p0 + 4 * k + 1], d[p0 + 4 * k], d[p0 + 4 * k + 3]) for k in range(cnt)]
        sat = {}
        import colorsys
        for k, (r, g, b, a) in enumerate(px):
            hh, l, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
            if a and s > 0.25 and 0.08 < l < 0.95:
                sat.setdefault(family(hh * 360), []).append((k, l))
        refs = {fam: sorted(l for _, l in v)[len(v) // 2] for fam, v in sat.items()}
        for v in sat.values():
            for k, _ in v:
                r, g, b, a = px[k]
                nr, ng, nb = recolor_saturated(r, g, b, refs)
                d[p0 + 4 * k:p0 + 4 * k + 3] = bytes((nb, ng, nr))


def _recolor_cursor(data):
    d = bytearray(data)
    if d[:4] == b'RIFF':
        o = 12
        while o + 8 <= len(d):
            cid, sz = bytes(d[o:o + 4]), struct.unpack_from('<I', d, o + 4)[0]
            if cid == b'LIST' and d[o + 8:o + 12] == b'fram':
                p = o + 12
                while p < o + 8 + sz:
                    s2 = struct.unpack_from('<I', d, p + 4)[0]
                    if d[p:p + 4] == b'icon':
                        _recolor_icon(d, p + 8)
                    p += 8 + s2 + (s2 & 1)
            o += 8 + sz + (sz & 1)
    else:
        _recolor_icon(d, 0)
    return bytes(d)


def install_cursors(src):
    files = _cursor_files(src)
    os.makedirs(CURSOR_DIR, exist_ok=True)
    for name, data in files.items():
        with open(os.path.join(CURSOR_DIR, name), 'wb') as f:
            f.write(_recolor_cursor(data))
    scheme = ','.join('%%SystemRoot%%\\Cursors\\SHDark\\%s' % CURSORS[k] for k in SCHEME_ORDER)
    _set(winreg.HKEY_CURRENT_USER, r'Control Panel\Cursors\Schemes', 'SH Dark', scheme, winreg.REG_EXPAND_SZ)


def _use_cursors(paths, scheme, source):
    key = r'Control Panel\Cursors'
    for name in SCHEME_ORDER:
        _set(winreg.HKEY_CURRENT_USER, key, name, paths.get(name, ''), winreg.REG_EXPAND_SZ)
    _set(winreg.HKEY_CURRENT_USER, key, '', scheme)
    _set(winreg.HKEY_CURRENT_USER, key, 'Scheme Source', source, winreg.REG_DWORD)
    u32.SystemParametersInfoW(0x57, 0, None, 3)


def apply_cursors():
    _use_cursors({k: '%SystemRoot%\\Cursors\\SHDark\\' + v for k, v in CURSORS.items()}, 'SH Dark', 1)


def reset_cursors():
    current = str(_get(winreg.HKEY_CURRENT_USER, r'Control Panel\Cursors', 'Arrow', '')).lower()
    if '\\cursors\\shdark\\' in current:
        _use_cursors({k: '%SystemRoot%\\cursors\\' + v for k, v in DEFAULT_CURSORS.items()}, 'Windows Default', 2)


# ---------------------------------------------------------------- system panels
def _read(path):
    with open(path, 'rb') as f:
        return f.read()


def _darkened(original, ids):
    d = bytearray(original)
    changed = False
    for rid, base in ids.items():
        data, fo = pe.find(d, 2, rid)
        if data is None:
            continue
        hs, w, h = struct.unpack_from('<Iii', data, 0)
        bpp, comp, nc = struct.unpack_from('<H', data, 14)[0], struct.unpack_from('<I', data, 16)[0], struct.unpack_from('<I', data, 32)[0]
        if bpp <= 8:
            n, po = nc or (1 << bpp), fo + hs
            for i in range(n):
                b, g, r = d[po + 4 * i:po + 4 * i + 3]
                if (r + g + b) / 3 < 150:
                    continue  # already dark: leave alone
                nr, ng, nb = darken_surface(r, g, b, base or 0x1E1E1E)
                d[po + 4 * i:po + 4 * i + 3] = bytes((nb, ng, nr))
            changed = True
        elif bpp in (24, 32) and comp in (0, 3):
            B = bpp // 8
            row_bytes = ((w * bpp + 31) // 32) * 4
            p0 = fo + hs + (12 if comp == 3 and hs == 40 else 0)
            for y in range(abs(h)):
                for x in range(w):
                    q = p0 + y * row_bytes + x * B
                    b, g, r = d[q:q + 3]
                    if (r + g + b) / 3 < 150:
                        continue  # already dark: leave alone
                    nr, ng, nb = darken_surface(r, g, b, base or 0x1E1E1E)
                    d[q:q + 3] = bytes((nb, ng, nr))
            changed = True
    return bytes(d) if changed else None


def patch_panels():
    os.makedirs(BACKUP, exist_ok=True)
    os.makedirs(PENDING, exist_ok=True)
    for name, ids in PANELS.items():
        live = os.path.join(SYSRES, name)
        if not os.path.exists(live):
            continue
        original = _read(live)
        data = _darkened(original, ids)
        if data is None or data == original:
            continue
        shutil.copy2(live, os.path.join(BACKUP, name))
        staged = os.path.join(PENDING, name)
        if os.path.exists(staged):
            os.chmod(staged, 0o666)
            os.remove(staged)
        with open(staged, 'wb') as f:
            f.write(data)
        _copy_security(live, staged)
        _replace_on_restart(staged, live)


def restore_panels():
    restored = False
    os.makedirs(PENDING, exist_ok=True)
    for name, ids in PANELS.items():
        backup, live = os.path.join(BACKUP, name), os.path.join(SYSRES, name)
        if not os.path.exists(backup) or not os.path.exists(live):
            continue
        original = _read(backup)
        if _read(live) not in (original, _darkened(original, ids)):
            continue
        staged = os.path.join(PENDING, name)
        if os.path.exists(staged):
            os.chmod(staged, 0o666)
            os.remove(staged)
        shutil.copy2(backup, staged)
        _copy_security(live, staged)
        _replace_on_restart(staged, live)
        restored = True
    return restored


# ---------------------------------------------------------------- applying
def open_themes():
    os.startfile('ms-settings:themes')


def set_visual_style(path):
    """uxtheme ordinal 65 (SetSystemVisualStyle)."""
    ux = ctypes.WinDLL('uxtheme')
    k32.GetProcAddress.restype = ctypes.c_void_p
    k32.GetProcAddress.argtypes = [wintypes.HMODULE, ctypes.c_void_p]
    addr = k32.GetProcAddress(ux._handle, 65)
    proto = ctypes.WINFUNCTYPE(ctypes.c_long, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int)
    return proto(addr)(path, 'NormalColor', 'NormalSize', 0)


def finish(with_cursors):
    """After the user picked SH Dark in Settings: make sure the style is on and colors are complete."""
    set_visual_style(os.path.join(THEME_DIR, 'SHDark.msstyles'))
    _set(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\DWM', 'ColorPrevalence', 1, winreg.REG_DWORD)
    _set(winreg.HKEY_CURRENT_USER, r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize',
         'ColorPrevalence', 1, winreg.REG_DWORD)
    colors = {'Hilight': '31 99 145', 'MenuHilight': '31 99 145', 'GrayText': '138 138 138'}
    for k, v in colors.items():
        _set(winreg.HKEY_CURRENT_USER, r'Control Panel\Colors', k, v)
    idx = (ctypes.c_int * 3)(13, 29, 17)
    val = (wintypes.DWORD * 3)(0x0091631F, 0x0091631F, 0x008A8A8A)
    u32.SetSysColors(3, idx, val)
    if with_cursors:
        for k in ('Pin', 'Person'):
            _set(winreg.HKEY_CURRENT_USER, r'Control Panel\Cursors', k,
                 '%SystemRoot%\\Cursors\\SHDark\\' + CURSORS[k], winreg.REG_EXPAND_SZ)
        u32.SystemParametersInfoW(0x57, 0, None, 3)


VERSION = '1.2'
UNINSTALL_KEY = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SH Dark'
SETUP_COPY = os.path.join(DATA, 'SH Dark Setup.exe')


def register_uninstall():
    """Adds SH Dark to Settings > Apps, pointing at a kept copy of this installer."""
    if getattr(sys, 'frozen', False) and os.path.abspath(sys.executable).lower() != SETUP_COPY.lower():
        os.makedirs(DATA, exist_ok=True)
        shutil.copy2(sys.executable, SETUP_COPY)
    exe = '"%s"' % SETUP_COPY
    values = {
        'DisplayName': 'SH Dark', 'DisplayVersion': VERSION, 'Publisher': 'SH Dark',
        'DisplayIcon': SETUP_COPY + ',0', 'UninstallString': exe + ' --uninstall',
        'QuietUninstallString': exe + ' --uninstall', 'InstallLocation': THEME_DIR,
    }
    for k, v in values.items():
        _set(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY, k, v)
    for k in ('NoModify', 'NoRepair'):
        _set(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY, k, 1, winreg.REG_DWORD)


def unregister_uninstall():
    try:
        winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, UNINSTALL_KEY)
    except OSError:
        pass
    if os.path.exists(SETUP_COPY):  # can't delete a running exe: remove it on the next restart
        k32.MoveFileExW(SETUP_COPY, None, 0x4)


def remove_files():
    for p in (THEME_FILE,):
        if os.path.exists(p):
            os.remove(p)
    for d in (THEME_DIR, CURSOR_DIR):
        shutil.rmtree(d, ignore_errors=True)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r'Control Panel\Cursors\Schemes', 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, 'SH Dark')
    except OSError:
        pass


def restart():
    os.system('shutdown /r /t 0')
