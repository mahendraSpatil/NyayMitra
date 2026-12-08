<#
  Points every installed NyayMitra app at the cloud server (deploy/), by
  publishing its address to branch "demo-server" (server.json), where the
  app looks the server up. Run on the laptop after the VM is set up:

    powershell -ExecutionPolicy Bypass -File D:\EDI_5\demo\use_cloud_server.ps1 -Url https://nyaymitra.centralindia.cloudapp.azure.com

  Afterwards start_demo.ps1 leaves phones on the cloud while it is up
  (add -Publish there to move them back to the laptop).
#>
param([Parameter(Mandatory = $true)][string]$Url)

$ErrorActionPreference = "Stop"
$Repo  = Split-Path -Parent $PSScriptRoot
$State = Join-Path $PSScriptRoot ".state"
if (-not (Test-Path $State)) { New-Item -ItemType Directory $State | Out-Null }
$Url = $Url.Trim().TrimEnd("/")
if ($Url -notmatch "^https://") { Write-Host "Use the https:// address." -ForegroundColor Red; exit 1 }

try {
  $h = Invoke-RestMethod -Uri "$Url/health" -TimeoutSec 20
  Write-Host "Server answers: status=$($h.status) llm=$($h.llm)"
} catch {
  Write-Host "$Url/health does not answer. Start the VM first (Azure portal -> VM -> Start)." -ForegroundColor Red
  exit 1
}

# Same as in start_demo.ps1.
function Publish-ServerUrl($url) {
  $old = $ErrorActionPreference
  $ErrorActionPreference = "Continue"
  $tmpIndex = Join-Path $State "publish.index"
  $jsonFile = Join-Path $State "server.json"
  Push-Location $Repo
  try {
    $stamp = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    $json = "{`"url`": `"$url`", `"updatedAt`": `"$stamp`"}"
    [System.IO.File]::WriteAllText($jsonFile, $json)
    $blob = (git hash-object -w "$jsonFile" | Out-String).Trim()
    if (Test-Path $tmpIndex) { Remove-Item $tmpIndex -Force }
    $env:GIT_INDEX_FILE = $tmpIndex
    git update-index --add --cacheinfo "100644,$blob,server.json" 2>&1 | Out-Null
    $tree = (git write-tree | Out-String).Trim()
    Remove-Item Env:\GIT_INDEX_FILE
    $commit = (git commit-tree $tree -m "Demo server address $stamp" | Out-String).Trim()
    if (-not $commit) { return $false }
    git push --force --quiet origin "$($commit):refs/heads/demo-server" 2>&1 | Out-Host
    return ($LASTEXITCODE -eq 0)
  } catch {
    return $false
  } finally {
    if (Test-Path Env:\GIT_INDEX_FILE) { Remove-Item Env:\GIT_INDEX_FILE }
    if (Test-Path $tmpIndex) { Remove-Item $tmpIndex -Force -ErrorAction SilentlyContinue }
    Pop-Location
    $ErrorActionPreference = $old
  }
}

if (Publish-ServerUrl $Url) {
  Write-Host "Published $Url - installed apps switch to it within a minute." -ForegroundColor Green
} else {
  Write-Host "git push failed: check that this laptop can push to GitHub." -ForegroundColor Red
  exit 1
}
