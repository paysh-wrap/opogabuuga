<#
.SYNOPSIS
  One-run installer + self-test driver for the AnkhReflect NinjaTrader 8 add-on (D237). Windows PowerShell 5.1 compatible, no admin needed, idempotent.

.DESCRIPTION
  Interactive (double-click Setup-AnkhReflect.cmd): asks for the Paytience address and the pairing secret.
  Unattended (used by the Paytience desktop app):
    powershell -ExecutionPolicy Bypass -File Install-AnkhReflect.ps1 -NonInteractive -ServerUrl wss://host/api/ankh/ws -SecretFromEnv ANKH_PAIRING_SECRET
  The pairing secret is NEVER a command-line argument; it is read only from the environment variable named by -SecretFromEnv (or typed hidden,
  or generated and shown once). It is never printed or logged; it is stored DPAPI-encrypted (current Windows user) in settings.json.
  The Tradovate/Lucid login is typed into NinjaTrader only; this script never sees or stores a password.

  Machine-readable progress, one line each:   STEP <n> <short-name> <PASS|FAIL|INFO|WAIT> <message>
  and a final line:                           RESULT <PASS|FAIL> <message>
  Exit code: 0 = PASS, 1 = FAIL, 2 = NinjaTrader not found / not started once yet.

  Steps: 1 preflight, 2 address, 3 secret, 4 copy, 5 references, 6 settings, 7 restart, 8 compile, 9 connect, 10 selftest, 11 diagnostics.
  Everything that depends on NinjaTrader or Windows behaviour is marked "VERIFY on PC": it could not be executed where this was written.

.PARAMETER NtRoot       Override of Documents\NinjaTrader 8 (tests, unusual setups).
.PARAMETER DryRun       Do everything read-only: no copy, no settings.json, no waiting. Prints what would be done.
.PARAMETER SecretFromEnv  Name of the environment variable that holds the pairing secret (>= 32 chars).
.PARAMETER SourceRoot   Folder holding Core\*.cs and NT8\*.cs (default: found relative to this script: ..\ or the script folder itself).
.PARAMETER NoWait       Skip steps 7-10 (restart/compile/connect/self-test polling).
.PARAMETER RerunSelfTest  Force the automatic Sim self-test again for the installed version.
.PARAMETER SkipReachabilityCheck  Do not call GET /api/health (offline tests only).
.PARAMETER DiagDir      Where the diagnostics zip goes (default: Desktop).
#>
[CmdletBinding()]
param(
    [switch]$NonInteractive,
    [string]$ServerUrl = '',
    [string]$SecretFromEnv = '',
    [string]$NtRoot = '',
    [switch]$DryRun,
    [string]$SourceRoot = '',
    [switch]$NoWait,
    [switch]$RerunSelfTest,
    [switch]$SkipReachabilityCheck,
    [string]$DiagDir = '',
    [int]$WaitCompileMinutes = 6,
    [int]$WaitConnectMinutes = 5,
    [int]$WaitSelfTestMinutes = 15,
    [int]$PollSeconds = 5,
    [switch]$LoadFunctionsOnly
)

$ErrorActionPreference = 'Stop'
$script:Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$script:Started = Get-Date
$script:Results = New-Object System.Collections.ArrayList
$script:LogPath = Join-Path ([IO.Path]::GetTempPath()) ('AnkhReflect-install-' + $script:Started.ToString('yyyyMMdd-HHmmss') + '.log')
$script:KnownSecret = ''      # only to redact it from diagnostics; never printed
$script:Entropy = 'AnkhReflect/v1'   # MUST equal SettingsFile.EntropyText in Core/SettingsFile.cs
$script:StepNames = @{ 1 = 'preflight'; 2 = 'address'; 3 = 'secret'; 4 = 'copy'; 5 = 'references'; 6 = 'settings'; 7 = 'restart'; 8 = 'compile'; 9 = 'connect'; 10 = 'selftest'; 11 = 'diagnostics' }

# ---------------------------------------------------------------------------------------------------------------------
# Output helpers
# ---------------------------------------------------------------------------------------------------------------------
function Write-Log([string]$line) {
    try { [IO.File]::AppendAllText($script:LogPath, $line + [Environment]::NewLine) } catch { }
}
function Say([string]$text) {   # human text (also logged); never put a secret in here
    Write-Host $text
    Write-Log $text
}
function Step([int]$n, [string]$status, [string]$msg) {
    $name = $script:StepNames[$n]
    $line = 'STEP {0} {1} {2} {3}' -f $n, $name, $status, ($msg -replace '[\r\n]+', ' ')
    Write-Host $line
    Write-Log $line
    if ($status -eq 'PASS' -or $status -eq 'FAIL' -or $status -eq 'INFO') {
        [void]$script:Results.Add([pscustomobject]@{ N = $n; Name = $name; Status = $status; Msg = $msg })
    }
}
function Result([string]$status, [string]$msg) {
    $line = 'RESULT {0} {1}' -f $status, ($msg -replace '[\r\n]+', ' ')
    Write-Host $line
    Write-Log $line
}
function Test-IsWindowsHost {
    # Windows PowerShell 5.1 has no $IsWindows; PowerShell 7 does.
    if (Get-Variable -Name IsWindows -ErrorAction SilentlyContinue) { return [bool]$IsWindows }
    return ($env:OS -eq 'Windows_NT')
}

# ---------------------------------------------------------------------------------------------------------------------
# Pure helpers (unit-tested in Test-Install.ps1)
# ---------------------------------------------------------------------------------------------------------------------
function ConvertTo-AnkhWsUrl([string]$text) {
    # Accepts https://host, http://host (localhost), wss://host/api/ankh/ws, ws://localhost:8000/api/ankh/ws or a bare host.
    # Returns wss://host[:port]/api/ankh/ws (ws:// only for localhost). Throws a message that says what to do.
    $t = ('' + $text).Trim()
    if ($t.Length -eq 0) { throw 'No address given. Example: https://paytience.example.com' }
    $hadScheme = $t -match '^[a-zA-Z][a-zA-Z0-9+.-]*://'
    if (-not $hadScheme) { $t = 'https://' + $t }
    $u = $null
    if (-not [Uri]::TryCreate($t, [UriKind]::Absolute, [ref]$u)) { throw "Not a valid address: $text" }
    $scheme = $u.Scheme.ToLowerInvariant()
    if (@('http', 'https', 'ws', 'wss') -notcontains $scheme) { throw "Unsupported scheme '$($u.Scheme)'. Use https://host or wss://host/api/ankh/ws." }
    if ([string]::IsNullOrEmpty($u.Host)) { throw "No host in the address: $text" }
    if ($u.UserInfo) { throw 'The address must not contain a user name or password.' }
    $isLocal = ($u.Host -eq 'localhost' -or $u.Host -eq '127.0.0.1' -or $u.Host -eq '[::1]' -or $u.Host -eq '::1')
    $secure = ($scheme -eq 'https' -or $scheme -eq 'wss')
    if (-not $secure -and -not $isLocal) { throw "Plain ${scheme}:// is only allowed for localhost. Use https://$($u.Host) (it becomes wss://)." }
    $path = $u.AbsolutePath.TrimEnd('/')
    $isWs = ($scheme -eq 'ws' -or $scheme -eq 'wss')
    if ($isWs -and $path.Length -gt 0 -and $path -ne '/api/ankh/ws') { throw "A wss:// address must end with /api/ankh/ws (got '$path')." }
    $outScheme = 'wss'
    if (-not $secure) { $outScheme = 'ws' }
    return ('{0}://{1}/api/ankh/ws' -f $outScheme, $u.Authority)
}

function Get-AnkhHealthUrl([string]$wssUrl) {
    $u = [Uri]$wssUrl
    $s = 'https'
    if ($u.Scheme -eq 'ws') { $s = 'http' }
    return ('{0}://{1}/api/health' -f $s, $u.Authority)
}

function Test-AnkhPairingSecret([string]$s) {
    # Returns $null when OK, else the reason. Same minimum as the add-on and Paytience (32).
    if ([string]::IsNullOrEmpty($s)) { return 'empty' }
    if ($s.Length -lt 32) { return ('too short ({0} characters, need at least 32)' -f $s.Length) }
    if ($s -match '[\s\x00-\x1f\x7f]') { return 'contains spaces or control characters' }
    if ($s -match '[^\x21-\x7e]') { return 'contains non-ASCII characters' }
    return $null
}

function New-AnkhPairingSecret([int]$length = 48) {
    # Unbiased random from [A-Za-z0-9] with a cryptographic RNG (rejection sampling: 248 = 62 * 4).
    $alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789'
    $rng = New-Object System.Security.Cryptography.RNGCryptoServiceProvider
    $sb = New-Object System.Text.StringBuilder
    $buf = New-Object byte[] 64
    try {
        while ($sb.Length -lt $length) {
            $rng.GetBytes($buf)
            foreach ($b in $buf) { if ($b -lt 248 -and $sb.Length -lt $length) { [void]$sb.Append($alphabet[$b % 62]) } }
        }
    } finally { $rng.Dispose() }
    return $sb.ToString()
}

function Protect-AnkhSecret([string]$plain) {
    # base64(DPAPI(utf8(secret), entropy utf8("AnkhReflect/v1"), CurrentUser)): byte-for-byte what NtBroker.cs / SettingsFile.cs read.
    $ent = [Text.Encoding]::UTF8.GetBytes($script:Entropy)
    $data = [Text.Encoding]::UTF8.GetBytes($plain)
    if (Test-IsWindowsHost) {
        Add-Type -AssemblyName System.Security
        $enc = [System.Security.Cryptography.ProtectedData]::Protect($data, $ent, [System.Security.Cryptography.DataProtectionScope]::CurrentUser)
        return [Convert]::ToBase64String($enc)
    }
    # Non-Windows (PowerShell 7 on Linux, tests only): there is no DPAPI. Write an obviously fake marker that the add-on can NOT decrypt.
    # This branch is unreachable on Windows, so a real install can never store a weakly protected secret.
    return 'NON-WINDOWS-TEST-ONLY:' + [Convert]::ToBase64String($data)
}

function ConvertTo-JsonString([string]$s) {
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('"')
    foreach ($c in $s.ToCharArray()) {
        switch ($c) {
            '"'  { [void]$sb.Append('\"') }
            '\'  { [void]$sb.Append('\\') }
            default {
                if ([int]$c -lt 32 -or [int]$c -gt 126) { [void]$sb.Append(('\u{0:x4}' -f [int]$c)) } else { [void]$sb.Append($c) }
            }
        }
    }
    [void]$sb.Append('"')
    return $sb.ToString()
}

function New-AnkhSettingsJson($s) {
    # Hand-built (no ConvertTo-Json: PowerShell 5.1 unrolls arrays). Field names = Core/SettingsFile.cs.
    $acc = @()
    foreach ($a in @($s.allowedAccounts)) { if ($a) { $acc += (ConvertTo-JsonString ([string]$a)) } }
    $enabled = 'false'; if ($s.enabled) { $enabled = 'true' }
    $auto = 'false'; if ($s.autoSelfTestOnStart) { $auto = 'true' }
    $max = [int]$s.maxOrdersPerAccountPerDay
    return ('{{"serverUrl":{0},"enabled":{1},"secretProtected":{2},"allowedAccounts":[{3}],"maxOrdersPerAccountPerDay":{4},"autoSelfTestOnStart":{5},"selfTestedVersion":{6}}}' -f
        (ConvertTo-JsonString ([string]$s.serverUrl)), $enabled, (ConvertTo-JsonString ([string]$s.secretProtected)), ($acc -join ','), $max, $auto, (ConvertTo-JsonString ([string]$s.selfTestedVersion)))
}

function Read-AnkhSettings([string]$path) {
    $d = [pscustomobject]@{ serverUrl = ''; enabled = $false; secretProtected = ''; allowedAccounts = @(); maxOrdersPerAccountPerDay = 0; autoSelfTestOnStart = $false; selfTestedVersion = '' }
    if (-not (Test-Path -LiteralPath $path)) { return $d }
    try {
        $o = (Get-Content -LiteralPath $path -Raw -Encoding UTF8) | ConvertFrom-Json
        if ($o.serverUrl) { $d.serverUrl = [string]$o.serverUrl }
        if ($o.secretProtected) { $d.secretProtected = [string]$o.secretProtected }
        if ($o.selfTestedVersion) { $d.selfTestedVersion = [string]$o.selfTestedVersion }
        if ($o.allowedAccounts) { $d.allowedAccounts = @($o.allowedAccounts | ForEach-Object { [string]$_ }) }
        if ($o.maxOrdersPerAccountPerDay) { $d.maxOrdersPerAccountPerDay = [int]$o.maxOrdersPerAccountPerDay }
        $d.enabled = [bool]$o.enabled
        $d.autoSelfTestOnStart = [bool]$o.autoSelfTestOnStart
    } catch { }
    return $d
}

function Find-AnkhSourceRoot([string]$override) {
    # The add-on sources are found relative to this script (works from the repo, the zip, or the packaged desktop-app folder).
    $cands = @()
    if ($override) { $cands += $override }
    $cands += $script:Here
    $cands += (Join-Path $script:Here '..')
    $cands += (Join-Path $script:Here 'AnkhReflect')
    foreach ($c in $cands) {
        if ((Test-Path -LiteralPath (Join-Path $c 'Core')) -and (Test-Path -LiteralPath (Join-Path $c 'NT8'))) {
            $core = @(Get-ChildItem -Path (Join-Path $c 'Core\*.cs') -File -ErrorAction SilentlyContinue)
            $nt8 = @(Get-ChildItem -Path (Join-Path $c 'NT8\*.cs') -File -ErrorAction SilentlyContinue)
            if ($core.Count -gt 0 -and $nt8.Count -gt 0) { return (Resolve-Path -LiteralPath $c).Path }
        }
    }
    return $null
}

function Get-AnkhAddOnVersion([string]$srcRoot) {
    $f = Join-Path $srcRoot 'NT8\AnkhReflectAddOn.cs'
    if (-not (Test-Path -LiteralPath $f)) { return '' }
    $m = [regex]::Match((Get-Content -LiteralPath $f -Raw), 'const\s+string\s+Version\s*=\s*"([^"]+)"')
    if ($m.Success) { return $m.Groups[1].Value }
    return ''
}

function Copy-AnkhSources([string]$srcRoot, [string]$nt, [bool]$dry) {
    # Same rules as install.ps1: only writes inside bin\Custom\AddOns\AnkhReflect\; an older/different copy is moved OUT of Custom
    # (NinjaTrader compiles every .cs under Custom, a backup inside would clash). Returns 'unchanged' | 'installed' | 'updated'.
    $src = @(Get-ChildItem -Path (Join-Path $srcRoot 'Core\*.cs'), (Join-Path $srcRoot 'NT8\*.cs') -File)
    if ($src.Count -eq 0) { throw 'No source files found (expected Core\*.cs and NT8\*.cs).' }
    $addons = Join-Path $nt 'bin\Custom\AddOns'
    $dest = Join-Path $addons 'AnkhReflect'
    $status = 'installed'
    if (Test-Path -LiteralPath $dest) {
        $same = $true
        foreach ($f in $src) {
            $t = Join-Path $dest $f.Name
            if (-not (Test-Path -LiteralPath $t) -or (Get-FileHash -LiteralPath $t).Hash -ne (Get-FileHash -LiteralPath $f.FullName).Hash) { $same = $false; break }
        }
        $extra = @(Get-ChildItem -Path $dest -Filter *.cs -File | Where-Object { $src.Name -notcontains $_.Name })
        if ($same -and $extra.Count -eq 0) { return 'unchanged' }
        $status = 'updated'
        $bak = Join-Path $nt ('AnkhReflect.bak-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
        if (-not $dry) { Move-Item -LiteralPath $dest -Destination $bak -Force }
        Say "Older copy moved to $bak (outside Custom, so it is not compiled)."
    }
    if (-not $dry) {
        New-Item -ItemType Directory -Force -Path $dest | Out-Null
        foreach ($f in $src) { Copy-Item -LiteralPath $f.FullName -Destination (Join-Path $dest $f.Name) -Force }
    }
    return $status
}

function Test-AnkhFreshNt([string]$nt) {
    # A NinjaTrader folder that was created but never really used: no workspaces and no db yet.
    return (-not (Test-Path -LiteralPath (Join-Path $nt 'workspaces')) -or -not (Test-Path -LiteralPath (Join-Path $nt 'db')))
}

function Test-CustomDllHasAnkh([string]$nt, [datetime]$since) {
    # VERIFY on PC: NinjaTrader.Custom.dll lives in Documents\NinjaTrader 8\bin\Custom\ and is rewritten after a successful compile.
    # A reflection-only load would drag in NinjaTrader's own assemblies, so this scans the file for the type name in the metadata
    # string heap (UTF-8) instead: no load, no lock.
    $dll = Join-Path $nt 'bin\Custom\NinjaTrader.Custom.dll'
    if (-not (Test-Path -LiteralPath $dll)) { return $false }
    if ((Get-Item -LiteralPath $dll).LastWriteTime -lt $since) { return $false }
    try {
        $fs = New-Object IO.FileStream($dll, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
        try { $bytes = New-Object byte[] $fs.Length; [void]$fs.Read($bytes, 0, $bytes.Length) } finally { $fs.Dispose() }
        $text = [Text.Encoding]::ASCII.GetString($bytes)
        return ($text.Contains('AnkhReflectAddOn') -and $text.Contains('AnkhController'))
    } catch { return $false }
}

function Get-LogLinesSince([string]$path, [datetime]$since) {
    # ankhreflect.log lines are "yyyy-MM-ddTHH:mm:ss message" (Core/AnkhReflectAddOn.cs Log()).
    $out = @()
    if (-not (Test-Path -LiteralPath $path)) { return $out }
    try {
        $lines = Get-Content -LiteralPath $path -Encoding UTF8 -ErrorAction Stop
        foreach ($l in $lines) {
            if ($l.Length -gt 20) {
                $dt = [datetime]::MinValue
                if ([datetime]::TryParse($l.Substring(0, 19), [ref]$dt) -and $dt -ge $since) { $out += $l }
            }
        }
    } catch { }
    return $out
}

function Get-SelfTestFiles([string]$nt, [datetime]$since) {
    @(Get-ChildItem -Path (Join-Path $nt 'AnkhReflect-selftest-*.txt') -File -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime -ge $since } | Sort-Object LastWriteTime)
}

function Write-FreshNtChecklist {
    Say ''
    Say 'This NinjaTrader 8 folder looks brand new (no workspaces / db yet). If the Connections > Configure button is missing or'
    Say 'the Control Center never appears, check, in this order:'
    Say '  1. Look for a license / login / setup window hidden behind other windows (Alt+Tab, taskbar) and finish it.'
    Say '  2. Tools > Options > General: tick "Multi-provider", OK, restart NinjaTrader (this is what makes Configure appear on 8.1.x).'
    Say '  3. Window off screen after a monitor/DPI change: close NinjaTrader, delete Documents\NinjaTrader 8\workspaces\_Workspaces.xml, start again.'
    Say '  4. Right-click the NinjaTrader icon > Run as administrator only if it never starts; normally run it as your normal user.'
    Say 'Details and sources: addon\AnkhReflect\TROUBLESHOOTING.md (also in the zip next to this script).'
    Say ''
}

function Read-SecretHidden([string]$prompt) {
    $ss = Read-Host -Prompt $prompt -AsSecureString
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($ss)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($bstr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr) }
}

function Resolve-NtRoot([string]$override) {
    if ($override) { return $override }
    $cands = @()
    try { $cands += (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'NinjaTrader 8') } catch { }
    if ($env:USERPROFILE) {
        $cands += (Join-Path $env:USERPROFILE 'Documents\NinjaTrader 8')
        $cands += (Join-Path $env:USERPROFILE 'OneDrive\Documents\NinjaTrader 8')
    }
    foreach ($c in $cands) { if (Test-Path -LiteralPath $c) { return $c } }
    if ($cands.Count -gt 0) { return $cands[0] }
    return ''
}

function Write-Diagnostics([string]$nt, [string]$destDir, [string]$ver) {
    # Redacted: installer log, ankhreflect.log, self-test files, versions. NO settings.json, NO secret (also scrubbed if it ever appears).
    $tmp = Join-Path ([IO.Path]::GetTempPath()) ('AnkhReflect-diag-' + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Force -Path $tmp | Out-Null
    try {
        function Scrub([string]$text) {
            if ($script:KnownSecret.Length -ge 32) { $text = $text.Replace($script:KnownSecret, '[REDACTED]') }
            return ($text -replace '[A-Za-z0-9+/=_-]{40,}', '[REDACTED-LONG-TOKEN]')
        }
        function Put([string]$src, [string]$name) {
            if (Test-Path -LiteralPath $src) { Set-Content -LiteralPath (Join-Path $tmp $name) -Value (Scrub (Get-Content -LiteralPath $src -Raw -Encoding UTF8)) -Encoding UTF8 }
        }
        Put $script:LogPath 'installer.log'
        Put (Join-Path $nt 'AnkhReflect\ankhreflect.log') 'ankhreflect.log'
        foreach ($f in @(Get-ChildItem -Path (Join-Path $nt 'AnkhReflect-selftest-*.txt') -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 3)) { Put $f.FullName $f.Name }
        $v = @("addon_version=$ver", "time=$(Get-Date -Format s)", "os=$([Environment]::OSVersion.VersionString)", "powershell=$($PSVersionTable.PSVersion)")
        $ntExe = 'C:\Program Files\NinjaTrader 8\bin\NinjaTrader.exe'
        if (Test-Path -LiteralPath $ntExe) { $v += ('ninjatrader=' + (Get-Item -LiteralPath $ntExe).VersionInfo.FileVersion) }
        $dll = Join-Path $nt 'bin\Custom\NinjaTrader.Custom.dll'
        if (Test-Path -LiteralPath $dll) { $v += ('custom_dll_written=' + (Get-Item -LiteralPath $dll).LastWriteTime.ToString('s')) }
        $v += ('fresh_nt_folder=' + (Test-AnkhFreshNt $nt))
        Set-Content -LiteralPath (Join-Path $tmp 'versions.txt') -Value $v -Encoding UTF8
        $zip = Join-Path $destDir ('AnkhReflect-diagnostics-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.zip')
        if (-not (Test-Path -LiteralPath $destDir)) { New-Item -ItemType Directory -Force -Path $destDir | Out-Null }
        Compress-Archive -Path (Join-Path $tmp '*') -DestinationPath $zip -Force
        return $zip
    } finally { Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue }
}

# ---------------------------------------------------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------------------------------------------------
function Invoke-AnkhNtCompile {
    # NinjaTrader has no compile command; it compiles on F5 in the NinjaScript Editor. This opens the editor through the Control
    # Center menu (UI Automation) when it is not open, brings it to the front, and sends F5 ONLY if the editor is the foreground
    # window at that moment, so the key can never land in a chart or order window. Returns a short status text.
    $p = @(Get-Process -Name 'NinjaTrader' -ErrorAction SilentlyContinue)[0]
    if (-not $p) { return 'NinjaTrader is not running' }
    Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes, System.Windows.Forms
    if (-not ('AnkhWin' -as [type])) {
        Add-Type -Namespace '' -Name 'AnkhWin' -MemberDefinition '[DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr h); [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow(); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);'
    }
    $A = [Windows.Automation.AutomationElement]; $T = [Windows.Automation.TreeScope]
    $byPid = New-Object Windows.Automation.PropertyCondition($A::ProcessIdProperty, $p.Id)
    function Find-Win([string]$key) {
        # NinjaTrader windows: the Control Center has an empty Name (class ControlCenter); match on Name or ClassName.
        $k = $key -replace ' ', ''
        foreach ($w in $A::RootElement.FindAll($T::Children, $byPid)) { if (($w.Current.Name -replace ' ', '') -like "*$k*" -or $w.Current.ClassName -like "*$k*") { return $w } }
        return $null
    }
    $ed = Find-Win 'NinjaScript Editor'
    if (-not $ed) {
        $cc = Find-Win 'ControlCenter'
        if (-not $cc) { return 'Control Center window not found' }
        $menuCond = New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty, [Windows.Automation.ControlType]::MenuItem)
        $new = $null; foreach ($m in $cc.FindAll($T::Descendants, $menuCond)) { if ($m.Current.Name -eq 'New') { $new = $m; break } }
        if (-not $new) { return 'New menu not found' }
        try { $new.GetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern).Expand() } catch { return 'could not open the New menu' }
        Start-Sleep -Milliseconds 700
        $item = $null
        foreach ($m in $A::RootElement.FindAll($T::Descendants, (New-Object Windows.Automation.AndCondition($byPid, $menuCond)))) { if ($m.Current.Name -like 'NinjaScript Editor*') { $item = $m; break } }
        if (-not $item) { return 'NinjaScript Editor menu item not found' }
        try { $item.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke() } catch { return 'could not open the NinjaScript Editor' }
        for ($i = 0; $i -lt 30 -and -not $ed; $i++) { Start-Sleep -Milliseconds 500; $ed = Find-Win 'NinjaScript Editor' }
        if (-not $ed) { return 'NinjaScript Editor did not open' }
        Start-Sleep -Seconds 2
    }
    $h = [IntPtr]$ed.Current.NativeWindowHandle
    [AnkhWin]::ShowWindow($h, 9) | Out-Null
    [AnkhWin]::SetForegroundWindow($h) | Out-Null
    Start-Sleep -Milliseconds 500
    if ([AnkhWin]::GetForegroundWindow() -ne $h) { return 'NinjaScript Editor could not be brought to the front; press F5 in it' }
    [Windows.Forms.SendKeys]::SendWait('{F5}')
    return 'sent F5 to the NinjaScript Editor'
}

function Add-AnkhSimDataFeed([string]$nt, [bool]$dry, [bool]$ntRunning) {
    # Fresh NinjaTrader installs have no "Simulated Data Feed" connection (Connections > configure > Simulated Data Feed > Add).
    # Adds the same <SimulatorOptions> entry NinjaTrader writes itself. Only while NinjaTrader is closed (it rewrites Config.xml on exit).
    # Touches nothing else in Config.xml (it also holds saved logins); a timestamped backup is kept next to it.
    $cfg = Join-Path $nt 'Config.xml'
    if (-not (Test-Path -LiteralPath $cfg)) { return 'no Config.xml yet (start NinjaTrader once, close it, run setup again)' }
    $doc = New-Object Xml.XmlDocument
    $doc.PreserveWhitespace = $true
    $doc.Load($cfg)
    $co = $doc.SelectSingleNode('/*/ConnectOptions')
    if (-not $co) { return 'Config.xml has no ConnectOptions section; add it by hand: Connections > configure > Simulated Data Feed > Add' }
    # Connect-on-startup is set to true so Sim101 has prices without a click. It only affects this Simulated Data Feed entry;
    # live connections (NinjaTrader, Tradovate, ...) keep their own setting and are never connected by this.
    foreach ($n in $co.SelectNodes('SimulatorOptions')) {
        $nm = $n.SelectSingleNode('Name')
        if (-not ($nm -and $nm.InnerText -eq 'Simulated Data Feed')) { continue }
        $cos = $n.SelectSingleNode('ConnectOnStartup')
        if ($cos -and $cos.InnerText -eq 'true') { return 'already present, connects on startup' }
        if ($dry) { return 'present; would set it to connect on startup (dry run)' }
        if ($ntRunning) { return 'present, but NinjaTrader is open so connect-on-startup was not set: close NinjaTrader and run setup again' }
        $backup = $cfg + '.ankh-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
        Copy-Item -LiteralPath $cfg -Destination $backup
        if ($cos) { $cos.InnerText = 'true' } else { $e = $doc.CreateElement('ConnectOnStartup'); $e.InnerText = 'true'; $n.PrependChild($e) | Out-Null }
        $doc.Save($cfg)
        return "present; set to connect on startup (backup: $backup)"
    }
    if ($dry) { return 'would add (dry run)' }
    if ($ntRunning) { return 'NinjaTrader is open, so not added now: close NinjaTrader and run setup again, or add it by hand: Connections > configure > Simulated Data Feed > Add' }
    $frag = $doc.CreateDocumentFragment()
    $frag.InnerXml = "  <SimulatorOptions>`r`n      <CanManageOrders>true</CanManageOrders>`r`n      <ConnectOnStartup>true</ConnectOnStartup>`r`n      <DisableL2Data>false</DisableL2Data>`r`n      <IsHdsEnabled>false</IsHdsEnabled>`r`n      <IsPasswordRequiredOnStartup>false</IsPasswordRequiredOnStartup>`r`n      <RunAsProcess>false</RunAsProcess>`r`n      <TypeName>NinjaTrader.Cbi.SimulatorOptions</TypeName>`r`n      <Mode>Live</Mode>`r`n      <Name>Simulated Data Feed</Name>`r`n      <Password />`r`n      <Provider>Simulator</Provider>`r`n      <User />`r`n      <TicksPerSecond>2</TicksPerSecond>`r`n      <TimerMilliseconds>500</TimerMilliseconds>`r`n    </SimulatorOptions>`r`n  "
    $backup = $cfg + '.ankh-backup-' + (Get-Date -Format 'yyyyMMdd-HHmmss')
    Copy-Item -LiteralPath $cfg -Destination $backup
    $co.AppendChild($frag) | Out-Null
    $doc.Save($cfg)
    return "added (backup: $backup)"
}

function Invoke-AnkhInstall {
    $interactive = -not $NonInteractive
    $failed = $false
    $nt = ''
    $ver = ''
    Say 'AnkhReflect setup for NinjaTrader 8 (D237)'
    Say 'Nothing here ever touches a real trading account; the self-test runs on a NinjaTrader Sim account only.'
    if ($DryRun) { Say 'DRY RUN: nothing will be written, nothing will be waited for.' }
    Say ''

    # ---- 1 preflight ---------------------------------------------------------------------------------------------
    $isWin = Test-IsWindowsHost
    if (-not $isWin -and -not $NtRoot) { Step 1 'FAIL' 'This installer runs on Windows (NinjaTrader 8 is Windows-only).'; Result 'FAIL' 'not Windows'; return 1 }
    if (-not $isWin) { Step 1 'INFO' 'Not Windows: running against the -NtRoot folder (test mode).' }
    $nt = Resolve-NtRoot $NtRoot
    if (-not $nt -or -not (Test-Path -LiteralPath $nt)) {
        Step 1 'FAIL' ("NinjaTrader 8 user folder not found ({0}). Install NinjaTrader 8 from https://ninjatrader.com/get-started/download-ninjatrader/ (official download, this script does not download it), start it once until the Control Center appears, close it, then run this setup again." -f $nt)
        Result 'FAIL' 'NinjaTrader 8 not found or not started once yet'
        return 2
    }
    $src = Find-AnkhSourceRoot $SourceRoot
    if (-not $src) { Step 1 'FAIL' 'Add-on sources not found next to this script (need Core\*.cs and NT8\*.cs).'; Result 'FAIL' 'add-on sources missing'; return 1 }
    $ver = Get-AnkhAddOnVersion $src
    Step 1 'INFO' ("NinjaTrader folder: $nt ; add-on sources: $src ; add-on version: $ver")
    $running = $false
    if ($isWin) { $running = (@(Get-Process -Name 'NinjaTrader' -ErrorAction SilentlyContinue).Count -gt 0) }
    if ($running) { Step 1 'INFO' 'NinjaTrader is running now: you will need to restart it (or press F5 in the NinjaScript Editor) after the copy.' } else { Step 1 'INFO' 'NinjaTrader is not running now.' }
    if ($isWin) {
        try {
            $rel = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full' -ErrorAction Stop).Release
            if ($rel -ge 528040) { Step 1 'INFO' ".NET Framework 4.8 or newer present (release $rel)." }
            else { Step 1 'FAIL' (".NET Framework 4.8 missing (release $rel). Install it from Windows Update or https://dotnet.microsoft.com/download/dotnet-framework/net48 and run this again."); Result 'FAIL' '.NET 4.8 missing'; return 1 }
        } catch { Step 1 'INFO' '.NET Framework version could not be read (VERIFY on PC: NinjaTrader 8 itself needs .NET 4.8).' }
    }
    $fresh = Test-AnkhFreshNt $nt
    if ($fresh) { Step 1 'INFO' 'NinjaTrader folder has no workspaces/db yet (never fully started?).'; Write-FreshNtChecklist }
    Step 1 'PASS' 'preflight done'

    # ---- 2 address -----------------------------------------------------------------------------------------------
    $wss = ''
    $existing = Read-AnkhSettings (Join-Path $nt 'AnkhReflect\settings.json')
    $addr = $ServerUrl
    if (-not $addr -and $interactive) {
        $def = ''
        if ($existing.serverUrl) { $def = $existing.serverUrl }
        $prompt = 'Paytience address (e.g. https://paytience.example.com)'
        if ($def) { $prompt += " [Enter = $def]" }
        $addr = Read-Host -Prompt $prompt
        if (-not $addr) { $addr = $def }
    }
    if (-not $addr) { Step 2 'FAIL' 'No Paytience address. Pass -ServerUrl wss://host/api/ankh/ws'; Result 'FAIL' 'address missing'; return 1 }
    try { $wss = ConvertTo-AnkhWsUrl $addr } catch { Step 2 'FAIL' $_.Exception.Message; Result 'FAIL' 'bad address'; return 1 }
    $health = Get-AnkhHealthUrl $wss
    if ($SkipReachabilityCheck) { Step 2 'INFO' "reachability check skipped (-SkipReachabilityCheck): $health" }
    elseif ($DryRun) { Step 2 'INFO' "address -> $wss (reachability not checked in dry run: $health)" }
    else {
        try {
            [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
            $r = Invoke-WebRequest -Uri $health -UseBasicParsing -TimeoutSec 15
            Step 2 'INFO' "GET $health -> HTTP $($r.StatusCode)"
        } catch {
            $why = $_.Exception.Message
            $go = $false
            if ($interactive) {
                Say "Paytience did not answer at $health ($why)."
                $a = Read-Host -Prompt 'Continue anyway? (y/N)'
                $go = ($a -match '^[yY]')
            }
            if (-not $go) { Step 2 'FAIL' "Paytience not reachable at $health ($why). Check the address, that Paytience is running and that the HTTPS/tunnel URL is up."; Result 'FAIL' 'Paytience not reachable'; return 1 }
            Step 2 'INFO' "Paytience not reachable ($why); continuing because you chose to."
        }
    }
    Step 2 'PASS' "address $wss"

    # ---- 3 secret ------------------------------------------------------------------------------------------------
    $secret = ''
    $generated = $false
    if ($SecretFromEnv) {
        $secret = [Environment]::GetEnvironmentVariable($SecretFromEnv)
        if (-not $secret) { Step 3 'FAIL' "Environment variable '$SecretFromEnv' is empty or not set."; Result 'FAIL' 'secret missing'; return 1 }
    } elseif ($interactive) {
        if ($existing.secretProtected) {
            Say 'A pairing secret is already saved for this Windows user.'
            $a = Read-Host -Prompt '[K]eep it, [P]aste another, or [G]enerate a new one? (K/P/G, default K)'
        } else {
            $a = Read-Host -Prompt 'Pairing secret: [P]aste the one from Paytience, or [G]enerate a new one? (P/G, default G)'
            if (-not $a) { $a = 'G' }
        }
        if ($a -match '^[pP]') { $secret = Read-SecretHidden 'Paste the pairing secret (hidden, min 32 characters)' }
        elseif ($a -match '^[gG]') { $secret = New-AnkhPairingSecret 48; $generated = $true }
        elseif ($existing.secretProtected) { $secret = '' }
        else { Step 3 'FAIL' 'No secret chosen.'; Result 'FAIL' 'secret missing'; return 1 }
    } else {
        if ($existing.secretProtected) { Step 3 'INFO' 'No -SecretFromEnv given: keeping the secret already saved.' }
        else { Step 3 'FAIL' 'Non-interactive mode needs -SecretFromEnv <ENV_VAR_NAME> (the secret is never accepted as an argument).'; Result 'FAIL' 'secret missing'; return 1 }
    }
    if ($secret) {
        $bad = Test-AnkhPairingSecret $secret
        if ($bad) { Step 3 'FAIL' "Pairing secret rejected: $bad."; Result 'FAIL' 'bad secret'; return 1 }
        $script:KnownSecret = $secret
        if ($generated) {
            Say ''
            Say '=== NEW PAIRING SECRET (shown once, never saved in clear text, never logged) ==='
            Say '    ' ; Write-Host ('    ' + $secret)
            Say '================================================================================'
            Say 'Paste it into Paytience > Connections > AnkhReflect (developer lock) and save it THERE NOW.'
            if ($DryRun) { Say '(dry run: not waiting)' }
            else {
                [void](Read-Host -Prompt 'Press Enter once Paytience has the secret saved')
                try { Clear-Host } catch { }
            }
        }
        Step 3 'PASS' ('pairing secret accepted ({0} characters, not shown)' -f $secret.Length)
    } else { Step 3 'PASS' 'keeping the saved pairing secret' }

    # ---- 4 copy --------------------------------------------------------------------------------------------------
    $copyStatus = 'unchanged'
    try { $copyStatus = Copy-AnkhSources $src $nt ([bool]$DryRun) } catch { Step 4 'FAIL' $_.Exception.Message; Result 'FAIL' 'copy failed'; return 1 }
    $suffix = ''; if ($DryRun) { $suffix = ' (dry run: nothing written)' }
    Step 4 'PASS' ("sources $copyStatus in " + (Join-Path $nt 'bin\Custom\AddOns\AnkhReflect') + $suffix)

    # ---- 5 references --------------------------------------------------------------------------------------------
    # Since D237 the add-on calls DPAPI through crypt32.dll P/Invoke, so NO System.Security reference is needed and nothing in
    # NinjaTrader's project/config files is edited (NinjaTrader owns NinjaTrader.Custom.csproj and rewrites it on compile).
    Step 5 'INFO' 'No NinjaScript reference to add: the add-on needs none (DPAPI via crypt32.dll).'
    Step 5 'PASS' 'references not required. Fallback only if the compile log names System.Security: NinjaScript Editor > right-click > References... > add System.Security > F5 (VERIFY on PC).'

    # ---- 6 settings ----------------------------------------------------------------------------------------------
    $needSelfTest = ($RerunSelfTest.IsPresent -or $copyStatus -ne 'unchanged' -or $existing.selfTestedVersion -ne $ver)
    $s = [pscustomobject]@{
        serverUrl = $wss; enabled = $true; secretProtected = $existing.secretProtected
        allowedAccounts = $existing.allowedAccounts; maxOrdersPerAccountPerDay = $existing.maxOrdersPerAccountPerDay
        autoSelfTestOnStart = $true; selfTestedVersion = $existing.selfTestedVersion
    }
    if ($needSelfTest) { $s.selfTestedVersion = '' }
    if ($secret) {
        try { $s.secretProtected = Protect-AnkhSecret $secret } catch { Step 6 'FAIL' ('Could not protect the secret with DPAPI: ' + $_.Exception.Message); Result 'FAIL' 'DPAPI failed'; return 1 }
    }
    if (-not $s.secretProtected) { Step 6 'FAIL' 'No secret available to save.'; Result 'FAIL' 'secret missing'; return 1 }
    $json = New-AnkhSettingsJson $s
    $setFile = Join-Path $nt 'AnkhReflect\settings.json'
    if ($DryRun) { Step 6 'PASS' "would write $setFile (enabled=true autoSelfTestOnStart=true, secret DPAPI-protected, contents not shown)" }
    else {
        try {
            New-Item -ItemType Directory -Force -Path (Split-Path -Parent $setFile) | Out-Null
            [IO.File]::WriteAllText($setFile, $json, (New-Object Text.UTF8Encoding($false)))
            Step 6 'PASS' "wrote $setFile (enabled=true autoSelfTestOnStart=true selfTestNeeded=$needSelfTest; secret DPAPI-protected for user $env:USERNAME)"
        } catch { Step 6 'FAIL' ('Could not write settings.json: ' + $_.Exception.Message); Result 'FAIL' 'settings write failed'; return 1 }
    }
    $ntOpen = $false
    if ($isWin) { $ntOpen = (@(Get-Process -Name 'NinjaTrader' -ErrorAction SilentlyContinue).Count -gt 0) }
    try { Step 6 'INFO' ('Simulated Data Feed connection: ' + (Add-AnkhSimDataFeed $nt ([bool]$DryRun) $ntOpen)) }
    catch { Step 6 'INFO' ('Simulated Data Feed connection not added (' + $_.Exception.Message + '); add it by hand: Connections > configure > Simulated Data Feed > Add') }

    # ---- 7..10 wait for NinjaTrader -------------------------------------------------------------------------------
    $logFile = Join-Path $nt 'AnkhReflect\ankhreflect.log'
    $since = $script:Started.AddSeconds(-2)
    if ($DryRun -or $NoWait) {
        Step 7 'INFO' 'skipped (dry run / -NoWait)'
        foreach ($n in 8, 9, 10) { Step $n 'INFO' 'skipped (dry run / -NoWait)' }
    } else {
        $ntExe = 'C:\Program Files\NinjaTrader 8\bin\NinjaTrader.exe'
        if ($isWin) { $running = (@(Get-Process -Name 'NinjaTrader' -ErrorAction SilentlyContinue).Count -gt 0) }
        if ($running) {
            # Never closed for you: NinjaTrader may hold a live connection. It only compiles new files on start or F5.
            Step 7 'WAIT' 'NinjaTrader is open, so it cannot compile by itself: restart it (File > Exit, start again) or press F5 in New > NinjaScript Editor. Next time close NinjaTrader before you tap the button and setup starts it for you.'
        } elseif ($isWin -and (Test-Path -LiteralPath $ntExe)) {
            try { Start-Process -FilePath $ntExe -WorkingDirectory (Split-Path -Parent $ntExe) | Out-Null; Step 7 'INFO' 'started NinjaTrader 8 (it compiles the add-on while it starts; log in there if it asks)' }
            catch { Step 7 'WAIT' ('Could not start NinjaTrader (' + $_.Exception.Message + '). Start NinjaTrader 8 now.') }
        } else { Step 7 'WAIT' 'Start NinjaTrader 8 now.' }
        Say 'Also: connect "Simulated Data Feed" in NinjaTrader > Connections so Sim101 has prices (Playback works only while it is playing). Lucid is not needed for the test.'
        Step 7 'INFO' 'waiting for NinjaTrader (compile, connect, self-test)'

        # 8 compile
        $deadline = (Get-Date).AddMinutes($WaitCompileMinutes)
        $compiled = $false
        $nextNote = Get-Date
        while ((Get-Date) -lt $deadline) {
            # Sources unchanged this run: NinjaTrader will not rebuild, so a DLL newer than the newest add-on source counts.
            $compileSince = $since
            if ($copyStatus -eq 'unchanged') {
                $newest = Get-ChildItem -LiteralPath (Join-Path $nt 'bin\Custom\AddOns\AnkhReflect') -Filter '*.cs' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1
                if ($newest) { $compileSince = $newest.LastWriteTime }
            }
            if (Test-CustomDllHasAnkh $nt $compileSince) { $compiled = $true; break }
            # NinjaTrader does not compile new add-on files by itself: press F5 for the user (at most twice, 60 s apart).
            if ($isWin -and -not $DryRun) {
                if (-not $f5At) { $f5At = (Get-Date).AddSeconds(45); $f5Tries = 0 }
                if ($f5Tries -lt 2 -and (Get-Date) -ge $f5At -and @(Get-Process -Name 'NinjaTrader' -ErrorAction SilentlyContinue).Count -gt 0) {
                    $f5Tries++; $f5At = (Get-Date).AddSeconds(60)
                    try { Step 8 'INFO' ('auto-compile: ' + (Invoke-AnkhNtCompile)) } catch { Step 8 'INFO' ('auto-compile failed (' + $_.Exception.Message + '); press F5 in New > NinjaScript Editor') }
                }
            }
            if ((Get-Date) -ge $nextNote) { Step 8 'WAIT' 'waiting for NinjaTrader.Custom.dll to contain AnkhReflect (restart NinjaTrader / press F5 in the NinjaScript Editor)'; $nextNote = (Get-Date).AddSeconds(30) }
            Start-Sleep -Seconds $PollSeconds
        }
        if ($compiled) { Step 8 'PASS' 'NinjaTrader.Custom.dll was rebuilt and contains the AnkhReflect types' }
        else { Step 8 'FAIL' "No rebuilt NinjaTrader.Custom.dll with AnkhReflect after $WaitCompileMinutes min. Open New > NinjaScript Editor, press F5 and read the compile errors (send them or a screenshot); see TROUBLESHOOTING.md."; $failed = $true }

        # 9 connect
        if (-not $failed) {
            $deadline = (Get-Date).AddMinutes($WaitConnectMinutes); $connected = $false; $nextNote = Get-Date
            while ((Get-Date) -lt $deadline) {
                $ls = Get-LogLinesSince $logFile $since
                if (@($ls | Where-Object { $_ -match 'Connected to Paytience' }).Count -gt 0) { $connected = $true; break }
                if ((Get-Date) -ge $nextNote) { Step 9 'WAIT' 'waiting for the log line "Connected to Paytience"'; $nextNote = (Get-Date).AddSeconds(30) }
                Start-Sleep -Seconds $PollSeconds
            }
            if ($connected) { Step 9 'PASS' 'add-on connected to Paytience (log line seen)' }
            else {
                $hint = ''
                $last = @(Get-LogLinesSince $logFile $since | Select-Object -Last 2)
                if ($last.Count -gt 0) { $hint = ' Last log lines: ' + ($last -join ' | ') }
                Step 9 'FAIL' ("No 'Connected to Paytience' within $WaitConnectMinutes min. Check: the secret is saved in Paytience (Connections > AnkhReflect), the address, and the add-on window (New > AnkhReflect) status." + $hint); $failed = $true
            }
        }

        # 10 selftest
        if (-not $failed) {
            if (-not $needSelfTest) {
                $old = @(Get-ChildItem -Path (Join-Path $nt 'AnkhReflect-selftest-*.txt') -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime | Select-Object -Last 1)
                if ($old.Count -gt 0 -and (Select-String -LiteralPath $old[0].FullName -Pattern 'RESULT: PASS' -Quiet)) { Step 10 'PASS' ('already tested for add-on version ' + $ver + ': ' + $old[0].Name + ' says PASS (use -RerunSelfTest to repeat)') }
                else { Step 10 'INFO' ('version ' + $ver + ' is recorded as tested but no PASS file was found; use -RerunSelfTest to repeat.') }
            } else {
                $deadline = (Get-Date).AddMinutes($WaitSelfTestMinutes); $done = $null; $nextNote = Get-Date
                while ((Get-Date) -lt $deadline) {
                    $files = Get-SelfTestFiles $nt $since
                    foreach ($f in $files) { if (Select-String -LiteralPath $f.FullName -Pattern '^RESULT: ' -Quiet) { $done = $f } }
                    if ($done) { break }
                    if ((Get-Date) -ge $nextNote) {
                        $sk = @(Get-LogLinesSince $logFile $since | Where-Object { $_ -match 'AUTO-SELFTEST SKIPPED' } | Select-Object -Last 1)
                        $m = 'waiting for the automatic Sim self-test (needs a Sim account with MNQ prices: connect Simulated Data Feed or Playback)'
                        if ($sk.Count -gt 0) { $m += ' - ' + $sk[0] }
                        Step 10 'WAIT' $m; $nextNote = (Get-Date).AddSeconds(30)
                    }
                    Start-Sleep -Seconds $PollSeconds
                }
                if (-not $done) { Step 10 'FAIL' "No self-test result within $WaitSelfTestMinutes min. Connect Simulated Data Feed / Playback in NinjaTrader > Connections, then restart NinjaTrader (the test runs once per new add-on version; -RerunSelfTest repeats it)."; $failed = $true }
                elseif (Select-String -LiteralPath $done.FullName -Pattern '^RESULT: PASS' -Quiet) { Step 10 'PASS' ('self-test PASS on a Sim account: ' + $done.FullName) }
                else { Step 10 'FAIL' ('self-test FAILED, read ' + $done.FullName + ' and send it. The Sim account was flattened by the test.'); $failed = $true }
            }
        }
    }

    # ---- 11 diagnostics ------------------------------------------------------------------------------------------
    $dd = $DiagDir
    if (-not $dd) { try { $dd = [Environment]::GetFolderPath('Desktop') } catch { $dd = '' } }
    if (-not $dd) { $dd = [IO.Path]::GetTempPath() }
    if ($DryRun) { Step 11 'INFO' 'diagnostics zip not written in dry run' }
    else {
        try { $zip = Write-Diagnostics $nt $dd $ver; Step 11 'PASS' "redacted diagnostics zip (no secrets, no settings.json): $zip" }
        catch { Step 11 'FAIL' ('could not write the diagnostics zip: ' + $_.Exception.Message) }
    }

    # ---- final table ---------------------------------------------------------------------------------------------
    Say ''
    Say 'Summary'
    foreach ($n in 1..11) {
        $last = $script:Results | Where-Object { $_.N -eq $n } | Select-Object -Last 1
        $st = 'n/a'; if ($last) { $st = $last.Status }
        $pad = $script:StepNames[$n].PadRight(12)
        Say ('  {0,2}  {1} {2}' -f $n, $pad, $st)
    }
    if ($failed) { Result 'FAIL' 'see the FAIL step above; send the diagnostics zip'; return 1 }
    if ($DryRun) { Result 'PASS' 'dry run finished, nothing was written'; return 0 }
    if ($NoWait) { Result 'PASS' 'installed and configured; restart NinjaTrader to compile, connect and self-test'; return 0 }
    Result 'PASS' 'AnkhReflect installed, connected to Paytience and Sim self-test passed'
    return 0
}

if (-not $LoadFunctionsOnly) {
    $code = Invoke-AnkhInstall
    exit $code
}
