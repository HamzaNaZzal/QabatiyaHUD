# Shared installation, ownership and recovery operations.
$homeData = Join-Path $env:LOCALAPPDATA 'QabatiyaHUD'
$pending = Join-Path $homeData 'pending.json'
$ownership = Join-Path $homeData 'installation.json'
$personal = [Environment]::GetFolderPath('MyDocuments')
if (!$personal) { $personal = Join-Path $env:USERPROFILE 'Documents' }
$settings = Join-Path $env:APPDATA 'Rainmeter'
$activeIni = Join-Path $settings 'Rainmeter.ini'
$skinRoot = Join-Path $personal 'Rainmeter\Skins'
if (Test-Path -LiteralPath $activeIni -PathType Leaf) {
    $savedPath = [regex]::Match((Get-Content -LiteralPath $activeIni -Raw), '(?mi)^SkinPath=([^\r\n]+)')
    if ($savedPath.Success) {
        $expanded = [Environment]::ExpandEnvironmentVariables($savedPath.Groups[1].Value.Trim())
        if (![IO.Path]::IsPathRooted($expanded) -or $expanded.StartsWith('\\')) {
            throw 'The existing Rainmeter SkinPath must be a local absolute path.'
        }
        $skinRoot = [IO.Path]::GetFullPath($expanded)
    }
}
$skin = Join-Path $skinRoot 'QabatiyaHUD'
$layout = Join-Path $settings 'Layouts\QabatiyaHUD_Dual'
$plugin = Join-Path $settings 'Plugins\FrostBehind.dll'
$startup = [Environment]::GetFolderPath('Startup')
$link = Join-Path $startup 'QabatiyaHUD.lnk'
$guideRoot = Join-Path $personal 'QabatiyaHUD'
$skillRoot = Join-Path $env:USERPROFILE '.codex\skills\qabatiya-hud-widgets'
$guideFiles = @((Join-Path $guideRoot 'AGENTS.md'), (Join-Path $guideRoot 'QABATIYA_HUD_SKILL.md'),
    (Join-Path $guideRoot '.agents\skills\qabatiya-hud-widgets\SKILL.md'), (Join-Path $skillRoot 'SKILL.md'))
$rainmeter = Join-Path $env:ProgramFiles 'Rainmeter\Rainmeter.exe'
$process = Get-Process Rainmeter -ErrorAction SilentlyContinue | Select-Object -First 1
if ($process -and $process.Path) { $rainmeter = $process.Path }

function Say([string]$English,[string]$Arabic) {
    if ($Language -eq 'ar') { Write-Host $Arabic } else { Write-Host $English }
}
function Read-Record([string]$Path) {
    if (Test-Path -LiteralPath $Path -PathType Leaf) { Get-Content -LiteralPath $Path -Raw -Encoding UTF8 | ConvertFrom-Json }
}
function Write-Record([string]$Path,$Value) {
    $dir = Split-Path -Parent $Path
    [void](New-Item -ItemType Directory -Force -Path $dir)
    $temp = Join-Path $dir ([guid]::NewGuid().ToString('N')+'.tmp')
    $prior = $temp+'.previous'
    [IO.File]::WriteAllText($temp,($Value | ConvertTo-Json -Depth 9),[Text.UTF8Encoding]::new($false))
    try {
        if ([IO.File]::Exists($Path)) { [IO.File]::Replace($temp,$Path,$prior) }
        else { [IO.File]::Move($temp,$Path) }
    } finally {
        if ([IO.File]::Exists($temp)) { [IO.File]::Delete($temp) }
        if ([IO.File]::Exists($prior)) { [IO.File]::Delete($prior) }
    }
}
function Is-Managed([string]$Target) {
    $full=[IO.Path]::GetFullPath($Target)
    if ($full -in (@($activeIni,$plugin,$link,$ownership)+$guideFiles)) { return $true }
    foreach ($base in @($skin,$layout)) {
        if ($full.StartsWith($base.TrimEnd('\')+'\',[StringComparison]::OrdinalIgnoreCase)) { return $true }
    }
    return $false
}
function Assert-RegularPath([string]$Target) {
    if (!(Is-Managed $Target)) { throw "File outside the installation scope: $Target" }
    $cursor=[IO.Path]::GetFullPath($Target)
    while ($cursor) {
        $item=Get-Item -LiteralPath $cursor -Force -ErrorAction SilentlyContinue
        if ($item -and ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "A link or junction requires manual review: $cursor" }
        $parent=[IO.Path]::GetDirectoryName($cursor)
        if ($parent -eq $cursor) { break }
        $cursor=$parent
    }
}
function Take-Snapshot([string[]]$Paths,[string]$Folder) {
    [void](New-Item -ItemType Directory -Force -Path $Folder)
    $i=0
    foreach ($target in $Paths | Sort-Object -Unique) {
        Assert-RegularPath $target
        if (Test-Path -LiteralPath $target -PathType Container) { throw "A directory occupies the file destination: $target" }
        $original=Test-Path -LiteralPath $target -PathType Leaf
        $backup=$null
        if ($original) {
            $backup=Join-Path $Folder ('{0:D4}.bak' -f $i)
            Copy-Item -LiteralPath $target -Destination $backup
        }
        [pscustomobject]@{Target=$target; Backup=$backup; Hash=$null}
        $i++
    }
}
function Undo-File($Entry) {
    Assert-RegularPath $Entry.Target
    if ($Entry.Backup) {
        $backup=[IO.Path]::GetFullPath($Entry.Backup)
        $prefix=(Join-Path $homeData 'Recovery').TrimEnd('\')+'\'
        if (!$backup.StartsWith($prefix,[StringComparison]::OrdinalIgnoreCase) -or !(Test-Path -LiteralPath $backup -PathType Leaf)) {
            throw 'Recovery backup is missing or outside the recovery directory.'
        }
        [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Entry.Target))
        Copy-Item -LiteralPath $backup -Destination $Entry.Target -Force
    } elseif (Test-Path -LiteralPath $Entry.Target -PathType Leaf) {
        Remove-Item -LiteralPath $Entry.Target
    }
}
function Read-Ini([string]$Path) {
    $sections=[ordered]@{}
    if (!(Test-Path -LiteralPath $Path -PathType Leaf)) { return $sections }
    $current=$null
    foreach ($line in Get-Content -LiteralPath $Path) {
        if ($line -match '^\[([^\]]+)\]\s*$') {
            $current=$Matches[1]
            if (!$sections.Contains($current)) { $sections[$current]=[Collections.Generic.List[string]]::new() }
        } elseif ($null -ne $current) { $sections[$current].Add($line) }
    }
    return $sections
}
function Write-Ini([string]$Path,$Sections) {
    Assert-RegularPath $Path
    [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Path))
    $lines=foreach ($key in $Sections.Keys) { "[$key]"; $Sections[$key]; '' }
    Set-Content -LiteralPath $Path -Value $lines -Encoding Unicode
}
function Set-Option($Sections,[string]$Name,[string]$Key,[string]$Value) {
    if (!$Sections.Contains($Name)) { $Sections[$Name]=@() }
    $literal=[regex]::Escape($Key)
    $Sections[$Name]=@($Sections[$Name] | Where-Object { $_ -notmatch "^\s*$literal\s*=" })+@("$Key=$Value")
}
function Replace-HudSections($Destination,$Source) {
    foreach ($key in @($Destination.Keys)) {
        if ($key -eq 'QabatiyaHUD' -or $key -like 'QabatiyaHUD\*') { $Destination.Remove($key) }
    }
    foreach ($key in $Source.Keys) {
        if ($key -eq 'QabatiyaHUD' -or $key -like 'QabatiyaHUD\*') { $Destination[$key]=$Source[$key] }
    }
}
function Stop-HudProcess {
    $running=@(Get-Process Rainmeter -ErrorAction SilentlyContinue)
    if (!$running.Count) { return }
    if (!(Test-Path -LiteralPath $rainmeter -PathType Leaf)) { throw 'Rainmeter is running from an unknown location.' }
    Start-Process -FilePath $rainmeter -ArgumentList '!Quit' -WindowStyle Hidden -Wait
    foreach ($instance in $running) {
        if (!$instance.HasExited) { $instance | Wait-Process -Timeout 12 -ErrorAction Stop }
    }
    if (Get-Process Rainmeter -ErrorAction SilentlyContinue) { throw 'Rainmeter did not close. No configuration files can be replaced.' }
}
function Start-HudProcess {
    if (!(Get-Process Rainmeter -ErrorAction SilentlyContinue)) {
        Start-Process -FilePath $rainmeter -WindowStyle Hidden
    }
}
function Invoke-Wallpaper([string]$Python,[string]$Module,[string]$Action,[string]$File,[string]$State) {
    if ($State) { & $Python -B $Module $Action $File $State }
    else { & $Python -B $Module $Action $File }
    if ($LASTEXITCODE) { throw "Wallpaper $Action failed with exit code $LASTEXITCODE." }
}
function Undo-Pending($Record) {
    if (!$Record) { return }
    Stop-HudProcess
    $wallpaperFailure=$null
    if ($Record.WallpaperChanged) {
        try { Invoke-Wallpaper $Record.Python $Record.WallpaperModule 'restore-owned' $Record.Wallpaper $Record.WallpaperState }
        catch { $wallpaperFailure=$_ }
    }
    foreach ($entry in $Record.Files) { Undo-File $entry }
    if (!$wallpaperFailure) { Remove-Item -LiteralPath $pending }
    if ($Record.WasRunning -and (Test-Path -LiteralPath $rainmeter)) { Start-HudProcess }
    if ($wallpaperFailure) { throw $wallpaperFailure }
}
function Open-MaintenanceLock {
    [void](New-Item -ItemType Directory -Force -Path $homeData)
    try {
        return [IO.File]::Open((Join-Path $homeData 'maintenance.lock'),'OpenOrCreate','ReadWrite','None')
    } catch { throw 'Another QabatiyaHUD maintenance operation is active.' }
}
