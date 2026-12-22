@echo off
title Paytience fix
set "PTFIX=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$t=[IO.File]::ReadAllText($env:PTFIX); & ([ScriptBlock]::Create($t.Substring($t.LastIndexOf('#PS-BODY#')+9)))"
if not defined PTFIX_AUTO pause
exit /b
#PS-BODY#
# Installs the Paytience update by hand. Never changes your data (paytience-data): login, keys and history stay.
$ErrorActionPreference = 'Stop'
$want = '274acc2'
$sha  = 'A9A2FA7722E361320769F1ABA615BD1CE3ABEE069CF83DAD244C69DFB398EE76'
$lines = New-Object System.Collections.ArrayList
function Say($m) { Write-Host $m; [void]$lines.Add(('{0:HH:mm:ss} {1}' -f (Get-Date), $m)) }
function Health { try { Invoke-RestMethod 'http://127.0.0.1:8000/api/health' -TimeoutSec 3 } catch { $null } }
function Procs { @(Get-CimInstance Win32_Process) }
function StopApp($app) {
  # first the stuck updater, then Paytience and every helper that runs from its folder
  Procs | Where-Object { $_.Name -eq 'cmd.exe' -and $_.CommandLine -like '*apply-update.bat*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
  for ($i = 0; $i -lt 10; $i++) {
    $p = @(Procs | Where-Object { $_.Name -in 'Paytience.exe','ngrok.exe','cloudflared.exe' -or
        ($_.ExecutablePath -and $_.ExecutablePath.StartsWith($app + '\', 'OrdinalIgnoreCase')) })
    if (-not $p) { break }
    $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep 1
  }
  Start-Sleep 2
}
function Mirror($from, $to) {
  # copies file by file, so it works even when another program keeps the FOLDER open
  $o = & robocopy $from $to /MIR /R:5 /W:1 /NP /NDL /NJH /NJS
  if ($LASTEXITCODE -ge 8) { $o | Where-Object { $_ -cmatch ' ERROR \d' } | Select-Object -First 6 | ForEach-Object { Say "  $_" }; return $false }
  return $true
}
function StartAndWait($app, $commit) {
  Start-Process -FilePath "$app\Paytience.exe" -WorkingDirectory $app
  for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep 2
    $h = Health
    if ($h -and "$($h.build.commit)".StartsWith($commit)) { return $true }
  }
  return $false
}
function Holders($files) {
  # asks Windows (Restart Manager) which programs keep these files open
  Add-Type -TypeDefinition @"
using System; using System.Collections.Generic; using System.Runtime.InteropServices; using System.Text;
public static class PtRm {
  [StructLayout(LayoutKind.Sequential)] public struct UP { public int pid; public System.Runtime.InteropServices.ComTypes.FILETIME t; }
  [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)] public struct PI { public UP p;
    [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 256)] public string app; [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 64)] public string svc;
    public int type; public uint status; public uint ts; [MarshalAs(UnmanagedType.Bool)] public bool restart; }
  [DllImport("rstrtmgr.dll", CharSet = CharSet.Unicode)] static extern int RmStartSession(out uint h, int f, StringBuilder k);
  [DllImport("rstrtmgr.dll")] static extern int RmEndSession(uint h);
  [DllImport("rstrtmgr.dll", CharSet = CharSet.Unicode)] static extern int RmRegisterResources(uint h, uint n, string[] f, uint a, IntPtr b, uint c, IntPtr d);
  [DllImport("rstrtmgr.dll")] static extern int RmGetList(uint h, out uint need, ref uint n, [In, Out] PI[] a, ref uint why);
  public static string[] Get(string[] files) {
    uint h; var r = new List<string>(); if (RmStartSession(out h, 0, new StringBuilder(33)) != 0) return r.ToArray();
    try { RmRegisterResources(h, (uint)files.Length, files, 0, IntPtr.Zero, 0, IntPtr.Zero);
      uint need, n = 32, why = 0; var a = new PI[32];
      if (RmGetList(h, out need, ref n, a, ref why) == 0) for (int i = 0; i < n; i++) if (!r.Contains(a[i].app)) r.Add(a[i].app);
    } finally { RmEndSession(h); } return r.ToArray(); } }
"@
  [PtRm]::Get([string[]]$files)
}
$ok = $false; $app = $null
try {
  Say 'Looking for your Paytience folder...'
  $c = @(Procs | Where-Object { $_.Name -eq 'Paytience.exe' -and $_.ExecutablePath } | ForEach-Object { Split-Path $_.ExecutablePath })
  if (-not $c) {
    $roots = @($env:PTFIX_ROOT, "$env:USERPROFILE\Desktop", "$env:USERPROFILE\Downloads", "$env:USERPROFILE\Documents", $env:OneDrive,
               $env:USERPROFILE, $env:LOCALAPPDATA, 'C:\', 'D:\') | Where-Object { $_ -and (Test-Path $_) }
    foreach ($r in $roots) {
      $c = @(Get-ChildItem -LiteralPath $r -Filter Paytience.exe -File -Recurse -Depth 5 -ErrorAction SilentlyContinue | ForEach-Object { $_.DirectoryName })
      $c = @($c | Where-Object { Test-Path "$_\paytience-data\paytience.db" })
      if ($c) { break }
    }
  }
  $app = $c | Where-Object { Test-Path "$_\paytience-data\paytience.db" } |
    Sort-Object { (Get-Item "$_\paytience-data\paytience.db").LastWriteTime } -Descending | Select-Object -First 1
  if (-not $app) { throw 'I could not find your Paytience folder. Start Paytience, leave it open, then run this again.' }
  Say "Found: $app"
  $data = "$app\paytience-data"; $upd = "$data\updates"
  New-Item -ItemType Directory -Force $upd | Out-Null

  Say 'Checking the update file...'
  $zip = $null
  foreach ($f in @("$upd\Paytience-Windows.zip") + @(Get-ChildItem "$env:USERPROFILE\Downloads\Paytience-Windows*.zip" -ErrorAction SilentlyContinue | ForEach-Object { $_.FullName })) {
    if ((Test-Path $f) -and (Get-FileHash $f -Algorithm SHA256).Hash -eq $sha) { $zip = $f; break }
  }
  if (-not $zip) {
    Start-Process 'https://github.com/paysh-wrap/opogabuuga/releases/tag/desktop-latest'
    throw 'The update file is not on this PC yet. A page just opened: click Paytience-Windows.zip, wait for it to finish, then run this again.'
  }
  Say 'Closing Paytience...'
  StopApp $app
  $tmp = "$upd\fix-new"; $bak = "$upd\fix-backup"
  foreach ($d in $tmp, $bak) { if (Test-Path $d) { Remove-Item $d -Recurse -Force } }
  Say 'Unpacking the update...'
  Add-Type -AssemblyName System.IO.Compression.FileSystem
  [IO.Compression.ZipFile]::ExtractToDirectory($zip, $tmp)
  $new = "$tmp\Paytience"
  if (-not (Test-Path "$new\Paytience.exe") -or -not (Test-Path "$new\_internal")) { throw 'The update file is incomplete.' }

  Say 'Saving a copy of your current version...'
  New-Item -ItemType Directory -Force $bak | Out-Null
  Copy-Item "$app\Paytience.exe" $bak
  if (-not (Mirror "$app\_internal" "$bak\_internal")) { throw 'Could not save a copy of the current version. Nothing was changed.' }
  Get-ChildItem "$data\paytience.db*" -File | Copy-Item -Destination $bak

  Say 'Installing the update...'
  $done = $false
  try {
    if (Mirror "$new\_internal" "$app\_internal") { Copy-Item "$new\Paytience.exe" "$app\Paytience.exe" -Force; $done = $true }
  } catch { Say "  $($_.Exception.Message)" }
  Remove-Item "$upd\expected-commit.txt", "$upd\unhealthy.flag" -ErrorAction SilentlyContinue
  if ($done) {
    Say 'Starting the new version (up to 3 minutes)...'
    $ok = StartAndWait $app $want
    if (-not $ok) { Say 'The new version did not start.' }
  } else {
    $who = @()
    try { $who = @(Holders (@("$app\Paytience.exe") + @(Get-ChildItem "$app\_internal" -File -Recurse | ForEach-Object { $_.FullName }))) }
    catch { Say "  (could not see which program: $($_.Exception.Message))" }
    if ($who) { Say "CLOSE THIS PROGRAM, then run this again: $($who -join ', ')" }
    else { Say 'A file was in use. Restart the PC, then run this again before opening anything else.' }
  }

  if (-not $ok) {
    Say 'Putting your old version back...'
    StopApp $app
    [void](Mirror "$bak\_internal" "$app\_internal")
    Copy-Item "$bak\Paytience.exe" "$app\Paytience.exe" -Force
    # stop the forced update so you can sign in while this gets fixed
    $vf = "$app\_internal\desktop\version.json"
    $v = Get-Content $vf -Raw | ConvertFrom-Json
    $v | Add-Member -NotePropertyName channel -NotePropertyValue 'master' -Force
    $open = $true
    try { [IO.File]::WriteAllText($vf, ($v | ConvertTo-Json -Compress)) } catch { $open = $false }
    if (StartAndWait $app "$($v.commit)".Substring(0, 7)) {
      if ($open) { Say 'Your old version is running and will let you sign in. Updates are paused.' } else { Say 'Your old version is running again.' }
    }
    else { Say 'The old version did not start by itself.' }
  } else {
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    Remove-Item "$upd\update-failed.txt" -ErrorAction SilentlyContinue
  }
} catch { Say "STOPPED: $($_.Exception.Message)" }

$rep = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Paytience-Fix-Report.txt'
if ($app -and (Test-Path "$app\paytience-data\updates\update.log")) {
  [void]$lines.Add('--- update.log ---'); Get-Content "$app\paytience-data\updates\update.log" -Tail 40 | ForEach-Object { [void]$lines.Add($_) }
}
$lines | Set-Content $rep -Encoding UTF8
Write-Host ''
if ($ok) { Write-Host 'DONE. Paytience is updated. You can sign in now.' -ForegroundColor Green }
else {
  Write-Host 'NOT UPDATED. Send Claude a photo of the report that just opened.' -ForegroundColor Yellow
  if (-not $env:PTFIX_AUTO) { Start-Process notepad.exe "`"$rep`"" }
}
