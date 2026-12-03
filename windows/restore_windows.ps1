#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('en','ar')][string]$Language=$(if ((Get-UICulture).TwoLetterISOLanguageName -eq 'ar') {'ar'} else {'en'}),
      [switch]$NoStartup,[switch]$KeepWallpaper,[switch]$Offline,[switch]$InstallSkill,[switch]$NoLaunch,
      [string]$DependencyDirectory,[switch]$ResetLayout)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'maintenance.ps1')
. (Join-Path $PSScriptRoot 'dependency_setup.ps1')
. (Join-Path $PSScriptRoot 'display_layout.ps1')
$repo=Split-Path -Parent $PSScriptRoot
$bundle=Join-Path $PSScriptRoot 'RainmeterData'
$source=Join-Path $PSScriptRoot 'Skins\QabatiyaHUD'
$lock=Open-MaintenanceLock
$log=Join-Path $homeData ('install-'+[guid]::NewGuid().ToString('N')+'.log')
Start-Transcript -Path $log | Out-Null
$ok=$false
$offlinePrior=$env:QABATIYAHUD_OFFLINE
try {
    if ($Offline) { $env:QABATIYAHUD_OFFLINE='1' }
    if (Test-Path -LiteralPath $pending) {
        Say 'Recovering the previous interrupted installation…' 'جارٍ استرداد التثبيت السابق الذي لم يكتمل…'
        Undo-Pending (Read-Record $pending)
    }
    Say 'Checking dependencies and application files…' 'جارٍ التحقق من المتطلبات وملفات التطبيق…'
    $manifest=Join-Path $PSScriptRoot 'dependencies.json'
    $python=Find-Python
    if (!$python) { Install-Dependency 'python' $manifest $DependencyDirectory; $python=Find-Python }
    if (!$python) { throw 'Python 3.9 or newer was not found.' }
    if (!(Test-Path -LiteralPath $rainmeter -PathType Leaf)) { Install-Dependency 'rainmeter' $manifest $DependencyDirectory }
    $exe=[IO.File]::ReadAllBytes($rainmeter)
    if ($exe.Length -lt 64 -or [BitConverter]::ToUInt16($exe,[BitConverter]::ToInt32($exe,60)+4) -ne 0x8664) {
        throw 'Rainmeter x64 is required.'
    }
    $frost=Join-Path $bundle 'Plugins\FrostBehind.dll'
    $expected=(Read-Record $manifest).frost.sha256
    if (!$expected -or (Get-FileHash -LiteralPath $frost).Hash -ne $expected) { throw 'FrostBehind SHA-256 mismatch.' }
    $existing=Read-Record $ownership
    $prefs=Join-Path $skin '@Resources\State\preferences.json'
    $previousPrefs=Read-Record $prefs
    if (!$Offline -and !$KeepWallpaper -and !$previousPrefs.WallpaperFolder) {
        Say 'Verifying the wallpaper collection…' 'جارٍ التحقق من مجموعة الخلفيات…'
        & $python -B (Join-Path $repo 'wallpapers\fetch_wallpapers.py')
        if ($LASTEXITCODE) { throw 'Wallpaper verification failed. You can rerun setup to continue.' }
    }
    $recovery=Join-Path (Join-Path $homeData 'Recovery') ([guid]::NewGuid().ToString('N'))
    [void](New-Item -ItemType Directory -Force -Path $recovery)
    foreach ($module in 'backdrop.py','extras.py','wallpaper_rotation.py','wallpaper_recovery.py','preferences.py') {
        Copy-Item -LiteralPath (Join-Path $source "@Resources\Scripts\$module") -Destination $recovery
    }
    $wallpaperModule=Join-Path $recovery 'wallpaper_recovery.py'
    $wallpaper=Join-Path $recovery 'wallpaper.json'
    Invoke-Wallpaper $python $wallpaperModule capture $wallpaper
    $supported=(Read-Record $wallpaper).supported
    $rotate=(!$Offline -and !$KeepWallpaper -and $supported)
    if (!$rotate) { Say 'Keeping the current desktop background.' 'سيبقى إعداد خلفية سطح المكتب الحالي.' }

    $wasRunning=[bool](Get-Process Rainmeter -ErrorAction SilentlyContinue)
    $layoutIni=Join-Path $layout 'Rainmeter.ini'
    $wallpaperState=Join-Path $skin '@Resources\State\wallpaper_state.json'
    $displayFile=Join-Path $skin '@Resources\Display.inc'
    $keepPositions=($existing -and !$ResetLayout -and (Test-Path -LiteralPath $displayFile -PathType Leaf))
    $priorDisplay=if ($keepPositions) { Get-Content -LiteralPath $displayFile }
    $items=[ordered]@{}
    foreach($file in Get-ChildItem -LiteralPath $source -Recurse -File) {
        $relative=$file.FullName.Substring($source.Length+1)
        if ($relative -match '(^|\\)__pycache__(\\|$)|\.pyc$') { continue }
        $target=Join-Path $skin $relative
        if ($relative -match '^@Resources\\(Cache|State)\\' -and (Test-Path -LiteralPath $target)) { continue }
        $items[$target]=$file.FullName
    }
    $management=Join-Path $skin '@Resources\Tools'
    foreach ($name in 'maintenance.ps1','display_layout.ps1','layout_runtime.ps1','app_common.ps1',
            'settings_windows.ps1','tray_windows.ps1','diagnose_windows.ps1','update_check.ps1','version.txt') {
        $items[(Join-Path $management $name)]=Join-Path $PSScriptRoot $name
    }
    if(!(Test-Path -LiteralPath $plugin)) { $items[$plugin]=$frost }
    else {
        if((Get-FileHash -LiteralPath $plugin).Hash -ne $expected){
            Say 'Keeping the existing FrostBehind installation. Its version may differ.' 'سيُحتفظ بإصدار FrostBehind المثبّت مسبقاً وقد يختلف عن الإصدار المرفق.'
        }
    }
    if ($InstallSkill) {
        $names=@('AGENTS.md','QABATIYA_HUD_SKILL.md','SKILL.md','SKILL.md')
        for($i=0;$i -lt $names.Count;$i++) { $items[$guideFiles[$i]]=Join-Path (Join-Path $repo 'skill') $names[$i] }
    }
    $commonStartup=[Environment]::GetFolderPath('CommonStartup')
    $startupEntries=@(Get-ChildItem -LiteralPath $startup,$commonStartup -Filter '*.lnk' -ErrorAction SilentlyContinue)
    $wsh=New-Object -ComObject WScript.Shell
    $startupExists=$false
    foreach ($entry in $startupEntries) {
        if ([IO.Path]::GetFileName($wsh.CreateShortcut($entry.FullName).TargetPath) -ieq 'Rainmeter.exe') { $startupExists=$true }
    }
    foreach ($run in 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run','HKLM:\Software\Microsoft\Windows\CurrentVersion\Run') {
        $values=Get-ItemProperty -LiteralPath $run -ErrorAction SilentlyContinue
        if ($values -and @($values.PSObject.Properties | Where-Object { $_.Value -match '(?i)\bRainmeter\.exe\b' }).Count) { $startupExists=$true }
    }
    $addStartup=(!$NoStartup -and !$startupExists)
    $targets=@($items.Keys)+@($activeIni,$layoutIni,$prefs,$ownership)
    if ($addStartup) { $targets+=$link }

    Say 'Backing up Rainmeter and preparing the layout…' 'جارٍ نسخ إعدادات Rainmeter احتياطياً وتجهيز التخطيط…'
    Stop-HudProcess
    try {
        $snapshot=@(Take-Snapshot $targets $recovery)
        $record=@{Files=$snapshot; WasRunning=$wasRunning; WallpaperChanged=$rotate;
            Wallpaper=$wallpaper; WallpaperModule=$wallpaperModule; WallpaperState=$wallpaperState; Python=$python}
        Write-Record $pending $record
    } catch {
        if ($wasRunning) { Start-HudProcess }
        throw
    }
    foreach ($target in $items.Keys) {
        [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $target))
        Copy-Item -LiteralPath $items[$target] -Destination $target -Force
    }

    $runtime=Join-Path $skin '@Resources\Runtime.inc'
    Set-Content -LiteralPath $runtime -Value @('[Variables]',"PythonExe=$python") -Encoding Unicode
    $newPrefs=@{Language=$Language;WallpaperEnabled=$rotate;WallpaperSeconds=600;Scale=1.0;Method=0}
    if ($previousPrefs) {
        foreach($key in 'WallpaperSeconds','Scale','Method','WallpaperFolder','Appearance','GamingMode',
                'BatterySaving','AutoLayout','PrayerNotifications','AdhanWav') {
            if ($previousPrefs.PSObject.Properties[$key]) { $newPrefs[$key]=$previousPrefs.$key }
        }
        if (!$previousPrefs.WallpaperEnabled) { $newPrefs.WallpaperEnabled=$false }
    }
    Write-Record $prefs $newPrefs
    Add-Type -AssemblyName System.Windows.Forms
    $screens=@([System.Windows.Forms.Screen]::AllScreens | Sort-Object @{Expression={if($_.Primary){0}else{1}}},DeviceName |
        ForEach-Object {$_.WorkingArea})
    if (!$screens.Count) { throw 'Windows did not report a display.' }
    $layouts=Read-Ini (Join-Path $bundle 'Layouts\QabatiyaHUD_Dual\Rainmeter.ini')
    Set-Option $layouts Rainmeter SkinPath ($skinRoot.TrimEnd('\')+'\')
    $display=Set-StackLayout $layouts $screens ([System.Windows.Forms.SystemInformation]::VirtualScreen) $source ([double]$newPrefs.Scale)
    if ($keepPositions) { $display=$priorDisplay }
    Set-Content -LiteralPath $displayFile -Value $display -Encoding Unicode
    Write-Ini $layoutIni $layouts
    $current=Read-Ini $activeIni
    if (!$current.Contains('Rainmeter')) { Set-Option $current Rainmeter SkinPath ($skinRoot.TrimEnd('\')+'\') }
    if ($keepPositions) {
        foreach ($name in $layouts.Keys) {
            if ($name -like 'QabatiyaHUD\*' -and !$current.Contains($name)) { $current[$name]=$layouts[$name] }
        }
    } else { Replace-HudSections $current $layouts }
    Write-Ini $activeIni $current
    if ($addStartup) {
        $shortcut=$wsh.CreateShortcut($link)
        $shortcut.TargetPath=$rainmeter
        $shortcut.WorkingDirectory=Split-Path -Parent $rainmeter
        $shortcut.Save()
    }

    Say 'Generating the HUD snapshot and launching Rainmeter…' 'جارٍ تجهيز بيانات الواجهة وتشغيل Rainmeter…'
    & $python -B (Join-Path $skin '@Resources\Scripts\update_hud.py')
    if ($LASTEXITCODE) { throw 'The initial HUD data refresh failed.' }
    if (!$NoLaunch) {
        Start-HudProcess
        Start-Sleep -Milliseconds 1200
        if (!(Get-Process Rainmeter -ErrorAction SilentlyContinue)) { throw 'Rainmeter did not remain running.' }
    }

    $baseline=@{}
    if ($existing) { foreach($entry in $existing.Files) { $baseline[$entry.Target]=$entry } }
    foreach ($entry in $snapshot) {
        if ($entry.Target -eq $ownership) { continue }
        if (!$baseline.ContainsKey($entry.Target)) { $baseline[$entry.Target]=$entry }
        if (Test-Path -LiteralPath $entry.Target -PathType Leaf) {
            $baseline[$entry.Target].Hash=(Get-FileHash -LiteralPath $entry.Target).Hash
        }
    }
    $result=@{Files=@($baseline.Values); Python=$python; WallpaperModule=$wallpaperModule;
        Wallpaper=$wallpaper; WallpaperState=$wallpaperState}
    if ($existing -and $existing.Wallpaper -and (Read-Record $existing.Wallpaper).supported) {
        $result.Wallpaper=$existing.Wallpaper
    }
    Write-Record $ownership $result
    Remove-Item -LiteralPath $pending
    $ok=$true
    Say 'QabatiyaHUD is installed.' 'اكتمل تثبيت QabatiyaHUD.'
} catch {
    $failure=$_
    if (Test-Path -LiteralPath $pending) {
        try { Undo-Pending (Read-Record $pending) }
        catch { Write-Warning "Recovery requires attention: $($_.Exception.Message)" }
    }
    Say 'Installation did not complete. See the log path below.' 'لم يكتمل التثبيت. راجع سجل التثبيت أدناه.'
    Write-Warning $failure.Exception.Message
} finally {
    Write-Host $log
    Stop-Transcript | Out-Null
    $lock.Dispose()
    $env:QABATIYAHUD_OFFLINE=$offlinePrior
}
if (!$ok) { exit 1 }
