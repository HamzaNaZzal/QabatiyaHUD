function Read-Size([string]$Config,[string]$PackDirectory) {
    $ini = Get-ChildItem -LiteralPath (Join-Path $PackDirectory ($Config -replace '^QabatiyaHUD\\','')) -Filter '*.ini' -File |
        Sort-Object Name | Select-Object -First 1
    if (!$ini) { throw "Missing skin $Config." }
    $text=Get-Content -LiteralPath $ini.FullName -Raw
    $w=[regex]::Match($text,'(?m)^SkinWidth=\((\d+)\*#Scale#\)')
    $h=[regex]::Match($text,'(?m)^SkinHeight=\((\d+)\*#Scale#\)')
    if (!$w.Success -or !$h.Success) { throw "Missing skin dimensions for $Config." }
    [pscustomobject]@{W=[int]$w.Groups[1].Value;H=[int]$h.Groups[1].Value}
}
function Set-StackLayout($Sections,$Screens,$Virtual,[string]$PackDirectory,[double]$RequestedScale) {
    $roles=@('TopPill','ClockWeather','PrayerGrid','Forecast5Day')
    $custom=@('VerseHadith','YearDots','Matches','Markets')
    $dims=@{}
    foreach ($name in @($roles | ForEach-Object {"QabatiyaHUD\Monitor1\$_"})+
                       @($custom | ForEach-Object {"QabatiyaHUD\CustomWidgets\$_"})) {
        $dims[$name]=Read-Size $name $PackDirectory
    }
    $scale=[double[]]@(1,1)
    for ($i=0;$i -lt 2;$i++) {
        $slot=$i+1
        foreach ($role in $roles) { Set-Option $Sections "QabatiyaHUD\Monitor$slot\$role" 'Active' ([string][int]($i -lt $Screens.Count)) }
        if ($i -ge $Screens.Count) { continue }
        $screen=$Screens[$i]
        $maxW=675
        $maxH=731
        $limit=[Math]::Min(($screen.Width-48)/$maxW,($screen.Height-48)/$maxH)
        if ($i -eq 0) { $limit=[Math]::Min($limit,($screen.Width-58)/(675+600)) }
        $scale[$i]=[Math]::Floor(1000*[Math]::Min($RequestedScale,$limit))/1000
        if ($scale[$i] -le 0) { throw 'Display work area is too small.' }
        $y=$screen.Top+18
        foreach($role in $roles) {
            $config="QabatiyaHUD\Monitor$slot\$role"
            $size=$dims["QabatiyaHUD\Monitor1\$role"]
            $x=$screen.Right-24-[int][Math]::Floor($size.W*$scale[$i])
            Set-Option $Sections $config WindowX ("{0}@0" -f ($x-$Virtual.Left))
            Set-Option $Sections $config WindowY ("{0}@0" -f ($y-$Virtual.Top))
            $y+=[int][Math]::Floor($size.H*$scale[$i])+10
        }
    }
    $left=$Screens[0]
    $customScale=[Math]::Floor(1000*[Math]::Min($scale[0],($left.Height-48)/839))/1000
    $y=$left.Top+18
    foreach($entry in $custom) {
        $config="QabatiyaHUD\CustomWidgets\$entry"
        Set-Option $Sections $config WindowX ("{0}@0" -f ($left.Left+24-$Virtual.Left))
        Set-Option $Sections $config WindowY ("{0}@0" -f ($y-$Virtual.Top))
        $y+=[int][Math]::Floor($dims[$config].H*$customScale)+10
    }
    $culture=[Globalization.CultureInfo]::InvariantCulture
    @('[Variables]',('CustomScale='+$customScale.ToString($culture)),
      ('Monitor1Scale='+$scale[0].ToString($culture)),('Monitor2Scale='+$scale[1].ToString($culture)),
      ('Monitor1PeriodPoint='+(16*$scale[0]).ToString($culture)),
      ('Monitor2PeriodPoint='+(16*$scale[1]).ToString($culture)))
}
