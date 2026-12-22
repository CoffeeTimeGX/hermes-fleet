<#
.SYNOPSIS
  The home set-up on a real Windows PC, in Windows PowerShell 5.1, as the owner types it.

.DESCRIPTION
  Runs home\install.ps1, then the commands of the guides: the fleet command in a new window,
  lists with a comma, subjects in any language, Git Bash (Hermes runs its commands with it) and
  a Windows user name with an accent. No VPS, no Tailscale and no Hermes (a stand-in keeps the
  gateway's place): this PC's side only.

  It is for CI. It writes into your own profile (the inventory, the SSH key, the PATH) like the
  installer does, so on your own PC it asks for -OnThisPC.
#>
param([switch]$OnThisPC)
if (-not $env:CI -and -not $OnThisPC) {
  throw "This test writes into your own Windows profile. Add -OnThisPC to run it all the same."
}
# GitHub starts scripts with "Stop", which ends them at the first line a program writes to its
# error output (git and ssh write there all the time). A PowerShell window has "Continue".
$ErrorActionPreference = 'Continue'
$repo = Split-Path -Parent $PSScriptRoot
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$script:failed = 0

# Check WHAT { COMMAND } PATTERN [EXIT]: run the command as typed, look at its text and exit code.
function Check([string]$What, [scriptblock]$Command, [string]$Pattern, [int]$Exit = 0) {
  $out = (& $Command 2>&1 | ForEach-Object { "$_" }) -join "`n"
  $code = $LASTEXITCODE
  if ($code -eq $Exit -and $out -match $Pattern) { Write-Host "PASS $What" -ForegroundColor Green; return }
  Write-Host "FAIL $What (exit code $code, wanted $Exit and /$Pattern/)" -ForegroundColor Red
  Write-Host $out
  $script:failed++
}

# This file stays plain ASCII: Windows PowerShell 5.1 reads a script without a mark in the old code page.
$e = [char]0xE9
$french = "Cr$([char]0xE8)me br$([char]0xFB)l${e}e & l'${e}t${e}, 100% maison"
$arabic = -join [char[]](0x0633, 0x064A, 0x0627, 0x0631, 0x0627, 0x062A, 0x20, 0x0642, 0x062F, 0x064A, 0x0645, 0x0629)
$ini = Join-Path $HOME '.config\fleet\fleet.ini'

Check 'the installer runs to its end' {
  powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\home\install.ps1" -SkipTailscale -SkipHermes
} 'Done\. Next steps'
# What a NEW PowerShell window gets, as the installer says to open one.
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')

Check 'a new window knows the fleet command' { fleet list } '(?s)NODE +HOST.*vps1 +vps1 .*vps5 +vps5 '
Check 'fleet doctor only misses Hermes' { fleet doctor } '(?s)\[FAIL\] hermes: not found.*not set up yet.*1 required check\(s\) failed' 1
Check 'a list with a comma needs no quotes' { fleet status vps1,vps3 } '(?s)^NODE.*\nvps1 +NOT SET UP.*\nvps3 +NOT SET UP[^\n]*$'
Check 'ping says which VPS does not answer' { fleet ping vps1,vps3 } '(?s)vps1 +UNREACHABLE.*vps3 +UNREACHABLE' 1
Check 'a VPS never set up is no problem' { fleet health } 'no VPS to look at'

Check 'a subject' { fleet subject vps1 "Deep sea creatures" } '^vps1 makes videos about: Deep sea creatures'
Check 'a subject with accents, an apostrophe, & and %' { fleet subject vps2 $french } ('^vps2 makes videos about: ' + [regex]::Escape($french))
Check 'a subject in Arabic' { fleet subject vps3 $arabic } ('^vps3 makes videos about: ' + $arabic)
Check 'the inventory holds them as typed' { cmd /c exit 0; Get-Content -Encoding UTF8 $ini } `
  ('(?s)subject = Deep sea creatures\n.*subject = ' + [regex]::Escape($french) + '\n.*subject = ' + $arabic + '\n')
Check 'fleet subject lists them' { fleet subject } "(?s)Deep sea creatures.*$arabic"
Check 'a new subject takes the place of the old one' { fleet subject vps1 "Old cars" } '^vps1 makes videos about: Old cars'
Check 'the first video goes to its VPS, with the glasses rule' {
  fleet dispatch --prompt "About the first tail fins" --channel vps1 --dry-run
} '(?s)"channel": "vps1".*lab-glasses\.md.*"subject": "Old cars"'

$bash = Join-Path $env:ProgramFiles 'Git\bin\bash.exe'
Check 'Git Bash runs it too, accents and Arabic included' { & $bash -lc 'fleet subject' } "(?s)Old cars.*l'${e}t${e}, 100% maison.*$arabic"
Check 'and so does cmd' { cmd /c 'fleet list' } 'vps1 +vps1 '

$open = (Get-Acl (Join-Path $HOME '.config\fleet\secrets')).Access |
  Where-Object { "$($_.IdentityReference)" -match 'Users$|Everyone|Authenticated' }
Check 'only you can open the secrets folder' { cmd /c exit 0; "others: $open" } '^others: $'

# The Hermes gateway, with a stand-in for Hermes where its installer puts the real one, and the
# fleet's watch as a real scheduled task. Never on a PC that has Hermes: it would write into its folder.
$hh = Join-Path $env:LOCALAPPDATA 'hermes'
if ($env:CI -and -not (Test-Path $hh)) {
  New-Item -ItemType Directory -Force -Path "$hh\bin" | Out-Null
  $py = (py -3 -c "import sys; print(sys.executable)")
  Set-Content -Encoding ASCII "$hh\bin\hermes.cmd" "@echo off`r`nset HERMES_HOME=$hh`r`n`"$py`" `"$repo\tests\lib\hermes-stub.py`" %*"
  Check 'the gateway is not kept yet' { fleet gateway } `
    '(?s)running now: +NO.*starts when you log in: +NO.*watched every 10 minutes: +NO.*fleet gateway keep' 1
  Check 'fleet gateway keep installs it, starts it and watches it' { fleet gateway keep } `
    '(?s)scheduled task Fleet_Gateway_Watch.*running now: +yes.*starts when you log in: +yes.*watched every 10 minutes: +yes'
  Check 'Windows holds the watch as the fleet wrote it' { schtasks /Query /TN Fleet_Gateway_Watch /XML } `
    '(?s)^(?=.*<Interval>PT10M</Interval>)(?=.*<StopIfGoingOnBatteries>false)(?=.*<StartWhenAvailable>true)(?=.*pythonw\.exe)(?=.*gateway watch)'
  Check 'fleet doctor sees a gateway that comes back by itself' { fleet doctor } `
    '(?s)\[  ok\] the Hermes gateway is running.*\[  ok\] the Hermes gateway comes back by itself' 1
  Remove-Item "$hh\gateway_state.json"
  Check 'the watch starts a gateway that is gone' { fleet gateway watch; fleet gateway } `
    '(?s)running now: +yes.*The watch started it again'
  # Windows runs the task itself, without a window: python has no output to write to there.
  Remove-Item "$hh\gateway_state.json"
  Check 'Windows runs the watch, and it starts the gateway' {
    schtasks /Run /TN Fleet_Gateway_Watch | Out-Null
    foreach ($i in 1..30) { if (Test-Path "$hh\gateway_state.json") { break }; Start-Sleep -Seconds 2 }
    fleet gateway
  } 'running now: +yes'
  Check 'fleet gateway off removes the watch' { fleet gateway off; fleet gateway } `
    '(?s)The watch is off.*watched every 10 minutes: +NO' 1
  Check 'and Windows no longer has it' { schtasks /Query /TN Fleet_Gateway_Watch } '.' 1
}

# A Windows user name with an accent and a space: the fleet folder of that user holds them too.
$zoe = Join-Path $env:SystemDrive "Users\Zo$e Test"
New-Item -ItemType Directory -Force -Path "$zoe\hermes-fleet" | Out-Null
Copy-Item -Recurse -Force "$repo\home", "$repo\vps" "$zoe\hermes-fleet"
$me = $env:USERPROFILE
$env:USERPROFILE = $zoe
Check 'fleet init for a user name with an accent' { py -3 "$zoe\hermes-fleet\home\bin\fleet" init --no-hermes } 'Your fleet public key'
Check 'and its fleet command runs' { & "$zoe\.local\bin\fleet.cmd" subject vps1 "Deep sea creatures" } '^vps1 makes videos about: Deep sea creatures'
$env:USERPROFILE = $me

if ($script:failed) { Write-Host "$script:failed check(s) failed" -ForegroundColor Red; exit 1 }
Write-Host 'windows-setup: all passed' -ForegroundColor Green
exit 0
