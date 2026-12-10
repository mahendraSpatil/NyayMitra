<#
  NyayMitra AI node: runs Vedant's model on THIS laptop for the cloud
  backend (deploy/README.md, "Cloud backend + AI on the laptop").

    powershell -ExecutionPolicy Bypass -File D:\EDI_5\demo\start_ai_node.ps1

  1. starts llama-server (the model) on 127.0.0.1:8081, locked with a
     secret key (demo\.state\ai_node_key.txt, created on first run);
  2. opens a Cloudflare quick tunnel to it;
  3. publishes the tunnel address to branch "ai-node" (llm.json), where
     the cloud backend looks it up (LLM_DISCOVERY_URL);
  4. keeps watching: reopens the tunnel if it dies, keeps the laptop
     awake, and pings the cloud backend so its free host doesn't sleep.

  Leave the window open. Close it (or shut the laptop) and the app keeps
  working, except chat, which says the AI is offline.
#>
param(
  [string]$LlamaExe  = "D:\tools\llama\llama-server.exe",
  [string]$ModelPath = "D:\models\nyaymitra-v2.gguf",
  [int]$Port = 8081
)

$ErrorActionPreference = "Stop"
$Repo  = Split-Path -Parent $PSScriptRoot
$State = Join-Path $PSScriptRoot ".state"
if (-not (Test-Path $State)) { New-Item -ItemType Directory $State | Out-Null }
$host.UI.RawUI.WindowTitle = "NyayMitra AI node (leave open)"

function Say($m, $c = "Cyan") { Write-Host "[$(Get-Date -Format HH:mm:ss)] $m" -ForegroundColor $c }
function Fail($m) { Write-Host "ERROR: $m" -ForegroundColor Red; Read-Host "Press Enter to close"; exit 1 }

# ------------------------------------------------------------ the secret key
$KeyFile = Join-Path $State "ai_node_key.txt"
if (-not (Test-Path $KeyFile)) {
  $bytes = New-Object byte[] 32
  [System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
  [System.IO.File]::WriteAllText($KeyFile, (($bytes | ForEach-Object { $_.ToString("x2") }) -join ""))
  Say "Created a new AI key in $KeyFile - put the same value in the cloud backend's LLM_API_KEY." "Yellow"
}
$Key = (Get-Content $KeyFile -Raw).Trim()

# ------------------------------------------------------------ llama-server
function Test-Health($base) {
  try { return ((Invoke-RestMethod -Uri "$base/health" -TimeoutSec 5).status -eq "ok") } catch { return $false }
}
# True if the running llama-server accepts OUR key (and so isn't open to everyone).
function Test-Locked {
  $open = $false; $ours = $false
  try { Invoke-RestMethod -Uri "http://127.0.0.1:$Port/props" -TimeoutSec 5 | Out-Null; $open = $true } catch {}
  try { Invoke-RestMethod -Uri "http://127.0.0.1:$Port/props" -Headers @{ Authorization = "Bearer $Key" } -TimeoutSec 5 | Out-Null; $ours = $true } catch {}
  return ($ours -and -not $open)
}

if ((Test-Health "http://127.0.0.1:$Port") -and -not (Test-Locked)) {
  Say "llama-server is running without the key (started by start_demo.ps1?) - restarting it locked." "Yellow"
  Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue |
    ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
  Start-Sleep -Seconds 2
}
if (-not (Test-Health "http://127.0.0.1:$Port")) {
  if (-not (Test-Path $LlamaExe))  { Fail "llama-server not found at $LlamaExe" }
  if (-not (Test-Path $ModelPath)) { Fail "Model not found at $ModelPath" }
  Say "Starting llama-server with $([System.IO.Path]::GetFileName($ModelPath)) (loads ~4 GB)..."
  $p = Start-Process -FilePath $LlamaExe -PassThru -WindowStyle Minimized -ArgumentList @(
    "-m", "`"$ModelPath`"", "--host", "127.0.0.1", "--port", "$Port", "-c", "4096", "--api-key", $Key)
  Set-Content (Join-Path $State "llama.pid") $p.Id
  for ($i = 0; $i -lt 150 -and -not (Test-Health "http://127.0.0.1:$Port"); $i++) { Start-Sleep -Seconds 2 }
  if (-not (Test-Health "http://127.0.0.1:$Port")) { Fail "llama-server started but never became ready. Check its window." }
}
Say "Model ready on 127.0.0.1:$Port (locked with the key)." "Green"

# ------------------------------------------------------------ the tunnel
$cf = (Get-Command cloudflared -ErrorAction SilentlyContinue).Source
foreach ($c in @("C:\Program Files (x86)\cloudflared\cloudflared.exe", "C:\Program Files\cloudflared\cloudflared.exe",
                 (Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Links\cloudflared.exe"))) {
  if (-not $cf -and (Test-Path $c)) { $cf = $c }
}
if (-not $cf) { Fail "cloudflared not found. Install it: winget install -e --id Cloudflare.cloudflared" }

$script:tunnel = $null
function Start-AiTunnel {
  # Only our own cloudflared: start_demo.ps1 may run its own for the backend.
  if ($script:tunnel -and -not $script:tunnel.HasExited) { Stop-Process -Id $script:tunnel.Id -Force -ErrorAction SilentlyContinue }
  $log = Join-Path $State ("ai-tunnel-" + (Get-Date -Format "yyyyMMdd-HHmmss") + ".log")
  $script:tunnel = Start-Process -FilePath $cf -PassThru -WindowStyle Hidden -ArgumentList @(
    "tunnel", "--no-autoupdate", "--loglevel", "info", "--logfile", "`"$log`"", "--url", "http://127.0.0.1:$Port")
  Set-Content (Join-Path $State "ai-tunnel.pid") $script:tunnel.Id
  for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 1
    if (-not (Test-Path $log)) { continue }
    try {
      $fs = [System.IO.File]::Open($log, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite)
      $sr = New-Object System.IO.StreamReader($fs); $text = $sr.ReadToEnd(); $sr.Close()
      $all = [regex]::Matches($text, "https://[a-z0-9-]+\.trycloudflare\.com")
      if ($all.Count -gt 0) { return $all[$all.Count - 1].Value }
    } catch {}
  }
  return $null
}

# Same single-file branch trick as start_demo.ps1's server.json, on its own
# branch ("ai-node") so the two never overwrite each other.
function Publish-AiUrl($url) {
  $old = $ErrorActionPreference; $ErrorActionPreference = "Continue"
  $tmpIndex = Join-Path $State "publish-ai.index"
  $jsonFile = Join-Path $State "llm.json"
  Push-Location $Repo
  try {
    $stamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    [System.IO.File]::WriteAllText($jsonFile, "{`"url`": `"$url`", `"updatedAt`": `"$stamp`"}")
    $blob = (git hash-object -w "$jsonFile" | Out-String).Trim()
    if (Test-Path $tmpIndex) { Remove-Item $tmpIndex -Force }
    $env:GIT_INDEX_FILE = $tmpIndex
    git update-index --add --cacheinfo "100644,$blob,llm.json" 2>&1 | Out-Null
    $tree = (git write-tree | Out-String).Trim()
    Remove-Item Env:\GIT_INDEX_FILE
    $commit = (git commit-tree $tree -m "AI node address $stamp" | Out-String).Trim()
    if (-not $commit) { return $false }
    git push --force --quiet origin "$($commit):refs/heads/ai-node" 2>&1 | Out-Host
    return ($LASTEXITCODE -eq 0)
  } catch { return $false } finally {
    if (Test-Path Env:\GIT_INDEX_FILE) { Remove-Item Env:\GIT_INDEX_FILE }
    if (Test-Path $tmpIndex) { Remove-Item $tmpIndex -Force -ErrorAction SilentlyContinue }
    Pop-Location; $ErrorActionPreference = $old
  }
}

function Open-AndPublish {
  Say "Opening a tunnel to the model..."
  $u = Start-AiTunnel
  if (-not $u) { Say "cloudflared gave no address; will retry." "Yellow"; return $null }
  for ($i = 0; $i -lt 30 -and -not (Test-Health $u); $i++) { Start-Sleep -Seconds 2 }
  if (Publish-AiUrl $u) { Say "Published $u (the cloud backend finds it within ~2 minutes)." "Green" }
  else { Say "Could not push to GitHub (branch ai-node). Check git access; retrying later." "Yellow" }
  return $u
}

$url = Open-AndPublish

# ------------------------------------------------------------ watch
try {
  Add-Type -Namespace NyayMitraAi -Name Power -MemberDefinition '[DllImport("kernel32.dll")] public static extern uint SetThreadExecutionState(uint esFlags);'
  [NyayMitraAi.Power]::SetThreadExecutionState([uint32]2147483649) | Out-Null   # keep awake while open
} catch {}

Say "Watching. Leave this window open." "Green"
$fails = 0; $tick = 0
while ($true) {
  Start-Sleep -Seconds 30
  $tick++
  if (-not (Test-Health "http://127.0.0.1:$Port")) {
    Say "llama-server stopped - restart this script to start it again." "Yellow"
    continue
  }
  if ($url -and $script:tunnel -and -not $script:tunnel.HasExited -and (Test-Health $url)) { $fails = 0 }
  else {
    $fails++
    if ($fails -ge 3 -or -not $script:tunnel -or $script:tunnel.HasExited) {
      $new = Open-AndPublish
      if ($new) { $url = $new; $fails = 0 }
    }
  }
  # Every ~10 minutes: wake the cloud backend (free hosts sleep after 15 idle minutes).
  if ($tick % 20 -eq 0) {
    try {
      $t = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds()
      $pub = Invoke-RestMethod -Uri "https://raw.githubusercontent.com/mahendraSpatil/NyayMitra/demo-server/server.json?t=$t" -TimeoutSec 10
      if ("$($pub.url)" -notmatch "trycloudflare\.com") { Invoke-RestMethod -Uri "$($pub.url)/health" -TimeoutSec 90 | Out-Null }
    } catch {}
  }
}
