#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('en','ar')][string]$Language=$(if ((Get-UICulture).TwoLetterISOLanguageName -eq 'ar') {'ar'} else {'en'}))
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'maintenance.ps1')
$lock=Open-MaintenanceLock
$log=Join-Path $homeData ('uninstall-'+[guid]::NewGuid().ToString('N')+'.log')
Start-Transcript -Path $log | Out-Null
try {
    if (Test-Path -LiteralPath $pending) { Undo-Pending (Read-Record $pending) }
    $record=Read-Record $ownership
    if (!$record) {
        Say 'No managed QabatiyaHUD installation was found.' 'لم يُعثر على تثبيت مُدار للواجهة.'
        return
    }
    foreach($entry in $record.Files) { Assert-RegularPath $entry.Target }
    Say 'Unloading the HUD and restoring backed-up settings…' 'جارٍ إيقاف الواجهة واستعادة الإعدادات المحفوظة…'
    $wasRunning=[bool](Get-Process Rainmeter -ErrorAction SilentlyContinue)
    Stop-HudProcess
    try {
        if ($record.Wallpaper) {
            try { Invoke-Wallpaper $record.Python $record.WallpaperModule restore-owned $record.Wallpaper $record.WallpaperState }
            catch {
                Say 'Wallpaper recovery failed. Fix the issue in the log and retry uninstall.' 'تعذّرت استعادة الخلفية. عالج المشكلة المذكورة في السجل ثم أعد محاولة الإزالة.'
                throw
            }
        }
        $retained=@()
        foreach($entry in $record.Files) {
            Assert-RegularPath $entry.Target
            if ($entry.Target -eq $activeIni) {
                $active=Read-Ini $activeIni
                $original=[ordered]@{}
                if ($entry.Backup) { $original=Read-Ini $entry.Backup }
                Replace-HudSections $active $original
                Write-Ini $activeIni $active
                continue
            }
            if ((Test-Path -LiteralPath $entry.Target -PathType Leaf) -and
                (!$entry.Hash -or (Get-FileHash -LiteralPath $entry.Target).Hash -ne $entry.Hash)) {
                $retained+=$entry
                continue
            }
            # Keep downloaded images and caches. A newly installed shared plugin may now be used by other skins.
            if ($entry.Target -eq $plugin -and !$entry.Backup) { continue }
            Undo-File $entry
        }
        if ($retained.Count) {
            $record.Files=$retained
            Write-Record $ownership $record
            Say 'Changed files were kept. The uninstall log lists their paths.' 'تم الاحتفاظ بالملفات المعدّلة وتسجيل مساراتها في سجل الإزالة.'
            $retained | ForEach-Object { Write-Host $_.Target }
        } else { Remove-Item -LiteralPath $ownership }
    } finally { if ($wasRunning) { Start-HudProcess } }
    Say 'QabatiyaHUD is unloaded. Shared dependencies and user data were kept.' 'تم إيقاف الواجهة مع الاحتفاظ بالمتطلبات المشتركة وبيانات المستخدم.'
} finally {
    Write-Host $log
    Stop-Transcript | Out-Null
    $lock.Dispose()
}
