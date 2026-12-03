#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('ar','en')][string]$Language,[switch]$CheckUi)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'maintenance.ps1')
. (Join-Path $PSScriptRoot 'app_common.ps1')
. (Join-Path $PSScriptRoot 'layout_runtime.ps1')
. (Join-Path $PSScriptRoot 'update_check.ps1')
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$installed=Read-Record $ownership
if (!$installed) { throw 'Run Restore-Windows.cmd before opening these settings.' }
$configFile=Join-Path $skin '@Resources\State\preferences.json'
function L($En,$Ar) { if($Language -eq 'ar'){$Ar}else{$En} }
$prefs=Get-AppPreferences
if (!$Language) { $Language=$prefs.Language }
$form=[Windows.Forms.Form]::new()
$form.Text=L 'QabatiyaHUD settings' 'إعدادات QabatiyaHUD'
$form.ClientSize=[Drawing.Size]::new(610,400)
$form.StartPosition='CenterScreen'
$form.AutoScaleMode='Font'
$form.FormBorderStyle='FixedDialog'
$form.MaximizeBox=$false
$form.Font=[Drawing.Font]::new('Segoe UI',10)
if ($Language -eq 'ar') { $form.RightToLeft='Yes'; $form.RightToLeftLayout=$true }
$tabs=[Windows.Forms.TabControl]::new()
$tabs.SetBounds(12,12,586,326)
$form.Controls.Add($tabs)
function Add-Tab($Name) {
    $page=[Windows.Forms.TabPage]::new($Name)
    $page.AutoScroll=$true
    $tabs.TabPages.Add($page)
    $page
}
function Row($Page,[int]$Y,$Title,[Windows.Forms.Control]$Field) {
    $label=[Windows.Forms.Label]::new()
    $label.Text=$Title; $label.SetBounds(12,$Y,230,27)
    $Field.SetBounds(250,$Y,293,27)
    $Page.Controls.Add($label); $Page.Controls.Add($Field)
}
function Combo($Options) {
    $field=[Windows.Forms.ComboBox]::new()
    $field.DropDownStyle='DropDownList'
    $field.Items.AddRange([object[]]$Options)
    $field
}
function Number([int]$Min,[int]$Max) {
    $field=[Windows.Forms.NumericUpDown]::new()
    $field.Minimum=$Min; $field.Maximum=$Max
    $field
}
function Button($Parent,$Name,$X,$Y,$Width,[scriptblock]$Action) {
    $button=[Windows.Forms.Button]::new()
    $button.Text=$Name; $button.SetBounds($X,$Y,$Width,32)
    $Parent.Controls.Add($button)
    $button.Tag=$Action
    $button.Add_Click({
        try { & $this.Tag }
        catch { [void][Windows.Forms.MessageBox]::Show($form,$_.Exception.Message,$form.Text) }
    })
    $button
}

$general=Add-Tab (L 'General' 'عام')
$locale=Combo @('English','العربية')
$methods=@(0,2,3,4,5,8,23)
$method=Combo @((L 'Automatic' 'تلقائي'),'ISNA','MWL','Umm al-Qura','Egypt','Gulf','Jordan')
$city=[Windows.Forms.TextBox]::new(); $city.MaxLength=100
$styleValues=@('glass','auto','light','dark')
$appearance=Combo @((L 'Original Liquid Glass' 'الزجاج الأصلي'),(L 'Follow Windows' 'حسب إعداد ويندوز'),
    (L 'Light' 'فاتح'),(L 'Dark' 'داكن'))
Row $general 18 (L 'Language (next launch)' 'اللغة عند الفتح التالي') $locale
Row $general 57 (L 'Prayer calculation' 'طريقة حساب الصلاة') $method
Row $general 96 (L 'New city (optional)' 'مدينة جديدة (اختياري)') $city
Row $general 135 (L 'Appearance' 'المظهر') $appearance
[void](Button $general (L 'Check for updates' 'التحقق من التحديثات') 12 190 233 {
    $form.UseWaitCursor=$true
    try { [void][Windows.Forms.MessageBox]::Show($form,(Get-HudUpdateMessage),$form.Text) }
    catch { throw (L 'GitHub could not be checked. Try again later.' 'تعذّر التحقق من GitHub. حاول لاحقاً.') }
    finally { $form.UseWaitCursor=$false }
})
[void](Button $general (L 'Open tray menu' 'فتح رمز شريط النظام') 250 190 240 { Open-HudTool 'tray_windows.ps1' })

$visual=Add-Tab (L 'Desktop' 'سطح المكتب')
$minutes=Number 2 1440
$rotate=[Windows.Forms.CheckBox]::new()
$rotate.Enabled=[bool]((Read-Record $installed.Wallpaper).supported)
$folder=[Windows.Forms.TextBox]::new()
$size=Number 50 140
$autoLayout=[Windows.Forms.CheckBox]::new()
Row $visual 18 (L 'Rotate wallpaper' 'تبديل الخلفية') $rotate
Row $visual 57 (L 'Wallpaper interval (minutes)' 'مدة تغيير الخلفية بالدقائق') $minutes
Row $visual 96 (L 'Wallpaper folder (blank = bundled)' 'مجلد الخلفيات، فارغ = الافتراضي') $folder
Row $visual 135 (L 'Widget size (%)' 'حجم الواجهات (%)') $size
Row $visual 174 (L 'Auto-arrange while tray is open' 'ترتيب تلقائي عند تشغيل رمز النظام') $autoLayout
[void](Button $visual (L 'Choose wallpaper folder' 'اختيار مجلد الخلفيات') 12 218 228 {
    $picker=[Windows.Forms.FolderBrowserDialog]::new()
    try { if ($picker.ShowDialog($form) -eq 'OK') { $folder.Text=$picker.SelectedPath } }
    finally { $picker.Dispose() }
})
[void](Button $visual (L 'Arrange now at this size' 'الترتيب الآن بهذا الحجم') 250 218 260 {
    Set-HudDesktopLayout ([double]$size.Value/100)
})
[void](Button $visual (L 'Open Rainmeter positioning' 'فتح مواضع Rainmeter') 12 252 260 {
    Invoke-HudBang '!Manage Skins "QabatiyaHUD\Monitor1\ClockWeather"'
})

$alerts=Add-Tab (L 'Reminders & power' 'التذكير والطاقة')
$notification=[Windows.Forms.CheckBox]::new()
$wave=[Windows.Forms.TextBox]::new()
$gaming=[Windows.Forms.CheckBox]::new()
$battery=[Windows.Forms.CheckBox]::new()
Row $alerts 18 (L 'Prayer notifications (tray open)' 'تنبيهات الصلاة مع تشغيل رمز النظام') $notification
Row $alerts 57 (L 'Adhan WAV (blank = silent)' 'صوت الأذان WAV، فارغ = صامت') $wave
Row $alerts 96 (L 'Gaming mode' 'وضع الألعاب') $gaming
Row $alerts 135 (L 'Save power on battery' 'توفير الطاقة على البطارية') $battery
[void](Button $alerts (L 'Choose Adhan audio' 'اختيار صوت الأذان') 12 185 235 {
    $picker=[Windows.Forms.OpenFileDialog]::new()
    $picker.Filter='WAV (*.wav)|*.wav'
    try { if ($picker.ShowDialog($form) -eq 'OK') { $wave.Text=$picker.FileName } }
    finally { $picker.Dispose() }
})

function Show-Fields($Value) {
    $locale.SelectedIndex=if($Value.Language -eq 'ar'){1}else{0}
    $method.SelectedIndex=[Array]::IndexOf($methods,[int]$Value.Method)
    $appearance.SelectedIndex=[Array]::IndexOf($styleValues,[string]$Value.Appearance)
    $minutes.Value=[int]($Value.WallpaperSeconds/60)
    $rotate.Checked=[bool]($rotate.Enabled -and $Value.WallpaperEnabled)
    $size.Value=[int]($Value.Scale*100)
    $folder.Text=$Value.WallpaperFolder; $autoLayout.Checked=$Value.AutoLayout
    $notification.Checked=$Value.PrayerNotifications; $wave.Text=$Value.AdhanWav
    $gaming.Checked=$Value.GamingMode; $battery.Checked=$Value.BatterySaving
}
function Get-Fields {
    @{
        Language=@('en','ar')[$locale.SelectedIndex];Method=$methods[$method.SelectedIndex]
        Appearance=$styleValues[$appearance.SelectedIndex];WallpaperSeconds=[int]$minutes.Value*60
        WallpaperEnabled=$rotate.Checked;Scale=[double]$size.Value/100
        WallpaperFolder=$folder.Text.Trim();AutoLayout=$autoLayout.Checked
        PrayerNotifications=$notification.Checked;AdhanWav=$wave.Text.Trim()
        GamingMode=$gaming.Checked;BatterySaving=$battery.Checked
    }
}
Show-Fields $prefs
$tools=Add-Tab (L 'Tools' 'الأدوات')
[void](Button $tools (L 'Import settings' 'استيراد الإعدادات') 12 18 245 {
    $picker=[Windows.Forms.OpenFileDialog]::new()
    $picker.Filter='QabatiyaHUD JSON (*.json)|*.json'
    try { if ($picker.ShowDialog($form) -eq 'OK') { Show-Fields (Get-AppPreferences -ImportPath $picker.FileName) } }
    finally { $picker.Dispose() }
})
[void](Button $tools (L 'Export saved settings' 'تصدير الإعدادات المحفوظة') 12 62 245 {
    $picker=[Windows.Forms.SaveFileDialog]::new()
    $picker.Filter='QabatiyaHUD JSON (*.json)|*.json'
    $picker.FileName='QabatiyaHUD-settings.json'
    try {
        if ($picker.ShowDialog($form) -eq 'OK') {
            Write-Record $picker.FileName @{Version=1;Preferences=(Get-AppPreferences)}
        }
    } finally { $picker.Dispose() }
})
[void](Button $tools (L 'Run diagnostics' 'تشغيل التشخيص') 12 106 245 { Open-HudTool 'diagnose_windows.ps1' })
$save=Button $form (L 'Save' 'حفظ') 463 352 134 {
    $fields=Get-Fields
    foreach ($key in 'WallpaperFolder','AdhanWav') {
        $value=$fields[$key]
        if ($value -and ((![IO.Path]::IsPathRooted($value)) -or $value -match '^[\\/]{2}')) {
            throw (L 'Select a local absolute folder or WAV path.' 'اختر مساراً محلياً كاملاً للمجلد أو ملف WAV.')
        }
    }
    if ($fields.WallpaperFolder -and !(Test-Path -LiteralPath $fields.WallpaperFolder -PathType Container)) {
        throw (L 'The wallpaper folder does not exist.' 'مجلد الخلفيات غير موجود.')
    }
    if ($fields.AdhanWav -and ([IO.Path]::GetExtension($fields.AdhanWav) -ne '.wav' -or
        !(Test-Path -LiteralPath $fields.AdhanWav -PathType Leaf))) {
        throw (L 'Choose an existing WAV file.' 'اختر ملف WAV موجوداً.')
    }
    Save-AppPreferences $fields
    if ($city.Text.Trim()) {
        $engine=Join-Path $skin '@Resources\Scripts\update_hud.py'
        & $installed.Python -B $engine ("--set-city="+$city.Text.Trim()) --show-errors
        if ($LASTEXITCODE) { return }
    }
    $form.Close()
}
$form.AcceptButton=$save
try {
    if ($CheckUi) {
        if ($tabs.TabCount -ne 4 -or (Get-Fields).Appearance -notin $styleValues -or $form.RightToLeftLayout -ne ($Language -eq 'ar')) {
            throw 'Settings construction failed.'
        }
        return
    }
    [void]$form.ShowDialog()
} finally { $form.Dispose() }
