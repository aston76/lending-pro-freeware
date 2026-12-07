param(
    [Parameter(Mandatory = $true)][string]$Archive,
    [Parameter(Mandatory = $true)][string]$BuildDirectory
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

$expected = @(Get-ChildItem -LiteralPath $BuildDirectory -Recurse -File)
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
    $process = Start-Process -FilePath $exe -WorkingDirectory $bundle -PassThru
    try {
        $deadline = (Get-Date).AddSeconds(45)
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
        if (!$process.HasExited) {
            [void]$process.CloseMainWindow()
            if (!$process.WaitForExit(5000)) { Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue }
        }
    }
}

$local = Join-Path $work 'local'
Expand-Archive -LiteralPath $localZip -DestinationPath $local
Test-Launch $local 'local'

$download = Join-Path $work 'download'
New-Item -ItemType Directory -Path $download | Out-Null
$explorer = New-Object -ComObject Shell.Application
$folder = $explorer.NameSpace($downloadZip)
$dest = $explorer.NameSpace($download)
if (!$folder -or !$dest) { throw 'Windows Explorer could not open the ZIP for extraction.' }
$dest.CopyHere($folder.Items(), 1044)
$deadline = (Get-Date).AddSeconds(90)
do {
    $root = Join-Path $download 'Lending Pro Freeware'
    $actual = @(Get-ChildItem -LiteralPath $root -Recurse -File -ErrorAction SilentlyContinue)
    if ($actual.Count -eq $expected.Count -and (($actual | Measure-Object -Property Length -Sum).Sum -eq ($expected | Measure-Object -Property Length -Sum).Sum)) { break }
    if ((Get-Date) -ge $deadline) { throw 'Windows Explorer extraction did not complete.' }
    Start-Sleep -Milliseconds 750
} while ($true)
Test-Launch $download 'download'
