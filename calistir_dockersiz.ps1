# Docker olmadan:  powershell -ExecutionPolicy Bypass -File .\calistir_dockersiz.ps1
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PYTHONUTF8 = "1"; $env:PYTHONUNBUFFERED = "1"
$env:MQTT_HOST = "127.0.0.1"; $env:MQTT_USER = "istasyon"; $env:MQTT_PASS = "degistirin-123"

$py = ".\.venv\Scripts\python.exe"
function calis { & $py @args; if ($LASTEXITCODE -ne 0) { throw "python $args basarisiz" } }

if (-not (Test-Path $py)) {
  py -3.13 -m venv .venv
  if ($LASTEXITCODE -ne 0) { throw "Python 3.13 bulunamadi (python.org'dan 64 bit kurun)" }
}
calis -m pip install -r requirements-dockersiz.txt
calis src\veri.py
calis src\egit.py
calis src\olcum.py --duzey O

New-Item -ItemType Directory -Force sonuclar | Out-Null
Remove-Item sonuclar\istasyon.csv, sonuclar\telemetri.jsonl -ErrorAction SilentlyContinue
$surecler = @()
try {
  $surecler += Start-Process $py "src\araci.py" -PassThru -NoNewWindow
  Start-Sleep 5
  $env:CEKIRDEK = "1"
  $surecler += Start-Process $py "src\kenar.py" -PassThru -NoNewWindow
  Remove-Item Env:CEKIRDEK
  $surecler += Start-Process $py "src\piston.py" -PassThru -NoNewWindow
  $surecler += Start-Process $py "src\pano.py" -PassThru -NoNewWindow
  Start-Sleep 8
  Start-Process "http://localhost:8080"

  calis src\konveyor.py --ariza yok gurultu bulanik karanlik donmus kayip ood gecikme kopma
  calis src\konveyor.py --hiz 0.2 1 3 10 30
  calis src\model_yonet.py v2
  calis src\konveyor.py --ariza yok gurultu
  calis src\model_yonet.py v1
  calis src\grafik.py
  Read-Host "Bitti. Pano http://localhost:8080 acik; kapatmak icin Enter"
}
finally {
  $surecler | ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
}
