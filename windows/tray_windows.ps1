#Requires -Version 5.1
[CmdletBinding()]
param([ValidateSet('en','ar')][string]$Language,[switch]$CheckUi)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'maintenance.ps1')
. (Join-Path $PSScriptRoot 'app_common.ps1')
. (Join-Path $PSScriptRoot 'layout_runtime.ps1')
Add-Type -AssemblyName System.Windows.Forms,System.Drawing
$installed=Read-Record $ownership
if (!$installed -and !$CheckUi) { throw 'Install QabatiyaHUD before opening the tray.' }
$configFile=Join-Path $skin '@Resources\State\preferences.json'
$starting=Read-Record $configFile
if (!$Language) { $Language=if ($starting.Language -eq 'ar') {'ar'} else {'en'} }
function L($En,$Ar) { if ($Language -eq 'ar') {$Ar} else {$En} }
function Add-TrayItem($English,$Arabic,[scriptblock]$Action) {
    $item=$menu.Items.Add((L $English $Arabic))
    $item.Add_Click({
        try { & $this.Tag }
        catch { $tray.ShowBalloonTip(4500,'QabatiyaHUD',$_.Exception.Message,'Warning') }
    })
    $item.Tag=$Action
}
$mutex=[Threading.Mutex]::new($false,'Local\QabatiyaHUD.Tray')
$locked=$false
try {
    try { $locked=$mutex.WaitOne(0) } catch [Threading.AbandonedMutexException] { $locked=$true }
    if (!$locked) { return }
    $context=[Windows.Forms.ApplicationContext]::new()
    $menu=[Windows.Forms.ContextMenuStrip]::new()
    if ($Language -eq 'ar') { $menu.RightToLeft='Yes' }
    $tray=[Windows.Forms.NotifyIcon]::new()
    $tray.Icon=[Drawing.SystemIcons]::Information
    $tray.Text='QabatiyaHUD'
    $tray.ContextMenuStrip=$menu
    Add-TrayItem 'Settings' 'الإعدادات' { Open-HudTool 'settings_windows.ps1' }
    Add-TrayItem 'Window positioning' 'مواضع الواجهات' { Invoke-HudBang '!Manage Skins "QabatiyaHUD\Monitor1\ClockWeather"' }
    Add-TrayItem 'Arrange widgets now' 'ترتيب الواجهات الآن' {
        Set-HudDesktopLayout ([double](Get-AppPreferences).Scale)
    }
    Add-TrayItem 'Next wallpaper' 'الخلفية التالية' {
        Invoke-HudBang '!CommandMeasure NextWallpaper Run "QabatiyaHUD\Controller"'
    }
    Add-TrayItem 'Toggle gaming mode' 'تبديل وضع الألعاب' {
        $prefs=Get-AppPreferences
        $prefs.GamingMode=!$prefs.GamingMode
        Save-AppPreferences $prefs
        $message=if($prefs.GamingMode){L 'Gaming mode enabled.' 'تم تشغيل وضع الألعاب.'}
            else {L 'Gaming mode disabled.' 'تم إيقاف وضع الألعاب.'}
        $tray.ShowBalloonTip(3000,'QabatiyaHUD',$message,'Info')
    }
    Add-TrayItem 'Diagnostics' 'التشخيص' { Open-HudTool 'diagnose_windows.ps1' }
    Add-TrayItem 'Exit tray' 'إغلاق رمز شريط النظام' { $context.ExitThread() }
    if ($CheckUi) { if ($menu.Items.Count -ne 7) { throw 'Tray menu construction failed.' }; return }

    $watch=[pscustomobject]@{Signature=''; AutoEnabled=$false; RetryAfter=[datetime]::MinValue}
    $alert=Join-Path $skin '@Resources\State\prayer-alert.json'
    $notified=Join-Path $skin '@Resources\State\prayer-notified.json'
    $timer=[Windows.Forms.Timer]::new()
    $timer.Interval=6000
    $timer.Add_Tick({
        try {
            if (!(Test-Path -LiteralPath $ownership -PathType Leaf)) { $context.ExitThread(); return }
            $prefs=Read-Record $configFile
            if ($prefs.AutoLayout) {
                $signature=Get-DisplaySignature @(Get-HudScreens)
                if ((!$watch.AutoEnabled -or $signature -ne $watch.Signature) -and [datetime]::UtcNow -ge $watch.RetryAfter) {
                    $watch.RetryAfter=[datetime]::UtcNow.AddSeconds(60)
                    Set-HudDesktopLayout ([double]$prefs.Scale)
                    $watch.Signature=$signature
                    $watch.AutoEnabled=$true
                }
            } else { $watch.AutoEnabled=$false }
            if ($prefs.PrayerNotifications) {
                $event=Read-Record $alert
                if ($event.id -and $event.id -ne (Read-Record $notified).id) {
                    $age=[DateTimeOffset]::UtcNow.ToUnixTimeSeconds()-[long]$event.epoch
                    if ($age -ge 0 -and $age -le 90) {
                        Write-Record $notified @{id=$event.id}
                        $tray.ShowBalloonTip(6500,(L 'Prayer reminder' 'تذكير الصلاة'),
                            (L ("Adhan for "+$event.en) ("أذان "+$event.ar)),'Info')
                    }
                }
            }
        } catch { Write-Verbose $_.Exception.Message }
    })
    $tray.Visible=$true
    $timer.Start()
    [Windows.Forms.Application]::Run($context)
} finally {
    if ($timer) { $timer.Dispose() }
    if ($tray) { $tray.Visible=$false; $tray.Dispose() }
    if ($menu) { $menu.Dispose() }
    if ($context) { $context.Dispose() }
    if ($locked) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
