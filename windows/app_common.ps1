function Get-AppPreferences([switch]$Strict,[string]$ImportPath) {
    $script=Join-Path $skin '@Resources\Scripts\preferences.py'
    $state=Join-Path $skin '@Resources'
    if ($ImportPath) { $result=& $installed.Python -B $script --import-file $ImportPath }
    elseif ($Strict) { $result=& $installed.Python -B $script --validate $configFile }
    else { $result=& $installed.Python -B $script --read $state }
    if ($LASTEXITCODE) { throw (L 'The settings file could not be read or validated.' 'تعذّرت قراءة ملف الإعدادات أو التحقق منه.') }
    $result | ConvertFrom-Json
}
function Save-AppPreferences($Value) {
    $lock=Open-MaintenanceLock
    try {
        if (!(Read-Record $ownership)) { throw (L 'The HUD was removed.' 'أزيلت الواجهة.') }
        Assert-RegularPath $configFile
        if (!(Read-Record $installed.Wallpaper).supported) { $Value.WallpaperEnabled=$false }
        Write-Record $configFile $Value
    } finally { $lock.Dispose() }
}
function Invoke-HudBang([string]$Command) {
    if (!(Get-Process Rainmeter -ErrorAction SilentlyContinue)) {
        throw (L 'Start Rainmeter before using this control.' 'شغّل Rainmeter قبل استخدام هذا الخيار.')
    }
    # Rainmeter parses the raw command line, including brackets and embedded quotes.
    Start-Process -FilePath $rainmeter -ArgumentList $Command -WindowStyle Hidden
}
function Get-HudTool([string]$Name) {
    $installedTool=Join-Path (Join-Path $skin '@Resources\Tools') $Name
    if (Test-Path -LiteralPath $installedTool -PathType Leaf) { $installedTool }
    else { Join-Path $PSScriptRoot $Name }
}
function Open-HudTool([string]$Name) {
    $path=Get-HudTool $Name
    Start-Process powershell.exe -ArgumentList ('-NoProfile -WindowStyle Hidden -File "{0}" -Language {1}' -f $path,$Language) -WindowStyle Hidden
}
