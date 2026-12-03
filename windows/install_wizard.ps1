#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('ar','en')][string]$Language=$(if((Get-UICulture).TwoLetterISOLanguageName -eq 'ar'){'ar'}else{'en'}),[switch]$CheckUi)
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
function L($En,$Ar) { if ($languageBox.SelectedIndex -eq 1) {$Ar} else {$En} }
$form=[Windows.Forms.Form]::new()
$form.StartPosition='CenterScreen'
$form.ClientSize=[Drawing.Size]::new(560,296)
$form.FormBorderStyle='FixedDialog'
$form.MaximizeBox=$false
$form.Font=[Drawing.Font]::new('Segoe UI',10)
function Add-Control($Control,$X,$Y,$W,$H) {
    $Control.SetBounds($X,$Y,$W,$H)
    $form.Controls.Add($Control)
    $Control
}
$languageBox=Add-Control ([Windows.Forms.ComboBox]::new()) 20 16 155 28
$languageBox.DropDownStyle='DropDownList'
$languageBox.Items.AddRange(@('English','العربية'))
$description=Add-Control ([Windows.Forms.Label]::new()) 20 61 520 61
$startup=Add-Control ([Windows.Forms.CheckBox]::new()) 20 125 520 27
$startup.Checked=$true
$keep=Add-Control ([Windows.Forms.CheckBox]::new()) 20 156 520 27
$keep.Checked=$true
$offline=Add-Control ([Windows.Forms.CheckBox]::new()) 20 187 520 27
$status=Add-Control ([Windows.Forms.Label]::new()) 20 231 365 47
$install=Add-Control ([Windows.Forms.Button]::new()) 405 233 132 36
$progress=Add-Control ([Windows.Forms.ProgressBar]::new()) 20 215 520 9
$progress.Style='Marquee'
$progress.Visible=$false
$state=[pscustomobject]@{Process=$null}
function Update-Copy {
    $form.Text=L 'Install QabatiyaHUD' 'تثبيت QabatiyaHUD'
    $form.RightToLeft=if($languageBox.SelectedIndex -eq 1){'Yes'}else{'No'}
    $form.RightToLeftLayout=$languageBox.SelectedIndex -eq 1
    $description.Text=L 'Set up the Arabic Rainmeter HUD. The installer checks dependencies and saves recovery data before changing the HUD.' 'ثبّت واجهة Rainmeter العربية. يتحقق المثبّت من المتطلبات ويحفظ بيانات الاسترداد قبل تعديل الواجهة.'
    $startup.Text=L 'Start Rainmeter at sign-in if needed' 'تشغيل Rainmeter عند تسجيل الدخول عند الحاجة'
    $keep.Text=L 'Keep my current wallpaper' 'الاحتفاظ بخلفية سطح المكتب الحالية'
    $offline.Text=L 'Work offline with already-installed dependencies' 'العمل دون اتصال باستخدام المتطلبات المثبتة مسبقاً'
    $install.Text=L 'Install' 'تثبيت'
}
$languageBox.Add_SelectedIndexChanged({Update-Copy})
$languageBox.SelectedIndex=if($Language -eq 'ar'){1}else{0}
$form.Add_FormClosing({ if ($state.Process -and !$state.Process.HasExited) { $_.Cancel=$true } })
$timer=[Windows.Forms.Timer]::new()
$timer.Interval=450
$timer.Add_Tick({
    if (!$state.Process.HasExited) { return }
    $timer.Stop()
    $progress.Visible=$false
    if ($state.Process.ExitCode -eq 0) {
        $status.Text=L 'Installation finished.' 'اكتمل التثبيت.'
        $install.Text=L 'Close' 'إغلاق'
    } else {
        $status.Text=L 'Setup failed. Review the install log in %LOCALAPPDATA%\QabatiyaHUD.' 'تعذّر التثبيت. راجع سجل التثبيت في %LOCALAPPDATA%\QabatiyaHUD.'
        $install.Text=L 'Retry' 'إعادة المحاولة'
    }
    $install.Enabled=$true
})
$install.Add_Click({
    if ($state.Process -and $state.Process.ExitCode -eq 0) { $form.Close(); return }
    $locale=if($languageBox.SelectedIndex -eq 1){'ar'}else{'en'}
    $options=@('-NoProfile','-WindowStyle Hidden',('-File "{0}"' -f (Join-Path $PSScriptRoot 'restore_windows.ps1')),"-Language $locale")
    if (!$startup.Checked) { $options+='-NoStartup' }
    if ($keep.Checked) { $options+='-KeepWallpaper' }
    if ($offline.Checked) { $options+='-Offline' }
    try {
        $state.Process=Start-Process powershell.exe -ArgumentList $options -WindowStyle Hidden -PassThru
        $install.Enabled=$false
        $progress.Visible=$true
        $status.Text=L 'Installing. Windows may ask for administrator approval.' 'جارٍ التثبيت. قد يطلب ويندوز موافقة المسؤول.'
        $timer.Start()
    } catch { $status.Text=$_.Exception.Message }
})
try {
    if ($CheckUi) {
        if ($form.Controls.Count -ne 8 -or !$description.Text -or $form.RightToLeftLayout -ne ($Language -eq 'ar')) { throw 'Installation wizard construction failed.' }
        return
    }
    [void]$form.ShowDialog()
} finally {
    $timer.Dispose()
    if ($state.Process) { $state.Process.Dispose() }
    $form.Dispose()
}
