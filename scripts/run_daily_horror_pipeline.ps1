# Automated Daily Horror Pipeline Runner (YouTube Shorts + Facebook Reels Scheduled + Instagram Immediate 1080p)
$ErrorActionPreference = "Continue"
$Root = "D:\Project\Content-Creator-Agents"
Set-Location $Root

# Always generate strictly via Cloud AI (Cloudflare FLUX.2 / Gemini) locked to config/hero_ref.png (never local SD anime)
$env:YT_VISUAL_BACKEND = "twin_only"
$env:REQUIRE_AI_VISUALS = "1"

$Py = Join-Path $Root ".venv\Scripts\python.exe"
$LogDir = Join-Path $Root "output\analytics"
New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
$LogFile = Join-Path $LogDir "daily_horror_runner.log"

$Stamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -Path $LogFile -Value "=== [$Stamp] Starting automated daily horror pipeline ==="

& $Py -m src.yt_studio.channel_monitor --auto-reply *>> $LogFile
& $Py -m src.yt_studio.team_runner --format short --scout --publish scheduled --platforms all *>> $LogFile

$EndStamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
Add-Content -Path $LogFile -Value "=== [$EndStamp] Completed daily run (Exit=$LASTEXITCODE) ==="
