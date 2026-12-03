function Find-Python {
    $paths=@(
        (Get-Command python.exe -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Source),
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python313\python.exe')
    )
    foreach ($root in 'HKCU:\Software\Python\PythonCore','HKLM:\Software\Python\PythonCore') {
        foreach ($version in Get-ChildItem -Path $root -ErrorAction SilentlyContinue) {
            $item=Get-ItemProperty -LiteralPath (Join-Path $version.PSPath 'InstallPath') -ErrorAction SilentlyContinue
            if ($item.ExecutablePath) { $paths+= $item.ExecutablePath }
        }
    }
    foreach ($path in ($paths | Where-Object { $_ -and $_ -notlike '*\Microsoft\WindowsApps\*' } | Select-Object -Unique)) {
        if (!(Test-Path -LiteralPath $path -PathType Leaf)) { continue }
        try {
            $actual=& $path -B -c 'import sys; assert sys.version_info >= (3,9); sys.stdout.buffer.write(sys.executable.encode().hex().encode())' 2>$null
            if ($LASTEXITCODE -eq 0 -and $actual -match '^[0-9a-f]+$') {
                $bytes=[byte[]]@(for($i=0;$i -lt $actual.Length;$i+=2){[Convert]::ToByte($actual.Substring($i,2),16)})
                return [Text.Encoding]::UTF8.GetString($bytes)
            }
        } catch { continue }
    }
}
function Install-Dependency([string]$Kind,[string]$Manifest,[string]$PackageDirectory) {
    $item=(Read-Record $Manifest).$Kind
    if (!$item -or $item.sha256 -notmatch '^[0-9a-f]{64}$' -or
        $item.url -notmatch '^https://(?:www\.python\.org/ftp/python/|github\.com/rainmeter/rainmeter/releases/download/)') {
        throw 'Invalid dependency description.'
    }
    if ($Kind -eq 'rainmeter') {
        $current=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
        if (!$current.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
            throw 'Installing Rainmeter requires administrator approval. Install it separately or reopen setup as administrator.'
        }
    }
    $filename=[IO.Path]::GetFileName(([uri]$item.url).AbsolutePath)
    $download=Join-Path (Join-Path $homeData 'Downloads') $filename
    [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $download))
    if ($PackageDirectory) {
        $offline=Join-Path $PackageDirectory $filename
        if (Test-Path -LiteralPath $offline -PathType Leaf) {
            if ((Get-FileHash -LiteralPath $offline).Hash -ne $item.sha256) { throw 'Offline dependency SHA-256 mismatch.' }
            Copy-Item -LiteralPath $offline -Destination $download -Force
        }
    }
    if (!(Test-Path -LiteralPath $download -PathType Leaf) -or (Get-FileHash -LiteralPath $download).Hash -ne $item.sha256) {
        if ($Offline) { throw "Offline setup needs an installed dependency or a matching local installer: $filename." }
        $temp=$download+'.partial'
        try {
            for ($attempt=0;$attempt -lt 3;$attempt++) {
                try {
                    Invoke-WebRequest -UseBasicParsing -Uri $item.url -TimeoutSec 60 -OutFile $temp
                    if ((Get-FileHash -LiteralPath $temp).Hash -ne $item.sha256) { throw 'Dependency SHA-256 mismatch.' }
                    Copy-Item -LiteralPath $temp -Destination $download -Force
                    break
                } catch {
                    if ($attempt -eq 2) { throw }
                    Start-Sleep -Seconds ($attempt+1)
                }
            }
        } finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp } }
    }
    if ((Get-FileHash -LiteralPath $download).Hash -ne $item.sha256) { throw 'Dependency SHA-256 mismatch.' }
    $args = if ($Kind -eq 'python') { '/quiet /norestart InstallAllUsers=0 Include_launcher=0 Include_test=0 PrependPath=0' }
            else { '/S /RESTART=0 /AUTOSTARTUP=0 /VERSION=64' }
    $task=Start-Process -FilePath $download -ArgumentList $args -WindowStyle Hidden -PassThru
    if (!$task.WaitForExit(180000)) { throw "Dependency installer is awaiting attention: $Kind. No HUD files were changed." }
    if ($task.ExitCode -ne 0) { throw "$Kind installer returned $($task.ExitCode). Setup does not request a restart." }
}
