# Opens a few Windows windows, captures them (including the title bar) to PNG, then closes them.
param([string]$Out)
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Text; using System.Runtime.InteropServices;
public static class Cap {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc p, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool SetWindowPos(IntPtr h, IntPtr a, int x, int y, int w, int hh, uint f);
  [DllImport("user32.dll")] public static extern bool PrintWindow(IntPtr h, IntPtr hdc, uint f);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr h, int a, out RECT r, int s);
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  public static IntPtr Find(string title) {
    IntPtr found = IntPtr.Zero;
    EnumWindows((h, l) => { if (!IsWindowVisible(h)) return true; var sb = new StringBuilder(256); GetWindowText(h, sb, 256);
      if (sb.ToString() == title) { found = h; return false; } return true; }, IntPtr.Zero);
    return found;
  }
}
'@
function Wait-Window($title) { for ($i = 0; $i -lt 40; $i++) { $h = [Cap]::Find($title); if ($h -ne [IntPtr]::Zero) { return $h }; Start-Sleep -Milliseconds 250 }; throw "no window: $title" }
function Save-Window($h, $file) {
  [void][Cap]::SetForegroundWindow($h); Start-Sleep -Milliseconds 700
  $r = New-Object Cap+RECT; [void][Cap]::GetWindowRect($h, [ref]$r)
  $f = New-Object Cap+RECT; [void][Cap]::DwmGetWindowAttribute($h, 9, [ref]$f, 16)   # visible frame bounds
  $w = $r.R - $r.L; $hh = $r.B - $r.T
  $bmp = New-Object System.Drawing.Bitmap $w, $hh
  $g = [System.Drawing.Graphics]::FromImage($bmp); $dc = $g.GetHdc()
  [void][Cap]::PrintWindow($h, $dc, 2); $g.ReleaseHdc($dc); $g.Dispose()
  $crop = New-Object System.Drawing.Rectangle ($f.L - $r.L), ($f.T - $r.T), ($f.R - $f.L), ($f.B - $f.T)
  $bmp.Clone($crop, $bmp.PixelFormat).Save($file, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
}
$shots = @(
  @{ Run = { Start-Process explorer.exe 'shell:MyComputerFolder' }; Title = 'This PC'; W = 1060; H = 640; File = 'explorer.png' },
  @{ Run = { Start-Process control.exe }; Title = 'Control Panel'; W = 1000; H = 600; File = 'controlpanel.png' },
  @{ Run = { Start-Process control.exe 'main.cpl,,1' }; Title = 'Mouse Properties'; W = 0; H = 0; File = 'mouse.png' },
  @{ Run = { Start-Process explorer.exe 'shell:::{26EE0668-A00A-44D7-9371-BEB064C98683}\1' }; Title = 'Appearance and Personalization'; W = 1000; H = 600; File = 'appearance.png' },
  @{ Run = { Start-Process control.exe 'folders' }; Title = 'File Explorer Options'; W = 0; H = 0; File = 'folderoptions.png' }
)
foreach ($s in $shots) {
  & $s.Run
  $h = Wait-Window $s.Title
  if ($s.W) { [void][Cap]::SetWindowPos($h, [IntPtr]::Zero, 120, 80, $s.W, $s.H, 0x4) }
  Start-Sleep -Milliseconds 1200
  Save-Window $h (Join-Path $Out $s.File)
  [void][Cap]::PostMessage($h, 0x10, [IntPtr]::Zero, [IntPtr]::Zero)
}
