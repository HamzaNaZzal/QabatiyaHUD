function Get-ReleaseVersion([string]$Tag) {
    $match=[regex]::Match($Tag,'^v(\d{1,8}\.\d{1,8}\.\d{1,8})(-beta(?:\.(\d{1,8}))?)?$')
    if (!$match.Success) { return }
    $base=[version]$match.Groups[1].Value
    $rank=if (!$match.Groups[2].Success) { [int]::MaxValue } elseif ($match.Groups[3].Success) { [int]$match.Groups[3].Value } else { 0 }
    [version]::new($base.Major,$base.Minor,$base.Build,$rank)
}
function Find-NewerHudRelease([string]$CurrentTag,$Releases) {
    $current=Get-ReleaseVersion $CurrentTag
    if (!$current) { throw 'Invalid QabatiyaHUD package version.' }
    $newest=$null
    foreach ($release in $Releases) {
        if ($release.draft -or ($CurrentTag -notmatch '-beta' -and $release.prerelease)) { continue }
        $candidate=Get-ReleaseVersion $release.tag_name
        if ($candidate -and $candidate -gt $current) {
            $current=$candidate
            $newest=$release.tag_name
        }
    }
    $newest
}
function Get-HudUpdateMessage {
    $tag=(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'version.txt') -Raw).Trim()
    $releases=Invoke-RestMethod -Uri 'https://api.github.com/repos/HamzaNaZzal/QabatiyaHUD/releases?per_page=20' -TimeoutSec 6
    $newest=Find-NewerHudRelease $tag $releases
    if (!$newest) { return (L "You have the latest release for this channel ($tag)." "لديك أحدث إصدار في هذه القناة ($tag).") }
    $url="https://github.com/HamzaNaZzal/QabatiyaHUD/releases/tag/$newest"
    L "Available release: $newest`n$url" "يتوفر الإصدار $newest`n$url"
}
