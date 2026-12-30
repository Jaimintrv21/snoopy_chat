<# :
@echo off
set "SNOOPY_BAT=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([ScriptBlock]::Create((Get-Content -Raw -LiteralPath $env:SNOOPY_BAT)))"
set "RC=%errorlevel%"
pause
exit /b %RC%
#>
# ============ Snoopy Chat: create the conda environment (OPTIONAL, works offline) ============
$ErrorActionPreference = 'Stop'
$Root   = Split-Path -Parent $env:SNOOPY_BAT
$Bundle = Join-Path $Root 'bundle'
$Name   = 'snoopychat'

function Find-Conda {
    $c = @()
    if ($env:CONDA_EXE) { $c += $env:CONDA_EXE }
    foreach ($base in $env:USERPROFILE, $env:ProgramData, $env:LOCALAPPDATA, 'C:') {
        foreach ($n in 'anaconda3','miniconda3','miniforge3','SnoopyMiniforge') { $c += "$base\$n\Scripts\conda.exe" }
    }
    $cmd = Get-Command conda.exe -ErrorAction SilentlyContinue
    if ($cmd) { $c += $cmd.Source }
    return $c | Where-Object { Test-Path $_ } | Select-Object -First 1
}

try {
    $list = Join-Path $Bundle 'conda\explicit.txt'
    if (-not (Test-Path $list)) { throw 'bundle\conda\explicit.txt is missing. Run download.bat on a PC with internet first.' }

    $conda = Find-Conda
    if ($conda) {
        Write-Host "Found conda: $conda" -ForegroundColor Green
    } else {
        Write-Host 'Anaconda / conda was not found on this PC.' -ForegroundColor Yellow
        if ((Read-Host 'Install the bundled Miniforge (conda)? [y/N]') -ne 'y') { Write-Host 'Skipped. install.bat will use a local folder instead.'; exit 0 }
        $dest = "$env:USERPROFILE\miniforge3"
        if ($dest -match '\s') { $dest = 'C:\SnoopyMiniforge' }
        $p = Start-Process "$Bundle\installers\miniforge.exe" -Wait -PassThru -ArgumentList "/InstallationType=JustMe /RegisterPython=0 /AddToPath=0 /S /D=$dest"
        if ($p.ExitCode -ne 0) { throw 'Miniforge setup failed.' }
        $conda = "$dest\Scripts\conda.exe"
    }

    $envs = (& $conda env list --json | Out-String | ConvertFrom-Json).envs
    $envPath = $envs | Where-Object { (Split-Path -Leaf $_) -eq $Name } | Select-Object -First 1

    if (-not $envPath) {
        $spec = Join-Path $env:TEMP 'snoopy-conda-spec.txt'
        $lines = @('@EXPLICIT')
        foreach ($entry in Get-Content $list) {
            $file, $md5 = $entry -split '#'
            $uri = ([Uri](Join-Path $Bundle "conda\pkgs\$file")).AbsoluteUri
            if ($md5) { $lines += "$uri#$md5" } else { $lines += $uri }
        }
        $lines | Set-Content $spec -Encoding ASCII
        & $conda create -y -n $Name --file $spec --offline
        if ($LASTEXITCODE -ne 0) { throw 'conda create failed.' }
        $envs = (& $conda env list --json | Out-String | ConvertFrom-Json).envs
        $envPath = $envs | Where-Object { (Split-Path -Leaf $_) -eq $Name } | Select-Object -First 1
    }

    New-Item -ItemType Directory -Force -Path "$Root\runtime" | Out-Null
    "$envPath\python.exe" | Set-Content "$Root\runtime\conda_python.txt" -Encoding UTF8
    Write-Host "`nEnvironment '$Name' is ready at $envPath" -ForegroundColor Green
    Write-Host 'Now run install.bat'
    exit 0
}
catch {
    Write-Host "STOPPED: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
