. (Join-Path $PSScriptRoot 'display_layout.ps1')

function Get-HudScreens {
    @([Windows.Forms.Screen]::AllScreens | Sort-Object @{Expression={if($_.Primary){0}else{1}}},DeviceName)
}
function Get-DisplaySignature($Screens) {
    ($Screens | ForEach-Object { '{0}:{1}:{2}' -f $_.DeviceName,$_.Primary,$_.WorkingArea }) -join '|'
}
function Get-HudLayoutCommands($Layout,$Current) {
    foreach ($name in $Layout.Keys) {
        if ($name -notmatch '^QabatiyaHUD\\(Monitor[12]|CustomWidgets)\\') { continue }
        $position=@{}
        foreach ($line in $Layout[$name]) {
            if ($line -match '^(WindowX|WindowY|Active)=(.*)$') { $position[$Matches[1]]=$Matches[2] }
        }
        $active=$Current.Contains($name) -and @($Current[$name]) -match '^Active=[1-9]\d*$'
        if ($name -like 'QabatiyaHUD\Monitor2\*') {
            if ($active -and $position.Active -eq '0') { '[!DeactivateConfig "{0}"]' -f $name; continue }
            if (!$active -and $position.Active -eq '1') { '[!ActivateConfig "{0}" "{1}.ini"]' -f $name,($name.Split('\')[-1]); $active=$true }
        }
        if ($active -and $position.WindowX -and $position.WindowY) {
            '[!Refresh "{0}"][!SetWindowPosition "{1}" "{2}" "0" "0" "{0}"]' -f $name,$position.WindowX,$position.WindowY
        }
    }
}
function Set-HudDesktopLayout([double]$Scale) {
    $lock=Open-MaintenanceLock
    try {
        if (!(Read-Record $ownership)) { return }
        if (!(Get-Process Rainmeter -ErrorAction SilentlyContinue)) {
            throw (L 'Start Rainmeter before arranging widgets.' 'شغّل Rainmeter قبل ترتيب الواجهات.')
        }
        $layoutIni=Join-Path $layout 'Rainmeter.ini'
        $layoutOptions=Read-Ini $layoutIni
        if (!$layoutOptions.Count) { throw (L 'The managed layout is missing. Run Restore-Windows.cmd.' 'التخطيط مفقود. شغّل Restore-Windows.cmd.') }
        $screens=@(Get-HudScreens | ForEach-Object {$_.WorkingArea})
        $display=Set-StackLayout $layoutOptions $screens ([Windows.Forms.SystemInformation]::VirtualScreen) $skin $Scale
        $destination=Join-Path $skin '@Resources\Display.inc'
        Assert-RegularPath $destination
        $temporary=$destination+'.tmp'
        Set-Content -LiteralPath $temporary -Value $display -Encoding Unicode
        if ([IO.File]::Exists($destination)) { [IO.File]::Replace($temporary,$destination,$temporary+'.prior'); [IO.File]::Delete($temporary+'.prior') }
        else { [IO.File]::Move($temporary,$destination) }
        $commands=@(Get-HudLayoutCommands $layoutOptions (Read-Ini $activeIni))
        Write-Verbose ("Sending layout commands for {0} widget configurations." -f $commands.Count)
        if ($commands.Count) { Invoke-HudBang ($commands -join '') }
    } finally { $lock.Dispose() }
}
