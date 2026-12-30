<# :
@echo off
set "SNOOPY_BAT=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([ScriptBlock]::Create((Get-Content -Raw -LiteralPath $env:SNOOPY_BAT)))"
set "RC=%errorlevel%"
pause
exit /b %RC%
#>
# ============ Snoopy Chat: download everything (run on a PC WITH internet) ============
# Safe to run again: finished files are skipped, interrupted files resume.

# ---- EDIT THESE ----
$Models      = @('qwen3.5:9b', 'mimo-v2.6:9b', 'nomic-embed-text')   # chat, coding, embeddings
$AmdGpu      = $false              # $true if the offline PC has an AMD GPU
$PythonVer   = '3.12.10'
$NodeMajor   = 24
$MongoLine   = '8.0'
$Neo4jVer    = '2026.11.0'
$JavaMajor   = 21
# --------------------

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$Root   = Split-Path -Parent $env:SNOOPY_BAT
$Bundle = Join-Path $Root 'bundle'
$Tools  = Join-Path $Bundle '_tools'
$Failed = New-Object System.Collections.ArrayList

function Step($t) { Write-Host "`n=== $t ===" -ForegroundColor Cyan }
function Ensure-Dir($p) { if (-not (Test-Path $p)) { New-Item -ItemType Directory -Force -Path $p | Out-Null }; return $p }
function Run($exe, [string[]]$a) {
    & $exe @a
    if ($LASTEXITCODE -ne 0) { throw "$exe failed with code $LASTEXITCODE" }
}
function Try-Part($name, [scriptblock]$body) {
    try { & $body } catch { Write-Host "FAILED: $name - $($_.Exception.Message)" -ForegroundColor Red; [void]$Failed.Add($name) }
}
function Get-File($url, $dest, $sha256) {
    if (Test-Path $dest) { Write-Host "have   $(Split-Path -Leaf $dest)"; return }
    $part = "$dest.part"
    Write-Host "get    $url"
    & curl.exe -L --fail --retry 5 --retry-delay 5 --retry-all-errors -C - -o $part $url
    if ($LASTEXITCODE -ne 0) {
        Remove-Item $part -Force -ErrorAction SilentlyContinue
        & curl.exe -L --fail --retry 5 --retry-delay 5 --retry-all-errors -o $part $url
        if ($LASTEXITCODE -ne 0) { throw "download failed: $url" }
    }
    if ($sha256 -and ((Get-FileHash $part -Algorithm SHA256).Hash -ne $sha256)) {
        Remove-Item $part -Force
        throw "checksum mismatch: $url"
    }
    Move-Item $part $dest -Force
}
function Get-GitHubAsset($repo, $pattern, $dest) {
    if (Test-Path $dest) { Write-Host "have   $(Split-Path -Leaf $dest)"; return }
    $rel = Invoke-RestMethod "https://api.github.com/repos/$repo/releases/latest" -Headers @{ 'User-Agent' = 'snoopy-chat' }
    $asset = $rel.assets | Where-Object { $_.name -match $pattern } | Select-Object -First 1
    if (-not $asset) { throw "no file matching $pattern in $repo $($rel.tag_name)" }
    $sha = $null
    if ($asset.digest -like 'sha256:*') { $sha = $asset.digest.Substring(7) }
    Get-File $asset.browser_download_url $dest $sha
    Add-Content (Join-Path $Bundle 'versions.txt') "$repo $($rel.tag_name) $($asset.name)"
}

try {
    Step 'Checks'
    if (-not [Environment]::Is64BitOperatingSystem) { throw '64-bit Windows is required.' }
    if ($Root -match '\s') { Write-Host "WARNING: Folder path has a space: '$Root'. This is supported but some tools may need quoting." -ForegroundColor Yellow }
    $free = [math]::Round((Get-PSDrive -Name $Root.Substring(0,1)).Free / 1GB)
    Write-Host "Folder: $Root   Free space: $free GB"
    if ($free -lt 40) { Write-Host 'WARNING: less than 40 GB free.' -ForegroundColor Yellow }

    $Inst  = Ensure-Dir (Join-Path $Bundle 'installers')
    $Arch  = Ensure-Dir (Join-Path $Bundle 'archives')
    $Wheel = Ensure-Dir (Join-Path $Bundle 'wheels')
    $Pkgs  = Ensure-Dir (Join-Path $Bundle 'conda\pkgs')
    $Npm   = Ensure-Dir (Join-Path $Bundle 'npm-cache')
    Ensure-Dir $Tools | Out-Null
    $Backend  = Ensure-Dir (Join-Path $Root 'backend')
    $Frontend = Ensure-Dir (Join-Path $Root 'frontend')

    # Default dependency lists. If the project already has these files, they are used as they are.
    $req = Join-Path $Backend 'requirements.txt'
    if (-not (Test-Path $req)) {
@'
fastapi==0.169.1
uvicorn==0.58.0
httptools==0.9.0
websockets==17.4
python-dotenv==1.2.5
colorama==0.4.6
pydantic==2.14.4
pydantic-settings==2.16.4
pymongo==4.20.3
neo4j==6.4.1
argon2-cffi==25.1.0
python-multipart==0.0.37
httpx==0.29.0
sse-starlette==5.0.0
orjson==3.13.0
tree-sitter==0.27.0
tree-sitter-python==0.25.0
tree-sitter-javascript==0.25.0
tree-sitter-typescript==0.23.2
tree-sitter-java==0.23.5
tree-sitter-c==0.24.2
tree-sitter-cpp==0.23.4
tree-sitter-go==0.25.0
tree-sitter-rust==0.24.2
tree-sitter-html==0.23.2
tree-sitter-css==0.25.0
tree-sitter-json==0.24.8
tree-sitter-bash==0.25.1
watchfiles==1.3.0
pathspec==1.1.1
pyyaml==6.0.5
cryptography==51.0.1
psutil==7.2.2
tzdata==2026.6
pytest==9.2.0
pytest-asyncio==1.5.0
ruff==0.17.8
mypy==2.5.0
'@ | Set-Content $req -Encoding ASCII
    }
    $pj = Join-Path $Frontend 'package.json'
    if (-not (Test-Path $pj)) {
@'
{
  "name": "snoopy-chat-frontend",
  "private": true,
  "type": "module",
  "dependencies": {
    "react": "19.3.1", "react-dom": "19.3.1", "react-router-dom": "7.18.8",
    "zustand": "5.1.1", "@tanstack/react-query": "5.109.0", "@tanstack/react-virtual": "3.15.4",
    "react-markdown": "10.1.0", "remark-gfm": "4.0.1", "shiki": "4.8.2",
    "recharts": "3.11.3", "lucide-react": "1.96.0",
    "@fontsource-variable/inter": "6.0.1", "@fontsource-variable/jetbrains-mono": "6.0.1"
  },
  "devDependencies": {
    "typescript": "~6.0", "vite": "8.4.6", "@vitejs/plugin-react": "6.4.0",
    "tailwindcss": "4.3.5", "@tailwindcss/vite": "4.3.5", "vitest": "5.1.2",
    "@playwright/test": "1.66.1", "@testing-library/react": "16.3.3", "@testing-library/dom": "10.4.2",
    "jsdom": "31.3.0", "eslint": "10.17.0", "@eslint/js": "10.0.1", "typescript-eslint": "8.77.0",
    "@types/react": "19.3.4", "@types/react-dom": "19.3.0", "@axe-core/playwright": "4.14.1"
  }
}
'@ | Set-Content $pj -Encoding ASCII
    }

    Step 'Installers'
    Try-Part 'Miniforge (conda)' { Get-File 'https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-Windows-x86_64.exe' "$Inst\miniforge.exe" }
    Try-Part 'Python' { Get-File "https://www.python.org/ftp/python/$PythonVer/python-$PythonVer-amd64.exe" "$Inst\python.exe" }
    Try-Part 'Visual C++ runtime' { Get-File 'https://aka.ms/vs/17/release/vc_redist.x64.exe' "$Inst\vc_redist.x64.exe" }

    Step 'Programs (Node, MongoDB, Neo4j, Java, Ollama, ripgrep, llama.cpp)'
    Try-Part 'Node.js' {
        if (-not (Test-Path "$Arch\node.zip")) {
            $index = Invoke-RestMethod 'https://nodejs.org/dist/index.json'
            $v = ($index | Where-Object { $_.version -like "v$NodeMajor.*" -and $_.lts } | Select-Object -First 1).version
            $sums = (Invoke-WebRequest "https://nodejs.org/dist/$v/SHASUMS256.txt" -UseBasicParsing).Content
            if ($sums -is [byte[]]) { $sums = [Text.Encoding]::ASCII.GetString($sums) }
            $line = $sums -split "`n" | Where-Object { $_ -match "node-$v-win-x64\.zip" } | Select-Object -First 1
            Get-File "https://nodejs.org/dist/$v/node-$v-win-x64.zip" "$Arch\node.zip" (($line -split '\s+')[0])
            Add-Content "$Bundle\versions.txt" "node $v"
        }
    }
    Try-Part 'MongoDB' {
        if (-not (Test-Path "$Arch\mongodb.zip")) {
            $cur = Invoke-RestMethod 'https://downloads.mongodb.org/current.json'
            if ($cur -is [string]) {   # Windows PowerShell cannot auto-parse very large JSON
                Add-Type -AssemblyName System.Web.Extensions
                $js = New-Object System.Web.Script.Serialization.JavaScriptSerializer
                $js.MaxJsonLength = [int]::MaxValue
                $cur = $js.DeserializeObject($cur)
            }
            $ver = $cur.versions | Where-Object { $_.version -like "$MongoLine.*" -and $_.version -notmatch '-' } |
                   Sort-Object { [version]$_.version } -Descending | Select-Object -First 1
            $dl = $ver.downloads | Where-Object { $_.target -eq 'windows' -and $_.arch -eq 'x86_64' -and $_.edition -eq 'base' } | Select-Object -First 1
            if (-not $dl) { throw "no Windows build found for MongoDB $MongoLine" }
            Get-File $dl.archive.url "$Arch\mongodb.zip" $dl.archive.sha256
            Add-Content "$Bundle\versions.txt" "mongodb $($ver.version)"
        }
    }
    Try-Part 'Neo4j' { Get-File "https://dist.neo4j.org/neo4j-community-$Neo4jVer-windows.zip" "$Arch\neo4j.zip" }
    Try-Part 'Java' { Get-File "https://api.adoptium.net/v3/binary/latest/$JavaMajor/ga/windows/x64/jre/hotspot/normal/eclipse" "$Arch\java.zip" }
    Try-Part 'Ollama' { Get-GitHubAsset 'ollama/ollama' '^ollama-windows-amd64\.zip$' "$Arch\ollama.zip" }
    if ($AmdGpu) { Try-Part 'Ollama AMD files' { Get-GitHubAsset 'ollama/ollama' '^ollama-windows-amd64-rocm\.zip$' "$Arch\ollama-rocm.zip" } }
    Try-Part 'ripgrep' { Get-GitHubAsset 'BurntSushi/ripgrep' 'x86_64-pc-windows-msvc\.zip$' "$Arch\ripgrep.zip" }
    Try-Part 'llama.cpp' {
        if (-not (Test-Path "$Arch\llama.zip")) {
            # Binaries are on nightly b##### releases, not the tagged release
            $page = Invoke-RestMethod "https://api.github.com/repos/ggml-org/llama.cpp/releases?per_page=5" -Headers @{ 'User-Agent' = 'snoopy-chat' }
            $found = $false
            foreach ($rel in $page) {
                $asset = $rel.assets | Where-Object { $_.name -match 'bin-win-vulkan-x64\.zip$' } | Select-Object -First 1
                if ($asset) {
                    Get-File $asset.browser_download_url "$Arch\llama.zip" $null
                    Add-Content (Join-Path $Bundle 'versions.txt') "ggml-org/llama.cpp $($rel.tag_name) $($asset.name)"
                    $found = $true; break
                }
            }
            if (-not $found) { throw 'no Windows Vulkan x64 build found in recent llama.cpp releases' }
        }
    }

    Step 'Conda packages and Python wheels'
    Try-Part 'Python packages' {
        $mf = Join-Path $Tools 'miniforge'
        if (-not (Test-Path "$mf\Scripts\conda.exe")) {
            # Miniforge installer rejects paths with spaces, so install to a temp path first
            if ($mf -match '\s') {
                $mfTemp = 'C:\snoopy_mf_tmp'
                if (Test-Path $mfTemp) { Remove-Item $mfTemp -Recurse -Force }
                $p = Start-Process "$Inst\miniforge.exe" -Wait -PassThru -ArgumentList "/InstallationType=JustMe /RegisterPython=0 /AddToPath=0 /S /D=$mfTemp"
                if ($p.ExitCode -ne 0) { throw 'Miniforge setup failed' }
                Ensure-Dir (Split-Path $mf) | Out-Null
                Move-Item $mfTemp $mf -Force
            } else {
                $p = Start-Process "$Inst\miniforge.exe" -Wait -PassThru -ArgumentList "/InstallationType=JustMe /RegisterPython=0 /AddToPath=0 /S /D=$mf"
                if ($p.ExitCode -ne 0) { throw 'Miniforge setup failed' }
            }
        }
        $env:CONDA_PKGS_DIRS = $Pkgs
        $pyenv = Join-Path $Tools 'pyenv'
        if (-not (Test-Path "$pyenv\python.exe")) {
            Run "$mf\Scripts\conda.exe" @('create','-y','-p',$pyenv,'python=3.12','pip')
        }
        $list = & "$mf\Scripts\conda.exe" list -p $pyenv --explicit --md5
        if ($LASTEXITCODE -ne 0) { throw 'conda list failed' }
        $names = $list | Where-Object { $_ -match '^https?://' } | ForEach-Object { ($_ -split '/')[-1] }
        foreach ($n in $names) {
            $file = ($n -split '#')[0]
            if (-not (Test-Path "$Pkgs\$file")) { throw "conda package missing from bundle: $file (delete bundle\_tools\pyenv and bundle\conda, then run again)" }
        }
        $names | Set-Content "$Bundle\conda\explicit.txt" -Encoding ASCII

        $py = "$pyenv\python.exe"
        Run $py @('-m','pip','download','--only-binary=:all:','-d',$Wheel,'-r',$req,'pip','setuptools','wheel')
        # Prove the set installs with no internet, and lock every version
        $report = Join-Path $Tools 'report.json'
        Run $py @('-m','pip','install','--dry-run','--ignore-installed','--no-index','--find-links',$Wheel,'--report',$report,'--quiet','-r',$req)
        $mk = Join-Path $Tools 'makelock.py'
@'
import json, sys
items = json.load(open(sys.argv[1], encoding="utf-8"))["install"]
lines = sorted(i["metadata"]["name"] + "==" + i["metadata"]["version"] for i in items)
open(sys.argv[2], "w").write("\n".join(lines) + "\n")
'@ | Set-Content $mk -Encoding ASCII
        Run $py @($mk, $report, (Join-Path $Backend 'requirements.lock'))
    }

    Step 'Frontend packages and test browser'
    Try-Part 'npm packages' {
        $nd = Ensure-Dir (Join-Path $Tools 'node')
        if (-not (Get-ChildItem $nd -Recurse -Filter node.exe | Select-Object -First 1)) { Run 'tar.exe' @('-xf',"$Arch\node.zip",'-C',$nd) }
        $nodeDir = (Get-ChildItem $nd -Recurse -Filter node.exe | Select-Object -First 1).DirectoryName
        $env:PATH = "$nodeDir;$env:PATH"
        $env:PLAYWRIGHT_BROWSERS_PATH = Join-Path $Bundle 'browsers'
        Push-Location $Frontend
        try {
            Run "$nodeDir\npm.cmd" @('install','--package-lock-only','--no-audit','--no-fund','--cache',$Npm)
            Run "$nodeDir\npm.cmd" @('ci','--no-audit','--no-fund','--cache',$Npm)
            Run "$nodeDir\npx.cmd" @('playwright','install','chromium')
            Remove-Item node_modules -Recurse -Force
            Write-Host 'Checking that npm works with no internet...'
            Run "$nodeDir\npm.cmd" @('ci','--offline','--no-audit','--no-fund','--cache',$Npm)
            Remove-Item node_modules -Recurse -Force
        } finally { Pop-Location }
    }

    Step 'AI models (large, can take a long time)'
    Try-Part 'Models' {
        $od = Ensure-Dir (Join-Path $Tools 'ollama')
        if (-not (Test-Path "$od\ollama.exe")) { Run 'tar.exe' @('-xf',"$Arch\ollama.zip",'-C',$od) }
        $env:OLLAMA_MODELS = Ensure-Dir (Join-Path $Bundle 'models\ollama')
        $env:OLLAMA_HOST = '127.0.0.1:11555'
        $env:OLLAMA_NO_CLOUD = '1'
        $srv = Start-Process "$od\ollama.exe" -ArgumentList 'serve' -PassThru -WindowStyle Hidden
        try {
            Start-Sleep -Seconds 5
            foreach ($m in $Models) { Try-Part "model $m" { Run "$od\ollama.exe" @('pull',$m) } }
        } finally { Stop-Process -Id $srv.Id -Force -ErrorAction SilentlyContinue }
    }

    Step 'Checksums'
    Try-Part 'Checksums' {
        # Skip model blobs — Ollama verifies its own SHA256 on pull, and they're multi-GB
        $items = @()
        foreach ($d in 'installers','archives','wheels','npm-cache\_cacache\content-v2','browsers') {
            $p = Join-Path $Bundle $d
            if (Test-Path $p) { $items += Get-ChildItem $p -Recurse -File | Where-Object { $_.Extension -ne '.part' } }
        }
        if (Test-Path $Pkgs) { $items += Get-ChildItem $Pkgs -File | Where-Object { $_.Name -match '\.(conda|tar\.bz2)$' } }
        $items += Get-Item "$Bundle\conda\explicit.txt" -ErrorAction SilentlyContinue
        $items = @($items | Where-Object { $_ })
        if ($items.Count -gt 0) {
            $i = 0
            $items | ForEach-Object {
                $i++; if ($i % 50 -eq 0) { Write-Host "  hashing $i / $($items.Count)..." }
                [pscustomobject]@{ Path = $_.FullName.Substring($Bundle.Length + 1); Hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash }
            } | Export-Csv "$Bundle\manifest.csv" -NoTypeInformation
        }
        Write-Host "$($items.Count) files checksummed."
    }
}
catch {
    Write-Host "STOPPED: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

if ($Failed.Count -gt 0) {
    Write-Host "`nNOT COMPLETE. Failed: $($Failed -join ', ')" -ForegroundColor Red
    Write-Host 'Run download.bat again. Do not copy to the offline PC until it says ALL DONE.'
    exit 1
}
Write-Host "`nALL DONE. Copy the whole folder $Root to the offline PC." -ForegroundColor Green
exit 0
