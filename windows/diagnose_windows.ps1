#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('en','ar')][string]$Language,[switch]$Text)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'maintenance.ps1')
. (Join-Path $PSScriptRoot 'app_common.ps1')
if (!$Language) { $Language=if ((Get-UICulture).TwoLetterISOLanguageName -eq 'ar') {'ar'} else {'en'} }
function L($En,$Ar) { if ($Language -eq 'ar') {$Ar} else {$En} }
$result=[Collections.Generic.List[string]]::new()
$configFile=Join-Path $skin '@Resources\State\preferences.json'
try { $installed=Read-Record $ownership }
catch { $result.Add((L 'The ownership record is unreadable. Keep your recovery files and review the latest setup log.' 'يتعذّر قراءة سجل التثبيت. احتفظ بملفات الاسترداد وراجع آخر سجل للتثبيت.')) }
if (Test-Path -LiteralPath $pending) {
    $result.Add((L 'An interrupted setup is recorded. Run Restore-Windows.cmd to attempt recovery.' 'سُجّل تثبيت غير مكتمل. شغّل Restore-Windows.cmd لمحاولة الاسترداد.'))
}
if (!$installed) {
    $result.Add((L 'No managed installation was detected. Run Restore-Windows.cmd if you want to create one.' 'لم يُكتشف تثبيت مُدار. شغّل Restore-Windows.cmd لإنشائه.'))
} else {
    if (!(Test-Path -LiteralPath $installed.Python -PathType Leaf)) {
        $result.Add((L 'The saved Python executable is missing. Run Restore-Windows.cmd to locate or install Python.' 'ملف Python المسجّل مفقود. شغّل Restore-Windows.cmd للعثور عليه أو تثبيته.'))
    } else {
        try {
            $prefs=Get-AppPreferences -Strict
            if ($prefs.WallpaperFolder -and !(Test-Path -LiteralPath $prefs.WallpaperFolder -PathType Container)) {
                $result.Add((L 'The custom wallpaper folder is missing. Select an available folder in Settings.' 'مجلد الخلفيات المخصص مفقود. اختر مجلداً متوفراً في الإعدادات.'))
            }
            if ($prefs.AdhanWav -and !(Test-Path -LiteralPath $prefs.AdhanWav -PathType Leaf)) {
                $result.Add((L 'The selected Adhan audio is missing. Choose a local WAV file in Settings.' 'ملف صوت الأذان المحدد مفقود. اختر ملف WAV محلياً في الإعدادات.'))
            }
        } catch {
            $result.Add((L 'Preferences are missing or invalid. Review them in Settings and save a valid copy.' 'الإعدادات مفقودة أو غير صالحة. راجعها واحفظ نسخة صالحة.'))
        }
    }
    $frostPresent=(Test-Path -LiteralPath $plugin -PathType Leaf) -or
        (Test-Path -LiteralPath (Join-Path (Split-Path -Parent $rainmeter) 'Plugins\FrostBehind.dll') -PathType Leaf)
    if (!$frostPresent) {
        $result.Add((L 'FrostBehind is missing. Restore setup to recover glass blur.' 'إضافة FrostBehind مفقودة. أعد تشغيل التثبيت لاستعادة تأثير الزجاج.'))
    }
    $snapshot=Join-Path $skin '@Resources\State\live_data.inc'
    if (!(Test-Path -LiteralPath $snapshot -PathType Leaf)) {
        $result.Add((L 'No HUD snapshot is available. Check the Controller skin and setup log.' 'لا تتوفر بيانات الواجهة. تحقّق من واجهة Controller وسجل التثبيت.'))
    } elseif ((Get-Item -LiteralPath $snapshot).LastWriteTimeUtc -lt [datetime]::UtcNow.AddMinutes(-5)) {
        $result.Add((L 'HUD data is over five minutes old. Check that the Controller is loaded and Python can run.' 'بيانات الواجهة أقدم من خمس دقائق. تحقّق من تشغيل Controller وقدرة Python على العمل.'))
    }
    if (!(Get-Process Rainmeter -ErrorAction SilentlyContinue)) {
        $result.Add((L 'Rainmeter is stopped. Start it to display the HUD.' 'Rainmeter متوقّف. شغّله لعرض الواجهة.'))
    }
}
if (!$result.Count) { $result.Add((L 'No configuration issues were detected by these checks.' 'لم تكشف هذه الفحوص عن مشكلات في الإعدادات.')) }
$message=$result -join "`r`n`r`n"
if ($Text) { $message; return }
Add-Type -AssemblyName System.Windows.Forms
$opts=if($Language -eq 'ar') {[Windows.Forms.MessageBoxOptions]::RightAlign -bor [Windows.Forms.MessageBoxOptions]::RtlReading} else {0}
[void][Windows.Forms.MessageBox]::Show($message,(L 'QabatiyaHUD diagnostics' 'تشخيص QabatiyaHUD'),'OK','Information','Button1',$opts)
