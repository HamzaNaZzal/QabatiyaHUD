#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('ar','en')][string]$Language)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'maintenance.ps1')
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$installed=Read-Record $ownership
if (!$installed) { throw 'Run Restore-Windows.cmd before opening these settings.' }
$configFile=Join-Path $skin '@Resources\State\preferences.json'
$prefs=Read-Record $configFile
if (!$Language) {
    $Language=if ($prefs.Language -in 'en','ar') {$prefs.Language} else {'en'}
}
function L([string]$En,[string]$Ar) { if($Language -eq 'ar'){$Ar}else{$En} }
. (Join-Path $PSScriptRoot 'update_check.ps1')
$form=[Windows.Forms.Form]::new()
$form.Text=L 'QabatiyaHUD settings' 'إعدادات QabatiyaHUD'
$form.ClientSize=[Drawing.Size]::new(500,322)
$form.StartPosition='CenterScreen'
$form.FormBorderStyle='FixedDialog'
$form.MaximizeBox=$false
$form.Font=[Drawing.Font]::new('Segoe UI',10)
if ($Language -eq 'ar') { $form.RightToLeft='Yes'; $form.RightToLeftLayout=$true }
function Row([int]$Y,[string]$Title,[Windows.Forms.Control]$Field){
    $label=[Windows.Forms.Label]::new()
    $label.Text=$Title; $label.Location=[Drawing.Point]::new(16,$Y); $label.Width=197
    $Field.Location=[Drawing.Point]::new(219,$Y); $Field.Width=259
    $form.Controls.Add($label); $form.Controls.Add($Field)
}
$locale=[Windows.Forms.ComboBox]::new()
$locale.DropDownStyle='DropDownList'
[void]$locale.Items.AddRange(@('English','العربية'))
$locale.SelectedIndex=if($Language -eq 'ar'){1}else{0}
Row 18 (L 'Language (next launch)' 'اللغة عند الفتح التالي') $locale
$method=[Windows.Forms.ComboBox]::new()
$method.DropDownStyle='DropDownList'
$methods=@(0,2,3,4,5,8,23)
[void]$method.Items.AddRange(@((L 'Automatic' 'تلقائي'),'ISNA','MWL','Umm al-Qura','Egypt','Gulf','Jordan'))
$method.SelectedIndex=[Math]::Max(0,[Array]::IndexOf($methods,[int]$prefs.Method))
Row 57 (L 'Prayer calculation' 'طريقة حساب الصلاة') $method
$minutes=[Windows.Forms.NumericUpDown]::new()
$minutes.Minimum=2; $minutes.Maximum=1440; $minutes.Value=[Math]::Min(1440,[Math]::Max(2,[int]$prefs.WallpaperSeconds/60))
Row 96 (L 'Wallpaper interval (minutes)' 'مدة تغيير الخلفية بالدقائق') $minutes
$rotate=[Windows.Forms.CheckBox]::new(); $rotate.Checked=[bool]$prefs.WallpaperEnabled
$rotate.Enabled=[bool]((Read-Record $installed.Wallpaper).supported)
Row 135 (L 'Rotate wallpaper' 'تبديل الخلفية') $rotate
$size=[Windows.Forms.NumericUpDown]::new()
$size.Minimum=50;$size.Maximum=140;$size.Value=[Math]::Min(140,[Math]::Max(50,[int]($prefs.Scale*100)))
Row 174 (L 'Size % (next restore)' 'الحجم عند التثبيت التالي') $size
$city=[Windows.Forms.TextBox]::new()
$city.MaxLength=100
Row 213 (L 'New city (optional)' 'مدينة جديدة (اختياري)') $city
$save=[Windows.Forms.Button]::new()
$save.Text=L 'Save' 'حفظ'
$save.Location=[Drawing.Point]::new(365,265); $save.Width=115
$form.Controls.Add($save); $form.AcceptButton=$save
$check=[Windows.Forms.Button]::new()
$check.Text=L 'Check for updates' 'التحقق من التحديثات'
$check.Location=[Drawing.Point]::new(16,265); $check.Width=190
$form.Controls.Add($check)
$check.Add_Click({
    $form.UseWaitCursor=$true
    try { [void][Windows.Forms.MessageBox]::Show((Get-HudUpdateMessage),$form.Text) }
    catch { [void][Windows.Forms.MessageBox]::Show((L 'GitHub could not be checked. Try again later.' 'تعذّر التحقق من GitHub. حاول لاحقاً.'),$form.Text) }
    finally { $form.UseWaitCursor=$false }
})
$save.Add_Click({
    try {
        $lock=Open-MaintenanceLock
        try {
            Write-Record $configFile @{
                Language=@('en','ar')[$locale.SelectedIndex];Method=$methods[$method.SelectedIndex];
                WallpaperSeconds=[int]$minutes.Value*60; WallpaperEnabled=$rotate.Checked;
                Scale=[double]$size.Value/100
            }
        } finally {$lock.Dispose()}
        if ($city.Text.Trim()) {
            $engine=Join-Path $skin '@Resources\Scripts\update_hud.py'
            & $installed.Python -B $engine --set-city $city.Text.Trim() --show-errors
            if ($LASTEXITCODE) { return }
        }
        $form.Close()
    } catch { [void][Windows.Forms.MessageBox]::Show($_.Exception.Message,$form.Text) }
})
[void]$form.ShowDialog()
