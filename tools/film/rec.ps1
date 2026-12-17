# Records only the Telegram Desktop window to clips\<name>.webm (VP9, 15 fps) until clips\.stop exists.
# Uses the ffmpeg that ships with Playwright, so nothing extra is installed.
# Usage:  & .\tools\film\rec.ps1 A3-photo        (stop:  New-Item clips\.stop)
param([Parameter(Mandatory = $true)][string]$Name, [int]$Fps = 15, [string]$Process = 'Telegram',
      [int]$CropTop = 0,   # CropTop: pixels to cut from the top, e.g. a browser's tab strip and address bar
      [double]$CropLeftFrac = 0)   # share of the window width to drop on the left, e.g. Telegram's chat list
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System; using System.Runtime.InteropServices;
public class RecWin {
  [StructLayout(LayoutKind.Sequential)] public struct RECT { public int L, T, R, B; }
  [DllImport("user32.dll")] public static extern bool SetProcessDPIAware();
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr h, out RECT r);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc f, IntPtr l);
  // Telegram's notification popups are separate windows: pick its largest visible one (the chat)
  public static RECT Largest(uint pid) {
    RECT best = new RECT(); long area = 0;
    EnumWindows((h, l) => {
      uint p; GetWindowThreadProcessId(h, out p);
      if (p == pid && IsWindowVisible(h)) { RECT r; GetWindowRect(h, out r);
        long a = (long)(r.R - r.L) * (r.B - r.T); if (a > area) { area = a; best = r; } }
      return true; }, IntPtr.Zero);
    return best;
  }
}
'@
[RecWin]::SetProcessDPIAware() | Out-Null
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$clips = Join-Path $root 'clips'; New-Item -ItemType Directory -Force $clips | Out-Null
$stop = Join-Path $clips '.stop'; if (Test-Path $stop) { Remove-Item $stop }
$out = Join-Path $clips "$Name.webm"
$ffmpeg = Get-ChildItem (Join-Path $clips ".bin\ffmpeg.exe"), "$env:LOCALAPPDATA\ms-playwright\ffmpeg-*\ffmpeg-win64.exe", "$env:USERPROFILE\AppData\Local\ms-playwright\ffmpeg-*\ffmpeg-win64.exe" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $ffmpeg) { throw "Playwright's ffmpeg not found: run 'npx playwright install ffmpeg'" }
$r = New-Object RecWin+RECT; $area = 0
foreach ($pr in Get-Process $Process) {      # browsers run many processes: take the largest window of any
  $c = [RecWin]::Largest([uint32]$pr.Id); $a = [long]($c.R - $c.L) * ($c.B - $c.T)
  if ($a -gt $area) { $area = $a; $r = $c } }
$r.T += $CropTop
$r.L += [int](($r.R - $r.L) * $CropLeftFrac)
$w = ($r.R - $r.L) - (($r.R - $r.L) % 2); $h = ($r.B - $r.T) - (($r.B - $r.T) % 2)

# This ffmpeg build has no pipe input, so frames go to a temporary .mjpeg file and are encoded at the end.
$raw = Join-Path $clips "$Name.mjpeg"
$in = [System.IO.File]::Create($raw)

$bmp = New-Object System.Drawing.Bitmap $w, $h
$g = [System.Drawing.Graphics]::FromImage($bmp)
$codec = [System.Drawing.Imaging.ImageCodecInfo]::GetImageEncoders() | Where-Object { $_.MimeType -eq 'image/jpeg' }
$ep = New-Object System.Drawing.Imaging.EncoderParameters 1
$ep.Param[0] = New-Object System.Drawing.Imaging.EncoderParameter ([System.Drawing.Imaging.Encoder]::Quality), 92L
$frame = [TimeSpan]::FromSeconds(1.0 / $Fps); $clock = [Diagnostics.Stopwatch]::StartNew(); $n = 0
Write-Host "REC $Name  (${w}x${h})  -> $out"
while (-not (Test-Path $stop)) {
  $g.CopyFromScreen($r.L, $r.T, 0, 0, $bmp.Size)
  $ms = New-Object System.IO.MemoryStream
  $bmp.Save($ms, $codec, $ep); $ms.WriteTo($in); $ms.Dispose(); $n++
  # write a duplicate frame if we fell behind, so the clip plays at real speed
  while ($clock.Elapsed.TotalSeconds -gt ($n + 1) / $Fps) {
    $ms = New-Object System.IO.MemoryStream; $bmp.Save($ms, $codec, $ep); $ms.WriteTo($in); $ms.Dispose(); $n++
  }
  $wait = [int](($n / $Fps - $clock.Elapsed.TotalSeconds) * 1000); if ($wait -gt 0) { Start-Sleep -Milliseconds $wait }
}
$in.Close()
Write-Host "Encoding $n frames..."
& $ffmpeg.FullName -y -loglevel error -f image2pipe -c:v mjpeg -framerate $Fps -i $raw -c:v libvpx-vp9 -crf 24 -b:v 0 -deadline good -cpu-used 4 -row-mt 1 -pix_fmt yuv420p $out
if ($LASTEXITCODE -eq 0) { Remove-Item $raw }
Remove-Item $stop -ErrorAction SilentlyContinue
Write-Host ("SAVED $out  ({0:N1} s, {1:N1} MB)" -f ($n / $Fps), ((Get-Item $out).Length / 1MB))
