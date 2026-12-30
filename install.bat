<# :
@echo off
set "SNOOPY_BAT=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([ScriptBlock]::Create((Get-Content -Raw -LiteralPath $env:SNOOPY_BAT)))"
set "RC=%errorlevel%"
pause
exit /b %RC%
#>
# ============ Snoopy Chat: install everything from the bundle (no internet) ============
# Safe to run again.
$ErrorActionPreference = 'Stop'
$Root     = Split-Path -Parent $env:SNOOPY_BAT
$Bundle   = Join-Path $Root 'bundle'
$Runtime  = Join-Path $Root 'runtime'
$Backend  = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'

function Step($t) { Write-Host "`n=== $t ===" -ForegroundColor Cyan }
function Run($exe, [string[]]$a) {
    & $exe @a
    if ($LASTEXITCODE -ne 0) { throw "$exe failed with code $LASTEXITCODE" }
}
function Find-Exe($dir, $name) {
    $f = Get-ChildItem $dir -Recurse -Filter $name -File -ErrorAction SilentlyContinue | Select-Object -First 1
    if (-not $f) { throw "$name not found in $dir" }
    return $f.FullName
}

try {
    Step 'Checking the downloaded files'
    if (-not (Test-Path "$Bundle\manifest.csv")) { throw 'bundle\manifest.csv is missing. download.bat did not finish.' }
    $bad = @()
    foreach ($row in Import-Csv "$Bundle\manifest.csv") {
        $f = Join-Path $Bundle $row.Path
        if (-not (Test-Path -LiteralPath $f)) { $bad += "missing: $($row.Path)" }
        elseif ((Get-FileHash -LiteralPath $f -Algorithm SHA256).Hash -ne $row.Hash) { $bad += "damaged: $($row.Path)" }
    }
    if ($bad.Count) { $bad | Select-Object -First 20 | Write-Host; throw "$($bad.Count) bad files. Copy the folder again." }
    Write-Host 'All files are complete.'
    New-Item -ItemType Directory -Force -Path $Runtime, "$Root\data\mongo", "$Root\models\chat", "$Root\models\coding" | Out-Null

    Step 'Visual C++ runtime'
    $vc = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64' -ErrorAction SilentlyContinue
    if ($vc.Installed -eq 1 -and $vc.Minor -ge 40) { Write-Host 'Already installed.' }
    else {
        $p = Start-Process "$Bundle\installers\vc_redist.x64.exe" -ArgumentList '/install /quiet /norestart' -Verb RunAs -Wait -PassThru
        if (@(0, 1638, 3010) -notcontains $p.ExitCode) { throw "Visual C++ setup failed ($($p.ExitCode))" }
    }

    Step 'Python'
    $python = $null
    $condaFile = "$Runtime\conda_python.txt"
    if (Test-Path $condaFile) {
        $c = (Get-Content $condaFile -Encoding UTF8 | Select-Object -First 1).Trim()
        if (Test-Path -LiteralPath $c) { $python = $c; Write-Host "Using conda environment: $python" }
    }
    if (-not $python) {
        $venv = Join-Path $Root '.venv'
        if (-not (Test-Path "$venv\Scripts\python.exe")) {
            $base = $null
            if (Get-Command py.exe -ErrorAction SilentlyContinue) {
                $found = & py.exe -3.12 -c 'import sys;print(sys.executable)'
                if ($LASTEXITCODE -eq 0) { $base = "$found".Trim() }
            }
            if (-not $base) {
                $target = "$Runtime\python"
                if (-not (Test-Path "$target\python.exe")) {
                    $p = Start-Process "$Bundle\installers\python.exe" -Wait -PassThru -ArgumentList "/quiet InstallAllUsers=0 TargetDir=`"$target`" PrependPath=0 Include_launcher=0 Include_test=0 Shortcuts=0"
                    if ($p.ExitCode -ne 0 -or -not (Test-Path "$target\python.exe")) {
                        throw 'Python setup failed. If Python 3.12 is already installed, run create_env.bat first, then install.bat.'
                    }
                }
                $base = "$target\python.exe"
            }
            Run $base @('-m','venv',$venv)
        }
        $python = "$venv\Scripts\python.exe"
        Write-Host "Using local environment: $venv"
    }
    $lock = "$Backend\requirements.lock"
    if (-not (Test-Path $lock)) { throw 'backend\requirements.lock is missing.' }
    Run $python @('-m','pip','install','--no-index','--find-links',"$Bundle\wheels",'-r',$lock)
    Run $python @('-m','pip','check')

    Step 'Programs'
    foreach ($n in 'node','mongodb','neo4j','java','ollama','ripgrep','llama') {
        $dir = Join-Path $Runtime $n
        $done = Join-Path $dir '.installed'
        if (-not (Test-Path $done)) {
            Write-Host "extracting $n"
            New-Item -ItemType Directory -Force -Path $dir | Out-Null
            Run 'tar.exe' @('-xf',"$Bundle\archives\$n.zip",'-C',$dir)
            New-Item -ItemType File -Path $done | Out-Null
        }
    }
    if ((Test-Path "$Bundle\archives\ollama-rocm.zip")) { Run 'tar.exe' @('-xf',"$Bundle\archives\ollama-rocm.zip",'-C',"$Runtime\ollama") }

    $paths = [ordered]@{
        python       = $python
        node         = Find-Exe "$Runtime\node" 'node.exe'
        mongod       = Find-Exe "$Runtime\mongodb" 'mongod.exe'
        neo4j        = Find-Exe "$Runtime\neo4j" 'neo4j.bat'
        java_home    = Split-Path -Parent (Split-Path -Parent (Find-Exe "$Runtime\java" 'java.exe'))
        ollama       = Find-Exe "$Runtime\ollama" 'ollama.exe'
        ripgrep      = Find-Exe "$Runtime\ripgrep" 'rg.exe'
        llama_server = Find-Exe "$Runtime\llama" 'llama-server.exe'
        ollama_models = "$Bundle\models\ollama"
    }

    Step 'Frontend'
    $nodeDir = Split-Path -Parent $paths.node
    $env:PATH = "$nodeDir;$env:PATH"
    Push-Location $Frontend
    try {
        Run "$nodeDir\npm.cmd" @('ci','--offline','--no-audit','--no-fund','--cache',"$Bundle\npm-cache")
        if ((Get-Content package.json -Raw | ConvertFrom-Json).scripts.build) { Run "$nodeDir\npm.cmd" @('run','build') }
        else { Write-Host 'No build script yet (the app code is not built). Skipping build.' }
    } finally { Pop-Location }

    Step 'Neo4j settings'
    $secrets = "$Runtime\secrets.env"
    $neoHome = Split-Path -Parent (Split-Path -Parent $paths.neo4j)
    if (-not (Test-Path $secrets)) {
        $conf = "$neoHome\conf\neo4j.conf"
        Add-Content $conf "`ndbms.usage_report.enabled=false`nserver.default_listen_address=127.0.0.1"
        $env:JAVA_HOME = $paths.java_home
        $pw = [guid]::NewGuid().ToString('N')
        Run "$neoHome\bin\neo4j-admin.bat" @('dbms','set-initial-password',$pw)
        "NEO4J_PASSWORD=$pw" | Set-Content $secrets -Encoding ASCII
    }

    $paths | ConvertTo-Json | Set-Content "$Runtime\paths.json" -Encoding UTF8
    Write-Host "`nINSTALL COMPLETE. When the app code is in place, run start.bat" -ForegroundColor Green
    exit 0
}
catch {
    Write-Host "STOPPED: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
