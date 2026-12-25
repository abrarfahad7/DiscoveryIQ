# Windows user installation. See docs/local.md for prerequisites.
param([ValidateSet('Start','Stop','Status','ConfigureTMDB')][string]$Action='Start')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot
$homeDir = Join-Path $env:LOCALAPPDATA 'DiscoverIQ'
$pg = Join-Path $homeDir 'pgdata'
$tools = Join-Path (Split-Path $root) '.tools'
$env:Path = "$tools\pgsql\bin;$tools\jdk21.0.13_1\bin;$env:Path"
$python = Join-Path $tools 'py\Scripts\python.exe'
$api = 'http://127.0.0.1:5173'
$encoder = 'http://127.0.0.1:8001'
$env:POSTGRES_USER = 'discover'
$env:POSTGRES_DB = 'discoveriq'
$env:DB_PORT = '55439'
$env:DISCOVER_CACHE = Join-Path $homeDir 'index'
$env:PYTHONUTF8 = '1'
$env:OMP_NUM_THREADS = '4'

function Test-Endpoint([string]$Url) {
    try {
        $response = Invoke-RestMethod -Uri $Url -TimeoutSec 3
        return $null -ne $response
    } catch { return $false }
}

function Wait-Endpoint([string]$Url, [int]$Attempts) {
    for ($n=0; $n -lt $Attempts; $n++) {
        if (Test-Endpoint $Url) { return $true }
        Start-Sleep -Seconds 1
    }
    return $false
}

function Stop-LocalComponent([string]$Name, [string]$Match) {
    $file = Join-Path $homeDir "$Name.pid"
    if (Test-Path $file) {
        $processId = [int](Get-Content $file)
        $instance = Get-CimInstance Win32_Process -Filter "ProcessId=$processId"
        if ($instance -and $instance.CommandLine -like $Match) {
            $children = Get-CimInstance Win32_Process -Filter "ParentProcessId=$processId"
            foreach ($child in $children) {
                if ($child.CommandLine -like $Match) { Stop-Process -Id $child.ProcessId }
            }
            if (Get-Process -Id $processId -ErrorAction SilentlyContinue) {
                Stop-Process -Id $processId
            }
        }
    }
}

if ($Action -eq 'Status') {
    Write-Host "DiscoverIQ $api" (Test-Endpoint "$api/api/genres")
    Write-Host 'Semantic search' (Test-Endpoint "$encoder/health")
    return
}
if ($Action -eq 'Stop') {
    Stop-LocalComponent 'ollama' '*ollama.exe*serve*'
    Stop-LocalComponent 'encoder' '*uvicorn discoveriq.semantic:app*'
    Stop-LocalComponent 'web' '*-jar app.jar --server.port=5173*'
    pg_ctl -D $pg status | Out-Null
    if ($LASTEXITCODE -eq 0) { pg_ctl -D $pg -m fast stop }
    return
}
$tokenFile = Join-Path $homeDir 'tmdb.dpapi'
function Protect-LocalToken([Security.SecureString]$Value) {
    $bytes = [Text.Encoding]::Unicode.GetBytes(([PSCredential]::new('tmdb',$Value)).GetNetworkCredential().Password)
    try {
        $cipher = [Security.Cryptography.ProtectedData]::Protect($bytes, $null, 'CurrentUser')
        return [BitConverter]::ToString($cipher).Replace('-', '').ToLowerInvariant()
    } finally {
        [Array]::Clear($bytes, 0, $bytes.Length)
    }
}

function Unprotect-LocalToken([string]$Hex) {
    if ($Hex -notmatch '^(?:[0-9a-f]{2})+$') { throw 'Invalid credential file. Run ConfigureTMDB again.' }
    $cipher = [byte[]]::new($Hex.Length / 2)
    for ($i = 0; $i -lt $cipher.Length; $i++) {
        $cipher[$i] = [Convert]::ToByte($Hex.Substring(2 * $i, 2), 16)
    }
    $bytes = [Security.Cryptography.ProtectedData]::Unprotect($cipher, $null, 'CurrentUser')
    try { return [Text.Encoding]::Unicode.GetString($bytes).Trim() }
    finally { [Array]::Clear($bytes, 0, $bytes.Length) }
}

if ($Action -eq 'ConfigureTMDB' -or (Test-Path $tokenFile)) {
    if ($PSVersionTable.PSEdition -eq 'Desktop') { Add-Type -AssemblyName System.Security }
    else { Add-Type -AssemblyName System.Security.Cryptography.ProtectedData }
}
if ($Action -eq 'ConfigureTMDB') {
    # Check user-scoped encryption before requesting a real credential.
    $probe = [Security.SecureString]::new()
    $probe.AppendChar('x')
    if ((Unprotect-LocalToken (Protect-LocalToken $probe)) -ne 'x') {
        throw 'Windows credential encryption is unavailable.'
    }
    $secret = Read-Host 'Paste the TMDB API Read Access Token (input hidden)' -AsSecureString
    if ($secret.Length -eq 0) { throw 'No token provided.' }
    $headers = @{Authorization='Bearer ' + ([PSCredential]::new('tmdb',$secret)).GetNetworkCredential().Password.Trim()}
    try {
        $check = Invoke-RestMethod -Uri 'https://api.themoviedb.org/3/authentication' -Headers $headers -TimeoutSec 12
        if (!$check.success) { throw 'Token rejected.' }
    } catch {
        throw 'Could not validate the token. Check the API Read Access Token and your connection. No changes saved.'
    } finally {
        $headers.Clear()
    }
    $encrypted = Protect-LocalToken $secret
    $secret.Dispose()
    Set-Content -LiteralPath $tokenFile -Value $encrypted -Encoding ASCII
    $null = Unprotect-LocalToken (Get-Content -LiteralPath $tokenFile)
    Stop-LocalComponent 'web' '*-jar app.jar --server.port=5173*'
    Start-Sleep -Seconds 2
}
$env:POSTGRES_PASSWORD = Get-Content "$homeDir\pgpass-local"
try {
    pg_ctl -D $pg status | Out-Null
    if ($LASTEXITCODE -ne 0) {
        pg_ctl -D $pg -l "$homeDir\pg.log" -o '-p 55439' start
        if ($LASTEXITCODE -ne 0) { throw 'PostgreSQL failed to start' }
    }
    if (!(Test-Endpoint "$api/api/genres")) {
        if (Test-Path $tokenFile) {
            $env:TMDB_READ_TOKEN = Unprotect-LocalToken (Get-Content -LiteralPath $tokenFile)
        }
        $web = Start-Process java -WindowStyle Hidden -WorkingDirectory $homeDir -ArgumentList '-jar','app.jar','--server.port=5173' -PassThru -RedirectStandardOutput "$homeDir\web.log" -RedirectStandardError "$homeDir\web.err"
        Remove-Item Env:TMDB_READ_TOKEN -ErrorAction SilentlyContinue
        $web.Id | Set-Content "$homeDir\web.pid"
        if (!(Wait-Endpoint "$api/api/genres" 45)) { throw "Check $homeDir\web.log" }
    }
    if (Test-Path $tokenFile) {
        try {
            $env:TMDB_READ_TOKEN = Unprotect-LocalToken (Get-Content -LiteralPath $tokenFile)
            Push-Location "$root\recommendations"
            try {
                & $python -m discoveriq.releases --daily 2> "$homeDir\charts.log"
                if ($LASTEXITCODE) { Write-Warning 'Keeping previous movie charts.' }
            } finally { Pop-Location }
        } catch { Write-Warning 'Keeping previous movie charts.' }
        finally { Remove-Item Env:TMDB_READ_TOKEN -ErrorAction SilentlyContinue }
    }
    Write-Host "DiscoverIQ is running at $api"
    if (Test-Path "$tools\ollama\ollama.exe") {
        $env:OLLAMA_HOST = '127.0.0.1:11434'
        $env:OLLAMA_NO_CLOUD = '1'
        $env:OLLAMA_MODELS = "$homeDir\models"
        if (!(Test-Endpoint 'http://127.0.0.1:11434/api/version')) {
            $engine = Start-Process "$tools\ollama\ollama.exe" -WindowStyle Hidden -ArgumentList 'serve' -PassThru -RedirectStandardError "$homeDir\ollama.log"
            $engine.Id | Set-Content "$homeDir\ollama.pid"
        }
        $env:LOCAL_CHAT = '1'
    }
    if (!(Test-Endpoint "$encoder/health")) {
        if (Test-Path $tokenFile) {
            $env:TMDB_READ_TOKEN = Unprotect-LocalToken (Get-Content -LiteralPath $tokenFile)
        }
        $service = Start-Process $python -WindowStyle Hidden -WorkingDirectory "$root\recommendations" -ArgumentList '-m','uvicorn','discoveriq.semantic:app','--port','8001','--no-access-log' -PassThru -RedirectStandardError "$homeDir\encoder.log"
        $service.Id | Set-Content "$homeDir\encoder.pid"
        if (!(Wait-Endpoint "$encoder/health" 1200)) { throw "Check $homeDir\encoder.log" }
    }
    Write-Host 'Semantic search ready'
} finally {
    Remove-Item Env:TMDB_READ_TOKEN -ErrorAction SilentlyContinue
    Remove-Item Env:POSTGRES_PASSWORD -ErrorAction SilentlyContinue
}
