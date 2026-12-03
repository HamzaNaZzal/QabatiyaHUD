#Requires -Version 5.1
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$bundle = Join-Path $PSScriptRoot 'RainmeterData'
$guideRoot = Join-Path $env:USERPROFILE 'Documents\QabatiyaHUD'
$skinRoot = Join-Path $env:USERPROFILE 'Documents\Rainmeter\Skins'
$skin = Join-Path $skinRoot 'QabatiyaHUD'
$settings = Join-Path $env:APPDATA 'Rainmeter'
$layout = Join-Path $settings 'Layouts\QabatiyaHUD_Dual'
$previous = Get-Process Rainmeter -ErrorAction SilentlyContinue | Select-Object -First 1
$rainmeter = Join-Path $env:ProgramFiles 'Rainmeter\Rainmeter.exe'
if ($previous -and $previous.Path) { $rainmeter = $previous.Path }

function Install-Tool([string]$Id, [string[]]$Options = @()) {
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw "WinGet is needed to install $Id. Install or update Windows App Installer first."
    }
    & winget.exe install --id $Id --exact --source winget --silent --disable-interactivity --accept-package-agreements --accept-source-agreements @Options
    if ($LASTEXITCODE -ne 0) { throw "WinGet failed for $Id with code $LASTEXITCODE." }
}

function Find-Python {
    $candidates = @(
        (Get-Command python.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source)
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe')
        (Join-Path $env:ProgramFiles 'Python312\python.exe')
    )
    foreach ($base in 'HKCU:\Software\Python\PythonCore','HKLM:\Software\Python\PythonCore') {
        foreach ($version in Get-ChildItem $base -ErrorAction SilentlyContinue) {
            $setting = Get-ItemProperty -LiteralPath (Join-Path $version.PSPath 'InstallPath') -ErrorAction SilentlyContinue
            if ($setting.ExecutablePath) { $candidates += $setting.ExecutablePath }
        }
    }
    foreach ($candidate in ($candidates | Where-Object { $_ -and $_ -notlike '*\Microsoft\WindowsApps\*' } | Select-Object -Unique)) {
        if (!(Test-Path -LiteralPath $candidate -PathType Leaf)) { continue }
        $real = & $candidate -B -c 'import sys, zoneinfo; assert sys.version_info >= (3, 9); print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $real -and (Test-Path -LiteralPath $real -PathType Leaf)) { return $real }
    }
}

function Set-SkinPath([string]$File) {
    $contents = Get-Content -LiteralPath $File -Raw
    $contents = [regex]::Replace($contents, '(?m)^SkinPath=[^\r\n]*', { "SkinPath=$skinRoot\" })
    Set-Content -LiteralPath $File -Value $contents.TrimEnd() -Encoding Unicode
}

function Restore-SkillFile([string]$Name, [string]$Destination) {
    $source = Join-Path (Join-Path $repo 'skill') $Name
    [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Destination))
    $text = Get-Content -LiteralPath $source -Raw -Encoding UTF8
    $personalized = $text.Replace('%USERPROFILE%', $env:USERPROFILE)
    if ($text -eq $personalized) { Copy-Item -LiteralPath $source -Destination $Destination -Force }
    else { Set-Content -LiteralPath $Destination -Encoding UTF8 -Value $personalized.TrimEnd() }
}

function Limit-SingleDisplay([string]$Source, [int]$Left, [int]$Top,
                             [int]$Right, [int]$Bottom, [double[]]$Scale, [double]$CustomScale) {
    $sectionPattern = '(?ms)^\[([^\]\r\n]+)\]\r?\n.*?(?=^\[|\z)'
    [regex]::Replace($Source, $sectionPattern, {
        param($match)
        $config = $match.Groups[1].Value
        $section = $match.Value
        $x = [regex]::Match($section,'(?m)^WindowX=(-?\d+)(?:@\d+)?(?=\r?$)')
        $y = [regex]::Match($section,'(?m)^WindowY=(-?\d+)(?:@\d+)?(?=\r?$)')
        if (!$x.Success -or !$y.Success) { return $section }
        $width = 1
        $height = 1
        $folder = Join-Path $skinRoot $config
        if (Test-Path -LiteralPath $folder -PathType Container) {
            $variant = Get-ChildItem -LiteralPath $folder -Filter '*.ini' -File | Sort-Object Name | Select-Object -First 1
            if ($variant) {
                $options = Get-Content -LiteralPath $variant.FullName -Raw
                $factor = if ($config -like '*\Monitor2\*') { $Scale[1] } elseif ($config -like '*\CustomWidgets\*') { $CustomScale } else { $Scale[0] }
                $w = [regex]::Match($options,'(?m)^SkinWidth=\((\d+)\*#Scale#\)')
                $h = [regex]::Match($options,'(?m)^SkinHeight=\((\d+)\*#Scale#\)')
                if ($w.Success) { $width = [int][math]::Floor([int]$w.Groups[1].Value * $factor) }
                if ($h.Success) { $height = [int][math]::Floor([int]$h.Groups[1].Value * $factor) }
            }
        }
        $newX = [math]::Max($Left, [math]::Min([int]$x.Groups[1].Value, $Right - $width))
        $newY = [math]::Max($Top, [math]::Min([int]$y.Groups[1].Value, $Bottom - $height))
        return $section.Replace($x.Value, "WindowX=$newX@0").Replace($y.Value, "WindowY=$newY@0")
    })
}

function Expand-RestoredPaths([string]$File) {
    $content = Get-Content -LiteralPath $File -Raw
    if ($content -and $content.Contains('%USERPROFILE%')) {
        Set-Content -LiteralPath $File -Value $content.Replace('%USERPROFILE%', $env:USERPROFILE).TrimEnd() -Encoding Unicode
    }
}

function Restore-MonitorPositions {
    Add-Type -AssemblyName System.Windows.Forms
    $singleMonitor = [System.Windows.Forms.Screen]::AllScreens.Count -eq 1
    $screens = @([System.Windows.Forms.Screen]::AllScreens | Sort-Object { if ($_.Primary) { 0 } else { 1 } }, DeviceName)
    if (!$screens.Count) { throw 'Windows did not report a display.' }
    $prior = Get-Content -LiteralPath (Join-Path $bundle 'display-layout.json') -Raw | ConvertFrom-Json
    $virtual = [Windows.Forms.SystemInformation]::VirtualScreen
    $scale = @()
    foreach ($i in 0,1) {
        if ($i -ge $screens.Count) { $scale += 1; continue }
        $area = $screens[$i].WorkingArea
        $scale += [math]::Round([math]::Min(1.15,[math]::Min([math]::Sqrt($area.Width/1920.0),[math]::Min($area.Width/1250.0,$area.Height/880.0))),3)
    }
    $display = Join-Path $skin '@Resources\Display.inc'
    $customScale = $scale[0]
    $sameGeometry = $screens.Count -eq $prior.Monitors.Count -and
        $virtual.Left -eq $prior.Left -and $virtual.Top -eq $prior.Top
    if ($sameGeometry) {
        for ($index=0; $index -lt $screens.Count; $index++) {
            $now = $screens[$index].WorkingArea
            $old = $prior.Monitors[$index]
            if ($now.X -ne $old.X -or $now.Y -ne $old.Y -or $now.Width -ne $old.Width -or $now.Height -ne $old.Height) {
                $sameGeometry = $false
                break
            }
        }
    }
    if ($sameGeometry) {
        $saved = Get-Content -LiteralPath $display -Raw
        $clockwork = [Globalization.CultureInfo]::InvariantCulture
        for ($index=0; $index -lt 2; $index++) {
            $slot = $index+1
            $pick = [regex]::Match($saved,"(?m)^Monitor${slot}Scale=([0-9.]+)")
            if ($pick.Success) { $scale[$index] = [double]::Parse($pick.Groups[1].Value, $clockwork) }
        }
        $pick = [regex]::Match($saved,'(?m)^CustomScale=([0-9.]+)')
        if ($pick.Success) { $customScale = [double]::Parse($pick.Groups[1].Value, $clockwork) }
    }
    $culture = [Globalization.CultureInfo]::InvariantCulture
    Set-Content -LiteralPath $display -Encoding Unicode -Value @(
        '[Variables]', ('CustomScale=' + $customScale.ToString($culture)),
        ('Monitor1Scale=' + $scale[0].ToString($culture)), ('Monitor2Scale=' + $scale[1].ToString($culture)),
        ('Monitor1PeriodPoint=' + (16 * $scale[0]).ToString($culture)),
        ('Monitor2PeriodPoint=' + (16 * $scale[1]).ToString($culture))
    )
    foreach ($config in @((Join-Path $settings 'Rainmeter.ini'), (Join-Path $layout 'Rainmeter.ini'))) {
        $source = Get-Content -LiteralPath $config -Raw
        $pattern = '(?m)^\[QabatiyaHUD\\(Monitor[12]\\[^]\r\n]+|CustomWidgets\\[^]\r\n]+)\]\r?\n[^\[]*'
        $source = [regex]::Replace($source, $pattern, {
            param($match)
            $name = $match.Groups[1].Value
            $slot = if ($name -like 'Monitor2\*') { 1 } else { 0 }
            $section = $match.Value
            if ($slot -ge $screens.Count) { return ($section -replace '(?m)^Active=1(?=\r?$)','Active=0') }
            if ($slot -ge $prior.Monitors.Count) { return $section }
            $old = $prior.Monitors[$slot]
            $new = $screens[$slot].WorkingArea
            $x = [regex]::Match($section,'(?m)^WindowX=(-?\d+)@0(?=\r?$)')
            $y = [regex]::Match($section,'(?m)^WindowY=(-?\d+)@0(?=\r?$)')
            if (!$x.Success -or !$y.Success) { return $section }
            if ($new.X -eq $old.X -and $new.Y -eq $old.Y -and
                $new.Width -eq $old.Width -and $new.Height -eq $old.Height -and
                $virtual.Left -eq $prior.Left -and $virtual.Top -eq $prior.Top) { return $section }
            $newX = [int][math]::Round($new.Left - $virtual.Left +
                (([int]$x.Groups[1].Value + $prior.Left - $old.X) * $new.Width / $old.Width))
            $newY = [int][math]::Round($new.Top - $virtual.Top +
                (([int]$y.Groups[1].Value + $prior.Top - $old.Y) * $new.Height / $old.Height))
            $ini = Get-ChildItem -LiteralPath (Join-Path $skin $name) -Filter '*.ini' -File | Select-Object -First 1
            if ($ini) {
                $sizing = Get-Content $ini.FullName -Raw
                $w = [regex]::Match($sizing,'(?m)^SkinWidth=\((\d+)\*#Scale#\)')
                $h = [regex]::Match($sizing,'(?m)^SkinHeight=\((\d+)\*#Scale#\)')
                if ($w.Success -and $h.Success) {
                    $localX = if ($name -like '*\TopPill') {
                        ($new.Width - [int]$w.Groups[1].Value * $scale[$slot]) / 2
                    } else {
                        $newX - ($new.Left - $virtual.Left)
                    }
                    $newX = $new.Left - $virtual.Left + [int][math]::Max(0, [math]::Min($localX,$new.Width-[int]$w.Groups[1].Value*$scale[$slot]))
                    $newY = [math]::Max($new.Top-$virtual.Top,[math]::Min($newY,$new.Bottom-$virtual.Top-[int]$h.Groups[1].Value*$scale[$slot]))
                }
            }
            $section.Replace($x.Value, "WindowX=$newX@0").Replace($y.Value, "WindowY=$([int]$newY)@0")
        })
        if ($singleMonitor) {
            $area = $screens[0].WorkingArea
            $source = Limit-SingleDisplay $source ($area.Left - $virtual.Left) ($area.Top - $virtual.Top) ($area.Right - $virtual.Left) ($area.Bottom - $virtual.Top) $scale $customScale
        }
        Set-Content -LiteralPath $config -Value $source.TrimEnd() -Encoding Unicode
    }
}

$python = Find-Python
if (!$python) {
    Install-Tool 'Python.Python.3.12' @('--scope','user')
    $python = Find-Python
    if (!$python) { throw 'Python 3.9 or later could not be located after installation.' }
}
if (!(Test-Path -LiteralPath $rainmeter -PathType Leaf)) {
    Install-Tool 'Rainmeter.Rainmeter' @('--architecture','x64')
    if (!(Test-Path -LiteralPath $rainmeter -PathType Leaf)) { throw 'Rainmeter.exe could not be found after installation.' }
}
$exeBytes = [IO.File]::ReadAllBytes($rainmeter)
$machine = [BitConverter]::ToUInt16($exeBytes, [BitConverter]::ToInt32($exeBytes,60)+4)
if ($machine -ne 0x8664) { throw 'QabatiyaHUD requires x64 Rainmeter for FrostBehind.' }

$wallpaperFolder = Join-Path $env:USERPROFILE 'Pictures\QabatiyaHUD-Wallpapers'
& $python -B (Join-Path $repo 'wallpapers\fetch_wallpapers.py') --output $wallpaperFolder
if ($LASTEXITCODE -ne 0) { throw 'Wallpaper downloads did not complete. Rerun to resume.' }

[void](New-Item -ItemType Directory -Force -Path $skin,$settings,$layout,(Join-Path $settings 'Plugins'))
$running = @(Get-Process Rainmeter -ErrorAction SilentlyContinue)
if ($running.Count) {
    Start-Process -FilePath $rainmeter -ArgumentList '!Quit' -WindowStyle Hidden -Wait
    foreach ($process in $running) { if (!$process.HasExited) { $process | Wait-Process -Timeout 10 } }
}
$activeIni = Join-Path $settings 'Rainmeter.ini'
$backup = Join-Path $settings 'Rainmeter.pre-QabatiyaHUD-restore.ini'
if ((Test-Path -LiteralPath $activeIni) -and !(Test-Path -LiteralPath $backup)) {
    Copy-Item -LiteralPath $activeIni -Destination $backup
}
Get-ChildItem -LiteralPath (Join-Path $PSScriptRoot 'Skins\QabatiyaHUD') -Force |
    Copy-Item -Destination $skin -Recurse -Force
$plugin = Join-Path $settings 'Plugins\FrostBehind.dll'
Copy-Item -LiteralPath (Join-Path $bundle 'Plugins\FrostBehind.dll') -Destination $plugin -Force
Unblock-File -LiteralPath $plugin
Get-ChildItem -LiteralPath (Join-Path $bundle 'Layouts\QabatiyaHUD_Dual') -Force |
    Copy-Item -Destination $layout -Recurse -Force
Copy-Item -LiteralPath (Join-Path $bundle 'Rainmeter.ini') -Destination $activeIni -Force
Expand-RestoredPaths $activeIni
Expand-RestoredPaths (Join-Path $layout 'Rainmeter.ini')
Get-ChildItem -LiteralPath $skin -Recurse -File | Where-Object { $_.Extension -in '.ini','.inc' } |
    ForEach-Object { Expand-RestoredPaths $_.FullName }
Set-SkinPath $activeIni
Set-SkinPath (Join-Path $layout 'Rainmeter.ini')
Restore-MonitorPositions
Set-Content -LiteralPath (Join-Path $skin '@Resources\Runtime.inc') -Encoding Unicode -Value @('[Variables]',"PythonExe=$python")

Restore-SkillFile 'AGENTS.md' (Join-Path $guideRoot 'AGENTS.md')
Restore-SkillFile 'QABATIYA_HUD_SKILL.md' (Join-Path $guideRoot 'QABATIYA_HUD_SKILL.md')
Restore-SkillFile 'SKILL.md' (Join-Path $guideRoot '.agents\skills\qabatiya-hud-widgets\SKILL.md')
Restore-SkillFile 'SKILL.md' (Join-Path $env:USERPROFILE '.codex\skills\qabatiya-hud-widgets\SKILL.md')

Set-ItemProperty -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize' -Name EnableTransparency -Value 1
& $python -B (Join-Path $skin '@Resources\Scripts\update_hud.py')
if ($LASTEXITCODE -ne 0) { throw 'The HUD updater failed.' }

$link = Join-Path ([Environment]::GetFolderPath('Startup')) 'Rainmeter.lnk'
$shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
$shortcut.TargetPath = $rainmeter
$shortcut.WorkingDirectory = Split-Path -Parent $rainmeter
$shortcut.Save()
$startupApproved = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\StartupFolder'
if (Test-Path -LiteralPath $startupApproved) {
    $entry = (Get-ItemProperty -LiteralPath $startupApproved -Name 'Rainmeter.lnk' -ErrorAction SilentlyContinue).'Rainmeter.lnk'
    if ($entry -and $entry[0] -ne 2) {
        $enabled = [byte[]]::new(12)
        $enabled[0] = 2
        Set-ItemProperty -LiteralPath $startupApproved -Name 'Rainmeter.lnk' -Value $enabled
    }
}
$started = Start-Process -FilePath $rainmeter -WindowStyle Hidden -PassThru
$null = $started.WaitForInputIdle(8000)
Start-Process -FilePath $rainmeter -ArgumentList '!LoadLayout "QabatiyaHUD_Dual"' -WindowStyle Hidden -Wait
Write-Host 'QabatiyaHUD restored. Rainmeter will start with Windows.'
