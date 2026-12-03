# Integration test for the dedicated GitHub Actions Windows runner.
$ErrorActionPreference='Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or !$env:RUNNER_TEMP) {
    throw 'Use only a disposable GitHub-hosted Windows runner.'
}
$checkout=Split-Path -Parent $PSScriptRoot
$repo=Join-Path $env:RUNNER_TEMP ('Qabatiya package '+[char]0x0639)
[void](New-Item -ItemType Directory -Path $repo)
foreach ($directory in 'windows','wallpapers','skill') {
    Copy-Item -LiteralPath (Join-Path $checkout $directory) -Destination $repo -Recurse
}
$installer=Join-Path $repo 'windows\restore_windows.ps1'
$uninstaller=Join-Path $repo 'windows\uninstall_windows.ps1'
$skin=Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'Rainmeter\Skins\QabatiyaHUD'
$before=Test-Path -LiteralPath (Join-Path $env:ProgramFiles 'Rainmeter\Rainmeter.exe')
$dependencies=Join-Path $env:RUNNER_TEMP 'Qabatiya-dependencies'
[void](New-Item -ItemType Directory -Path $dependencies)
if (!$before) {
    $rainmeter=(Get-Content -LiteralPath (Join-Path $repo 'windows\dependencies.json') -Raw | ConvertFrom-Json).rainmeter
    $download=Join-Path $dependencies ([IO.Path]::GetFileName(([uri]$rainmeter.url).AbsolutePath))
    Invoke-WebRequest -UseBasicParsing -Uri $rainmeter.url -TimeoutSec 60 -OutFile $download
    if ((Get-FileHash -LiteralPath $download).Hash -ne $rainmeter.sha256) { throw 'Rainmeter test fixture checksum mismatch.' }
}
& powershell.exe -NoProfile -File $installer -Language en -Offline -NoLaunch -DependencyDirectory $dependencies
if($LASTEXITCODE){throw 'Installation failed.'}
foreach ($lang in 'en','ar') {
    foreach ($ui in 'install_wizard.ps1','settings_windows.ps1','tray_windows.ps1') {
        & powershell.exe -NoProfile -File (Join-Path $repo "windows\$ui") -Language $lang -CheckUi
        if ($LASTEXITCODE) { throw "UI construction failed: $ui ($lang)" }
    }
}
$diagnostics=& powershell.exe -NoProfile -File (Join-Path $repo 'windows\diagnose_windows.ps1') -Language en -Text
if ($LASTEXITCODE -or !($diagnostics -join '')) { throw 'Diagnostics output was empty.' }
$installed=Join-Path $skin '@Resources\State\live_data.inc'
if(!(Select-String -LiteralPath $installed -Pattern '^PrayerSource=(Aladhan|Solar)$' -Quiet)){throw 'Offline data was not generated.'}
& python -B (Join-Path $PSScriptRoot 'capture_ci.py') (Join-Path $env:ProgramFiles 'Rainmeter\Rainmeter.exe') $skin (Join-Path $repo 'windows')
if ($LASTEXITCODE) { throw 'The hosted live layout check did not complete.' }
$ini=Join-Path $env:APPDATA 'Rainmeter\Rainmeter.ini'
$sentinel=Join-Path (Split-Path -Parent $skin) 'Sentinel\original.txt'
[void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $sentinel))
Set-Content -LiteralPath $sentinel 'unrelated user file'
Add-Content -LiteralPath $ini -Value @('','[Sentinel\Other]','Active=0') -Encoding Unicode
. (Join-Path $repo 'windows\maintenance.ps1')
$clock='QabatiyaHUD\Monitor1\ClockWeather'
$sample=Read-Ini $ini
Set-Option $sample $clock WindowX '126@0'
Write-Ini $ini $sample
if ('WindowX=126@0' -notin (Read-Ini $ini)[$clock]) { throw 'The fixture did not persist the widget position.' }
& powershell.exe -NoProfile -File $installer -Language ar -Offline -NoLaunch
if($LASTEXITCODE){throw 'Reinstallation failed.'}
if ('WindowX=126@0' -notin (Read-Ini $ini)[$clock]) { throw 'Reinstall changed a user widget position.' }
$link=Join-Path ([Environment]::GetFolderPath('Startup')) 'QabatiyaHUD.lnk'
if(!(Test-Path -LiteralPath $link -PathType Leaf)){throw 'Managed startup shortcut missing.'}
if(!(Select-String -LiteralPath $ini -SimpleMatch '[Sentinel\Other]' -Quiet)){throw 'Unrelated config section disappeared.'}
$source=Join-Path $repo 'windows\Skins\QabatiyaHUD\@Resources\Scripts\update_hud.py'
$original=[IO.File]::ReadAllBytes($source)
try {
    Set-Content -LiteralPath $source 'raise SystemExit(27)' -Encoding ascii
    & powershell.exe -NoProfile -File $installer -Offline -NoLaunch
    if($LASTEXITCODE -ne 1){throw 'Injected update failure did not trigger rollback.'}
} finally { [IO.File]::WriteAllBytes($source,$original) }
if(!(Select-String -LiteralPath (Join-Path $skin '@Resources\Scripts\update_hud.py') -SimpleMatch 'def cli():' -Quiet)){
    throw 'Rollback did not restore the prior updater.'
}
$ledger=Join-Path $env:LOCALAPPDATA 'QabatiyaHUD\installation.json'
$originalLedger=[IO.File]::ReadAllBytes($ledger)
$failure=Join-Path $repo 'wallpaper-failure.py'
Set-Content -LiteralPath $failure 'raise SystemExit(31)' -Encoding ascii
try {
    $probe=Get-Content -LiteralPath $ledger -Raw -Encoding UTF8 | ConvertFrom-Json
    $probe.WallpaperModule=$failure
    $probe | ConvertTo-Json -Depth 9 | Set-Content -LiteralPath $ledger -Encoding UTF8
    & powershell.exe -NoProfile -File $uninstaller -Language en
    if (!$LASTEXITCODE -or !(Test-Path -LiteralPath $ledger) -or !(Test-Path -LiteralPath $installed) -or
        !(Test-Path -LiteralPath $link)) { throw 'Failed wallpaper restoration did not leave uninstall retryable.' }
    'Uninstall retained its recovery ledger and HUD files after an injected wallpaper error.'
} finally { [IO.File]::WriteAllBytes($ledger,$originalLedger) }
& powershell.exe -NoProfile -File $uninstaller -Language ar
if($LASTEXITCODE -or !(Test-Path -LiteralPath $sentinel) -or (Test-Path -LiteralPath $link) -or
   !(Select-String -LiteralPath $ini -SimpleMatch '[Sentinel\Other]' -Quiet) -or
   (Select-String -LiteralPath $ini -Pattern '^\[QabatiyaHUD\\' -Quiet)){
    throw 'Removal did not preserve unrelated files, or left active HUD settings.'
}
if(!(Test-Path -LiteralPath (Join-Path $env:ProgramFiles 'Rainmeter\Rainmeter.exe'))){throw 'Shared Rainmeter dependency was removed.'}
"Disposable Windows runner: install, reinstall, rollback and uninstall passed. Rainmeter was present before setup: $before"
