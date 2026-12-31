# Tum hatti bastan calistirir:  powershell -ExecutionPolicy Bypass -File .\calistir.ps1
$ErrorActionPreference = "Stop"
function calis { docker compose @args; if ($LASTEXITCODE -ne 0) { throw "docker compose $args basarisiz" } }
if (-not (Test-Path .env)) { Copy-Item .env.ornek .env }
calis --profile arac build
calis run --rm egitim python src/veri.py
calis run --rm egitim python src/egit.py
calis run --rm olcum --duzey E
Remove-Item sonuclar\istasyon.csv, sonuclar\telemetri.jsonl -ErrorAction SilentlyContinue
calis up -d --force-recreate mqtt kenar piston pano
Start-Sleep 5
# hata senaryolari (v1)
calis run --rm konveyor --ariza yok gurultu bulanik karanlik donmus kayip ood gecikme kopma
# bant hizi taramasi
calis run --rm konveyor --hiz 0.2 1 3 10 30
# guncelleme -> ayni deney -> geri alma
calis run --rm --entrypoint python konveyor src/model_yonet.py v2
calis run --rm konveyor --ariza yok gurultu
calis run --rm --entrypoint python konveyor src/model_yonet.py v1
calis run --rm egitim python src/grafik.py
Write-Host "Bitti. Sonuclar: .\sonuclar   Pano: http://localhost:8080"
