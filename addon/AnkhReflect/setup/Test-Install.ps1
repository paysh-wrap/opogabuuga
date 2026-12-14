# Tests for Install-AnkhReflect.ps1. Run with PowerShell 7 or Windows PowerShell 5.1:   pwsh -NoProfile -File Test-Install.ps1
# Works on Linux/macOS/Windows: it uses a fake NinjaTrader folder (-NtRoot) and never needs NinjaTrader. On non-Windows the secret is
# "protected" with a test-only marker (the installer refuses that branch on Windows). NOTE: written in a container WITHOUT PowerShell:
# NOT EXECUTED when committed. Run it once on the PC / in CI and fix anything it reports.
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$installer = Join-Path $here 'Install-AnkhReflect.ps1'
. $installer -LoadFunctionsOnly
$script:pass = 0; $script:fail = 0
function T([string]$name, [scriptblock]$body) {
    try { & $body; $script:pass++; Write-Host "  ok    $name" } catch { $script:fail++; Write-Host "  FAIL  $name -> $($_.Exception.Message)" }
}
function Eq($a, $b, [string]$what = '') { if ($a -ne $b) { throw "expected [$b] got [$a] $what" } }
function IsTrue($c, [string]$what = '') { if (-not $c) { throw "assert failed $what" } }
function Throws([scriptblock]$b, [string]$like) {
    $threw = $false; try { & $b } catch { $threw = $true; if ($like -and $_.Exception.Message -notlike "*$like*") { throw "wrong message: $($_.Exception.Message)" } }
    if (-not $threw) { throw 'expected an exception' }
}
$hostExe = (Get-Process -Id $PID).Path

# ---- address normalisation
T 'address: https -> wss with path' { Eq (ConvertTo-AnkhWsUrl 'https://paytience.example.com') 'wss://paytience.example.com/api/ankh/ws' }
T 'address: bare host, trailing slash, dashboard path, query' {
    Eq (ConvertTo-AnkhWsUrl 'paytience.example.com') 'wss://paytience.example.com/api/ankh/ws'
    Eq (ConvertTo-AnkhWsUrl 'https://paytience.example.com/') 'wss://paytience.example.com/api/ankh/ws'
    Eq (ConvertTo-AnkhWsUrl 'https://paytience.example.com/connections?x=1#y') 'wss://paytience.example.com/api/ankh/ws'
}
T 'address: wss kept, port kept, default port dropped' {
    Eq (ConvertTo-AnkhWsUrl 'wss://h.example.com/api/ankh/ws') 'wss://h.example.com/api/ankh/ws'
    Eq (ConvertTo-AnkhWsUrl 'https://h.example.com:8443') 'wss://h.example.com:8443/api/ankh/ws'
    Eq (ConvertTo-AnkhWsUrl 'https://h.example.com:443') 'wss://h.example.com/api/ankh/ws'
}
T 'address: ws:// only for localhost' {
    Eq (ConvertTo-AnkhWsUrl 'ws://localhost:8000/api/ankh/ws') 'ws://localhost:8000/api/ankh/ws'
    Eq (ConvertTo-AnkhWsUrl 'http://127.0.0.1:8000') 'ws://127.0.0.1:8000/api/ankh/ws'
    Throws { ConvertTo-AnkhWsUrl 'ws://paytience.example.com/api/ankh/ws' } 'localhost'
    Throws { ConvertTo-AnkhWsUrl 'http://paytience.example.com' } 'localhost'
}
T 'address: rejects empty, ftp, credentials, wrong ws path' {
    Throws { ConvertTo-AnkhWsUrl '' } 'No address'
    Throws { ConvertTo-AnkhWsUrl 'ftp://h.example.com' } 'scheme'
    Throws { ConvertTo-AnkhWsUrl 'https://user:pw@h.example.com' } 'user name'
    Throws { ConvertTo-AnkhWsUrl 'wss://h.example.com/other' } '/api/ankh/ws'
}
T 'health url' { Eq (Get-AnkhHealthUrl 'wss://h.example.com:8443/api/ankh/ws') 'https://h.example.com:8443/api/health'; Eq (Get-AnkhHealthUrl 'ws://localhost:8000/api/ankh/ws') 'http://localhost:8000/api/health' }

# ---- secret rules
T 'secret: min 32, no spaces, ASCII only' {
    IsTrue ((Test-AnkhPairingSecret ('a' * 31)) -ne $null); IsTrue ((Test-AnkhPairingSecret ('a' * 32)) -eq $null)
    IsTrue ((Test-AnkhPairingSecret (('a' * 20) + ' ' + ('b' * 20))) -ne $null)
    IsTrue ((Test-AnkhPairingSecret (('a' * 40) + [string][char]233)) -ne $null); IsTrue ((Test-AnkhPairingSecret '') -ne $null)
}
T 'secret: generated is 48 random alphanumerics, accepted, unique' {
    $a = New-AnkhPairingSecret 48; $b = New-AnkhPairingSecret 48
    Eq $a.Length 48; IsTrue ($a -match '^[A-Za-z0-9]{48}$'); IsTrue ($a -ne $b); IsTrue ((Test-AnkhPairingSecret $a) -eq $null)
}

# ---- settings.json format (must match Core/SettingsFile.cs and setup/settings.sample.json, which the C# tests also parse)
T 'settings json: equals the shared sample byte for byte' {
    $s = [pscustomobject]@{ serverUrl = 'wss://paytience.example.com/api/ankh/ws'; enabled = $true; secretProtected = 'U0FNUExFLUJBU0U2NA=='; allowedAccounts = @(); maxOrdersPerAccountPerDay = 0; autoSelfTestOnStart = $true; selfTestedVersion = '' }
    Eq (New-AnkhSettingsJson $s) ((Get-Content -LiteralPath (Join-Path $here 'settings.sample.json') -Raw).Trim())
}
T 'settings json: parses back, escapes, keeps allowed accounts' {
    $s = [pscustomobject]@{ serverUrl = 'wss://h/api/ankh/ws'; enabled = $true; secretProtected = 'abc'; allowedAccounts = @('LTP100K1', 'Sim"101'); maxOrdersPerAccountPerDay = 5; autoSelfTestOnStart = $false; selfTestedVersion = '0.2.0' }
    $o = (New-AnkhSettingsJson $s) | ConvertFrom-Json
    Eq $o.allowedAccounts.Count 2; Eq $o.allowedAccounts[1] 'Sim"101'; Eq $o.maxOrdersPerAccountPerDay 5; Eq $o.autoSelfTestOnStart $false; Eq $o.selfTestedVersion '0.2.0'
}

# ---- fake NinjaTrader tree + child runs
$tmp = Join-Path ([IO.Path]::GetTempPath()) ('ankh-test-' + [Guid]::NewGuid().ToString('N'))
$nt = Join-Path $tmp 'NinjaTrader 8'; $diag = Join-Path $tmp 'diag'; $srcCopy = Join-Path $tmp 'src'
New-Item -ItemType Directory -Force -Path (Join-Path $nt 'workspaces'), (Join-Path $nt 'db'), (Join-Path $nt 'bin\Custom'), $diag | Out-Null
$real = (Resolve-Path (Join-Path $here '..')).Path
New-Item -ItemType Directory -Force -Path (Join-Path $srcCopy 'Core'), (Join-Path $srcCopy 'NT8') | Out-Null
Copy-Item (Join-Path $real 'Core\*.cs') (Join-Path $srcCopy 'Core'); Copy-Item (Join-Path $real 'NT8\*.cs') (Join-Path $srcCopy 'NT8')
$secret = New-AnkhPairingSecret 48
$env:ANKH_TEST_SECRET = $secret
function Run-Installer([string[]]$more) {
    $a = @('-NoProfile', '-File', $installer, '-NonInteractive', '-ServerUrl', 'https://paytience.example.com', '-SecretFromEnv', 'ANKH_TEST_SECRET', '-NtRoot', $nt, '-SourceRoot', $srcCopy, '-NoWait', '-SkipReachabilityCheck', '-DiagDir', $diag) + $more
    $out = & $hostExe @a 2>&1 | Out-String
    return [pscustomobject]@{ Code = $LASTEXITCODE; Out = $out }
}
function TreeHash([string]$root) { (Get-ChildItem -LiteralPath $root -Recurse -File | Sort-Object FullName | ForEach-Object { $_.FullName.Substring($root.Length) + ':' + (Get-FileHash -LiteralPath $_.FullName).Hash }) -join '|' }
$dest = Join-Path $nt 'bin\Custom\AddOns\AnkhReflect'

T 'dry run writes nothing' {
    $before = TreeHash $nt
    $r = Run-Installer @('-DryRun')
    Eq $r.Code 0 $r.Out; Eq (TreeHash $nt) $before; IsTrue ($r.Out -match 'RESULT PASS'); IsTrue (-not (Test-Path $dest))
}
T 'install copies Core+NT8 sources flat, writes settings.json, never prints the secret' {
    $r = Run-Installer @()
    Eq $r.Code 0 $r.Out
    $want = @(Get-ChildItem (Join-Path $srcCopy 'Core\*.cs'), (Join-Path $srcCopy 'NT8\*.cs')).Count
    Eq @(Get-ChildItem $dest -Filter *.cs).Count $want
    IsTrue (Test-Path (Join-Path $dest 'SettingsFile.cs')); IsTrue (Test-Path (Join-Path $dest 'AutoSelfTest.cs'))
    IsTrue (-not $r.Out.Contains($secret) -and $r.Out -notmatch [regex]::Escape($secret))
    $raw = Get-Content (Join-Path $nt 'AnkhReflect\settings.json') -Raw
    IsTrue (-not $raw.Contains($secret))
    $o = $raw | ConvertFrom-Json
    Eq $o.serverUrl 'wss://paytience.example.com/api/ankh/ws'; Eq $o.enabled $true; Eq $o.autoSelfTestOnStart $true; Eq $o.selfTestedVersion ''
    IsTrue ($o.secretProtected.Length -gt 20)
    IsTrue ($r.Out -match '(?m)^STEP 4 copy PASS'); IsTrue ($r.Out -match '(?m)^STEP 6 settings PASS'); IsTrue ($r.Out -match '(?m)^RESULT PASS')
}
T 'diagnostics zip has no secret and no settings.json' {
    $zip = @(Get-ChildItem $diag -Filter *.zip)[0]
    IsTrue ($zip -ne $null)
    $x = Join-Path $tmp 'unz'; Expand-Archive -LiteralPath $zip.FullName -DestinationPath $x -Force
    IsTrue (-not (Test-Path (Join-Path $x 'settings.json')))
    foreach ($f in Get-ChildItem $x -File) { IsTrue (-not (Get-Content $f.FullName -Raw).Contains($secret)) $f.Name }
    IsTrue (Test-Path (Join-Path $x 'versions.txt'))
}
T 'second run is idempotent (unchanged, no backup)' {
    $r = Run-Installer @()
    Eq $r.Code 0 $r.Out; IsTrue ($r.Out -match 'sources unchanged'); Eq @(Get-ChildItem $nt -Directory -Filter 'AnkhReflect.bak-*').Count 0
}
T 'changed source: old copy is moved OUTSIDE Custom, no .cs under Custom twice' {
    Add-Content -LiteralPath (Join-Path $srcCopy 'Core\Wire.cs') -Value '// changed'
    $r = Run-Installer @()
    Eq $r.Code 0 $r.Out
    $bak = @(Get-ChildItem $nt -Directory -Filter 'AnkhReflect.bak-*'); Eq $bak.Count 1
    IsTrue ($bak[0].FullName -notlike '*\bin\Custom\*' -and $bak[0].FullName -notlike '*/bin/Custom/*')
    IsTrue ((Get-Content (Join-Path $dest 'Wire.cs') -Raw) -match '// changed')
    IsTrue ($r.Out -match 'sources updated')
}
T 'keeps the saved secret when no env var is given, and keeps allowedAccounts' {
    $p = Join-Path $nt 'AnkhReflect\settings.json'
    $o = Get-Content $p -Raw | ConvertFrom-Json; $keep = $o.secretProtected
    $o | Add-Member -NotePropertyName allowedAccounts -NotePropertyValue @('LTP100K1') -Force
    Set-Content -LiteralPath $p -Value ($o | ConvertTo-Json -Compress) -Encoding UTF8
    $a = @('-NoProfile', '-File', $installer, '-NonInteractive', '-ServerUrl', 'https://paytience.example.com', '-NtRoot', $nt, '-SourceRoot', $srcCopy, '-NoWait', '-SkipReachabilityCheck', '-DiagDir', $diag)
    $out = & $hostExe @a 2>&1 | Out-String
    Eq $LASTEXITCODE 0 $out
    $n = Get-Content $p -Raw | ConvertFrom-Json
    Eq $n.secretProtected $keep; Eq @($n.allowedAccounts)[0] 'LTP100K1'
}
T 'non-interactive without a secret on a fresh folder fails with exit 1' {
    $nt2 = Join-Path $tmp 'NT2'; New-Item -ItemType Directory -Force -Path $nt2 | Out-Null
    $a = @('-NoProfile', '-File', $installer, '-NonInteractive', '-ServerUrl', 'https://paytience.example.com', '-NtRoot', $nt2, '-SourceRoot', $srcCopy, '-NoWait', '-SkipReachabilityCheck', '-DiagDir', $diag)
    $out = & $hostExe @a 2>&1 | Out-String
    Eq $LASTEXITCODE 1 $out; IsTrue ($out -match 'STEP 3 secret FAIL'); IsTrue ($out -match 'RESULT FAIL')
    IsTrue ($out -match 'brand new')   # fresh-folder checklist
}
T 'short secret from env is refused (exit 1)' {
    $env:ANKH_TEST_SECRET = 'short'
    $r = Run-Installer @(); $env:ANKH_TEST_SECRET = $secret
    Eq $r.Code 1 $r.Out; IsTrue ($r.Out -match 'STEP 3 secret FAIL')
}
T 'ws:// to a non-local host is refused (exit 1)' {
    $r = Run-Installer @('-ServerUrl', 'ws://paytience.example.com/api/ankh/ws')
    Eq $r.Code 1 $r.Out; IsTrue ($r.Out -match 'STEP 2 address FAIL')
}
T 'missing NinjaTrader folder -> exit 2' {
    $r = Run-Installer @('-NtRoot', (Join-Path $tmp 'does-not-exist'))
    Eq $r.Code 2 $r.Out; IsTrue ($r.Out -match 'STEP 1 preflight FAIL'); IsTrue ($r.Out -match 'RESULT FAIL')
}
T 'every progress line is STEP <n> <name> <STATUS> or RESULT' {
    $r = Run-Installer @('-DryRun')
    foreach ($l in ($r.Out -split "`r?`n")) { if ($l -match '^(STEP|RESULT)') { IsTrue ($l -match '^(STEP \d+ [a-z]+ (PASS|FAIL|INFO|WAIT) .+|RESULT (PASS|FAIL) .+)$') $l } }
}

Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item Env:ANKH_TEST_SECRET -ErrorAction SilentlyContinue
Write-Host ("`n{0} passed, {1} failed" -f $script:pass, $script:fail)
if ($script:fail -gt 0) { exit 1 } else { exit 0 }
