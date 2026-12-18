# Tavernlight setup helper. Run by TavernlightSetup.exe; safe to run again.
# Finds Python, builds Tavernlight's private Python environment, installs its
# packages, and downloads the AI models with Ollama.
param([Parameter(Mandatory = $true)][string]$InstallDir)

$ErrorActionPreference = 'Continue'  # native tools write progress to stderr; exit codes are checked instead
$Host.UI.RawUI.WindowTitle = 'Tavernlight setup'
$App = Join-Path $InstallDir 'app'
$Venv = Join-Path $InstallDir 'venv'
$Log = Join-Path $InstallDir 'data\logs\setup.log'
New-Item -ItemType Directory -Force -Path (Split-Path $Log) | Out-Null
Start-Transcript -Path $Log -Append | Out-Null

function Say([string]$Text, [string]$Color = 'Gray') { Write-Host $Text -ForegroundColor $Color }
function Fail([string]$Text) {
    Say ''
    Say $Text 'Red'
    Say ''
    Say "Setup log: $Log" 'DarkGray'
    Stop-Transcript | Out-Null
    Read-Host 'Press Enter to close'
    exit 1
}

Say ''
Say '  Tavernlight setup' 'Yellow'
Say '  ------------------' 'Yellow'
Say ''

# 1. Python 3.11 to 3.14 ------------------------------------------------------
Say '[1/5] Looking for Python 3.11 to 3.14...' 'Cyan'
function Get-PyVersion([string]$Exe) {
    try {
        $v = & $Exe -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $v) { return $v.Trim() }
    } catch {}
    return $null
}
$Supported = @('3.14', '3.13', '3.12', '3.11')
$Python = $null
$Candidates = New-Object System.Collections.Generic.List[string]
if (Get-Command py -ErrorAction SilentlyContinue) {
    foreach ($v in $Supported) {
        try {
            $exe = & py "-$v" -c 'import sys; print(sys.executable)' 2>$null
            if ($LASTEXITCODE -eq 0 -and $exe) { $Candidates.Add($exe.Trim()) }
        } catch {}
    }
}
foreach ($cmd in (Get-Command python -All -ErrorAction SilentlyContinue)) {
    if ($cmd.Source -notlike '*WindowsApps*') { $Candidates.Add($cmd.Source) }
}
foreach ($dir in (Get-ChildItem "$env:LOCALAPPDATA\Programs\Python\Python3*", "$env:ProgramFiles\Python3*" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending)) {
    $Candidates.Add((Join-Path $dir.FullName 'python.exe'))
}
foreach ($exe in $Candidates) {
    if (-not (Test-Path $exe)) { continue }
    $v = Get-PyVersion $exe
    if ($v -and ($Supported -contains $v)) { $Python = $exe; break }
}
if (-not $Python) {
    Fail ("Tavernlight needs Python 3.11, 3.12, 3.13 or 3.14, and none was found.`n" +
          "Install it from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'),`n" +
          "then run TavernlightSetup.exe again.")
}
Say "      Using Python $(Get-PyVersion $Python) at $Python" 'Green'

# 2. Private Python environment ----------------------------------------------
Say '[2/5] Preparing Tavernlight''s own Python environment...' 'Cyan'
$VenvPython = Join-Path $Venv 'Scripts\python.exe'
if ((Test-Path $VenvPython) -and -not (Get-PyVersion $VenvPython)) {
    Say '      The old environment is broken; rebuilding it.' 'Yellow'
    Remove-Item -Recurse -Force $Venv
}
if (-not (Test-Path $VenvPython)) {
    & $Python -m venv $Venv
    if ($LASTEXITCODE -ne 0) { Fail 'Could not create the Python environment.' }
}
Say '      Done.' 'Green'

# 3. Packages -----------------------------------------------------------------
Say '[3/5] Installing Tavernlight''s packages (about a minute the first time)...' 'Cyan'
& $VenvPython -m pip install --disable-pip-version-check --no-input --quiet -r (Join-Path $App 'requirements.txt')
if ($LASTEXITCODE -ne 0) { Fail 'Installing packages failed. Check your internet connection and run setup again.' }
& $VenvPython -c 'import fastapi, uvicorn, sqlmodel, pypdf, pydantic_settings'
if ($LASTEXITCODE -ne 0) { Fail 'The packages installed but would not load.' }
Say '      Done.' 'Green'

# 4. Voice add-on (optional) ------------------------------------------------------
Say '[4/5] Adding the Game Master''s voice (optional)...' 'Cyan'
& $VenvPython -m pip install --disable-pip-version-check --no-input --quiet -r (Join-Path $App 'requirements-voice.txt')
if ($LASTEXITCODE -eq 0) {
    Say '      Done. Turn it on with the speaker button in the game.' 'Green'
} else {
    Say '      The voice add-on could not be installed. The game works fine without it.' 'Yellow'
}

# 5. AI models ----------------------------------------------------------------
Say '[5/5] Checking Ollama and the AI models...' 'Cyan'
$Ollama = (Get-Command ollama -ErrorAction SilentlyContinue | Select-Object -First 1).Source
if (-not $Ollama) {
    $guess = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
    if (Test-Path $guess) { $Ollama = $guess }
}
if (-not $Ollama) {
    Say '      Ollama was not found. Tavernlight is installed, but it needs Ollama to run' 'Yellow'
    Say '      the Game Master. Install it from https://ollama.com, then run setup again.' 'Yellow'
} else {
    $have = (& $Ollama list 2>$null) -join "`n"
    if ($LASTEXITCODE -ne 0) {
        Say '      Ollama is installed but not running. Start Ollama, then run setup again' 'Yellow'
        Say '      to download the models (or Tavernlight will tell you what is missing).' 'Yellow'
    } else {
        foreach ($model in @('qwen2.5:14b', 'nomic-embed-text')) {
            if ($have -match [regex]::Escape($model)) {
                Say "      $model is already downloaded." 'Green'
            } else {
                Say "      Downloading $model (this can take a while)..." 'Gray'
                & $Ollama pull $model
                if ($LASTEXITCODE -ne 0) { Say "      Could not download $model. You can retry later." 'Yellow' }
            }
        }
    }
}

Say ''
Say '  Tavernlight is ready. Look for the gold d20 on your desktop.' 'Yellow'
Say ''
Stop-Transcript | Out-Null
Start-Sleep -Seconds 3
exit 0
