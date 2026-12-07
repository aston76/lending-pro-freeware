param(
    [Parameter(Mandatory = $true)][string]$Archive
)

$ErrorActionPreference = 'Stop'
$archivePath = (Resolve-Path -LiteralPath $Archive).Path
$work = Join-Path $env:RUNNER_TEMP ("lending-launch-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $work | Out-Null
$localZip = Join-Path $work 'local.zip'
$downloadZip = Join-Path $work 'download.zip'
Copy-Item -LiteralPath $archivePath -Destination $localZip
Copy-Item -LiteralPath $archivePath -Destination $downloadZip
# Model a ZIP saved from the Internet without switching off Windows protections.
Set-Content -LiteralPath $downloadZip -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3" -Encoding ascii
if ((Get-FileHash $downloadZip).Hash -ne (Get-FileHash $localZip).Hash) {
    throw 'Downloaded and local ZIP bytes differ.'
}

$dllRelative = '_internal\pythonnet\runtime\Python.Runtime.dll'

function Test-Launch([string]$Path, [string]$Name) {
    $bundle = Join-Path $Path 'Lending Pro Freeware'
    $logo = Join-Path $bundle '_internal\web\assets\lending-pro-mark.png'
    $exe = Join-Path $bundle 'Lending Pro Freeware.exe'
    if (!(Test-Path -LiteralPath $logo) -or !(Test-Path -LiteralPath $exe)) {
        throw "$Name extraction did not include the expected app files."
    }
    $dll = Join-Path $bundle $dllRelative
    if (!(Test-Path -LiteralPath $dll)) { throw 'Missing Python.NET runtime DLL.' }
    $mark = Get-Item -LiteralPath $dll -Stream Zone.Identifier -ErrorAction SilentlyContinue
    Write-Host "$Name DLL Zone.Identifier present: $($null -ne $mark)"
    if ($Name -eq 'download' -and !$mark) { throw 'Windows did not propagate Mark of the Web; download-path launch was not validated.' }

    $env:PH_LENDING_DATA_DIR = Join-Path $work "$Name-profile"
    Write-Host "Launching $Name EXE"
    $process = Start-Process -FilePath $exe -WorkingDirectory $bundle -PassThru
    try {
        $deadline = (Get-Date).AddSeconds(30)
        do {
            $process.Refresh()
            if ($process.HasExited) { throw "$Name app exited before its main window (code $($process.ExitCode))." }
            if ($process.MainWindowHandle -ne 0 -and $process.MainWindowTitle -eq 'Lending Pro Freeware') {
                $r = Invoke-WebRequest -Uri 'http://127.0.0.1:34001/assets/lending-pro-mark.png' -TimeoutSec 5
                if ($r.StatusCode -ne 200) { throw "$Name window is present, but the app server failed." }
                Write-Host "${Name}: native window and app server verified."
                return
            }
            Start-Sleep -Milliseconds 500
        } while ((Get-Date) -lt $deadline)
        throw "$Name app did not open its native window. Observed title: $($process.MainWindowTitle)"
    } finally {
        if (!$process.HasExited) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
    }
}

$local = Join-Path $work 'local'
Write-Host 'Extracting the unmarked ZIP'
python -m zipfile -e $localZip $local
if ($LASTEXITCODE -ne 0) { throw 'Local ZIP extraction failed.' }
Test-Launch $local 'local'

$download = Join-Path $work 'download'
Write-Host 'Extracting and modelling Windows Internet Zone propagation'
python -m zipfile -e $downloadZip $download
if ($LASTEXITCODE -ne 0) { throw 'Download ZIP extraction failed.' }
# Preserve the Internet Zone on native code as Explorer does. The runner does
# not provide a dependable interactive Explorer extraction path.
$internetZone = Get-Content -LiteralPath $downloadZip -Stream Zone.Identifier -Raw
Get-ChildItem -LiteralPath $download -Recurse -File |
    Where-Object { $_.Extension -in '.dll', '.exe', '.pyd' } |
    ForEach-Object {
        Set-Content -LiteralPath $_.FullName -Stream Zone.Identifier -Value $internetZone -Encoding ascii
    }
Test-Launch $download 'download'
