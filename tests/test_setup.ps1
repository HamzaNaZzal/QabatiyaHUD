$ErrorActionPreference='Stop'
$temp=Join-Path ([IO.Path]::GetTempPath()) ('Qabatiya-fixture-'+[guid]::NewGuid())
$oldApp=$env:APPDATA
$oldLocal=$env:LOCALAPPDATA
try {
    $env:APPDATA=Join-Path $temp 'App data'
    $env:LOCALAPPDATA=Join-Path $temp 'Local data'
    $here=Split-Path -Parent $PSScriptRoot
    . (Join-Path $here 'windows\maintenance.ps1')
    . (Join-Path $here 'windows\display_layout.ps1')
    . (Join-Path $here 'windows\update_check.ps1')
    $releases=@(@{tag_name='v1.0.0-beta.2';prerelease=$true},@{tag_name='v1.0.0';draft=$true},@{tag_name='v0.9.0'})
    if ((Find-NewerHudRelease 'v1.0.0-beta' $releases) -ne 'v1.0.0-beta.2' -or
        (Find-NewerHudRelease 'v0.8.0' $releases) -ne 'v0.9.0' -or
        (Find-NewerHudRelease 'v0.9.0' $releases)) { throw 'Update channel selection failed.' }
    $skinRoot=Join-Path $temp ('skins '+[char]0x0639)
    $skin=Join-Path $skinRoot 'QabatiyaHUD'
    $expected=Join-Path $skin 'owned.ini'
    $unrelated=Join-Path $skin 'user.ini'
    [void](New-Item -ItemType Directory -Force $skin)
    Set-Content -LiteralPath $expected 'before'
    Set-Content -LiteralPath $unrelated 'user'
    $snapshot=@(Take-Snapshot @($expected) (Join-Path $homeData 'Recovery\test'))
    Set-Content -LiteralPath $expected 'changed'
    Undo-File $snapshot[0]
    if ((Get-Content $expected) -ne 'before' -or (Get-Content $unrelated) -ne 'user') { throw 'Recovery failed.' }
    $reject=$false
    try { Assert-RegularPath (Join-Path $temp 'foreign.txt') } catch { $reject=$true }
    if (!$reject) { throw 'Outside path was accepted.' }
    Write-Record $pending @{State='first'}
    Write-Record $pending @{State='second'}
    if ((Read-Record $pending).State -ne 'second') { throw 'Atomic journal replacement failed.' }

    $bundle=Join-Path $here 'windows\RainmeterData\Layouts\QabatiyaHUD_Dual\Rainmeter.ini'
    $pack=Join-Path $here 'windows\Skins\QabatiyaHUD'
    . (Join-Path $here 'windows\layout_runtime.ps1')
    $m1='QabatiyaHUD\Monitor1\TopPill'
    $m2='QabatiyaHUD\Monitor2\TopPill'
    $installedConfigs=[ordered]@{}
    $installedConfigs[$m1]=@('Active=1')
    $planned=[ordered]@{}
    $planned[$m1]=@('Active=1','WindowX=44@0','WindowY=18@0')
    $planned[$m2]=@('Active=1','WindowX=1200@0','WindowY=18@0')
    $bangs=(Get-HudLayoutCommands $planned $installedConfigs) -join ''
    if ($bangs -notmatch '!SetWindowPosition "44@0" "18@0"' -or $bangs -notmatch '!ActivateConfig ".+Monitor2.+TopPill" "TopPill.ini"') {
        throw 'Monitor-add layout commands were incomplete.'
    }
    $installedConfigs[$m2]=@('Active=1')
    $planned[$m2]=@('Active=0')
    if (((Get-HudLayoutCommands $planned $installedConfigs) -join '') -notmatch 'DeactivateConfig "QabatiyaHUD\\Monitor2\\TopPill"') {
        throw 'Monitor removal did not deactivate the second slot.'
    }
    Add-Type -AssemblyName System.Drawing
    foreach ($dimension in @(@(1280,720),@(1920,1080),@(2560,1440))) {
        foreach ($count in 1,2) {
            $screens=@([Drawing.Rectangle]::new(0,0,$dimension[0],$dimension[1]))
            $virtual=$screens[0]
            if($count -eq 2){
                $screens+= [Drawing.Rectangle]::new(-800,0,800,600)
                $virtual=[Drawing.Rectangle]::Union($screens[0],$screens[1])
            }
            $cfg=Read-Ini $bundle
            $display=Set-StackLayout $cfg $screens $virtual $pack 1.25
            $scales=@{}
            foreach($line in $display){if($line -match '^(\w+)Scale=(.+)$'){$scales[$Matches[1]]=[double]::Parse($Matches[2],[Globalization.CultureInfo]::InvariantCulture)}}
            $rectangles=@()
            foreach($key in $cfg.Keys) {
                if($key -notmatch '^QabatiyaHUD\\(Monitor[12]|CustomWidgets)\\' -or 'Active=1' -notin $cfg[$key]){continue}
                $group=$Matches[1]; if($group -eq 'CustomWidgets'){$group='Custom'}
                $i=if($group -eq 'Monitor2'){1}else{0}
                if ($i -ge $count){throw "An unavailable display is active: $key"}
                $lineX=($cfg[$key] -match '^WindowX=') | Select-Object -Last 1
                $lineY=($cfg[$key] -match '^WindowY=') | Select-Object -Last 1
                $x=[int]($lineX -replace '^WindowX=|@0$','')+$virtual.Left
                $y=[int]($lineY -replace '^WindowY=|@0$','')+$virtual.Top
                $size=Read-Size $key $pack
                $r=[Drawing.Rectangle]::new($x,$y,[int][Math]::Floor($size.W*$scales[$group]),[int][Math]::Floor($size.H*$scales[$group]))
                if(!$screens[$i].Contains($r)){throw "Off-screen layout: $key"}
                foreach($previous in $rectangles){if($r.IntersectsWith($previous)){throw "Layout overlap: $key"}}
                $rectangles+=$r
            }
        }
    }
    Get-ChildItem -LiteralPath (Join-Path $here 'windows') -Filter '*.ps1' -File | ForEach-Object {
        $tokens=$null;$errors=$null
        [void][Management.Automation.Language.Parser]::ParseFile($_.FullName,[ref]$tokens,[ref]$errors)
        if ($errors) {throw ($errors|Out-String)}
    }
    'PowerShell verification passed: Unicode paths, ownership, journal, six display models and script syntax.'
} finally {
    $env:APPDATA=$oldApp; $env:LOCALAPPDATA=$oldLocal
}
