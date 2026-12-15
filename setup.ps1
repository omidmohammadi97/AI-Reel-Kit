param([switch]$Speech,[switch]$Vectors)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
if ($env:OS -ne 'Windows_NT' -or ($env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -and $env:PROCESSOR_ARCHITEW6432 -ne 'AMD64')) {throw 'Use 64-bit Windows on Intel or AMD.'}
$bin=Join-Path $PSScriptRoot '.editor\runtime'
New-Item -ItemType Directory -Force $bin | Out-Null
$uv=Join-Path $bin 'uv.exe'
if (!(Test-Path $uv)) {
 $existing=Get-Command uv.exe -ErrorAction SilentlyContinue
 if ($existing) {$uv=$existing.Source}
 else {
  $archive=Join-Path $bin 'uv.zip'
  [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12
  Invoke-WebRequest -UseBasicParsing -Uri 'https://github.com/astral-sh/uv/releases/download/0.11.19/uv-x86_64-pc-windows-msvc.zip' -OutFile $archive
  if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne '1665fc8e37b5d70a134820d6d7891747471a2ac8bc940ee7af0b69fd03b28d61') {throw 'uv checksum mismatch. Stop.'}
  Expand-Archive -LiteralPath $archive -DestinationPath $bin -Force
 }
}
$env:UV_SYSTEM_CERTS='true'
$env:UV_LINK_MODE='copy'
$py=Join-Path $bin 'env\Scripts\python.exe'
if (!(Test-Path $py)){
 & $uv venv --python 3.12 (Join-Path $bin 'env')
 if ($LASTEXITCODE) {throw 'Python setup failed. Check connectivity, clock and disk space.'}
}
if ($Speech) { & $uv pip install --python $py -r .editor/requirements.txt }
else { & $uv pip install --python $py 'imageio-ffmpeg>=0.6.0,<1' }
if ($LASTEXITCODE) {throw 'Dependency installation failed. Retry after checking network and system time.'}
if ($Vectors) {
 & $uv pip install --python $py 'resvg-py==0.5.0'
 if ($LASTEXITCODE) {throw 'SVG support failed. Use PNG or retry setup with -Vectors.'}
}
& $py -X utf8 .editor/engine/reel.py doctor
if ($LASTEXITCODE) {throw 'Run diagnostics before processing media.'}
