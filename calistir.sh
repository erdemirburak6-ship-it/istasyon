#!/usr/bin/env bash
# Codespaces / Linux:  bash calistir.sh
set -euo pipefail
cd "$(dirname "$0")"
[ -f .env ] || cp .env.ornek .env
mkdir -p data models sonuclar
c() { docker compose "$@"; }
c --profile arac build
c run --rm egitim python src/veri.py
c run --rm egitim python src/egit.py
c run --rm olcum --duzey E
rm -f sonuclar/istasyon.csv sonuclar/telemetri.jsonl
c up -d --force-recreate mqtt kenar piston pano
sleep 5
c run --rm konveyor --ariza yok gurultu bulanik karanlik donmus kayip ood gecikme kopma
c run --rm konveyor --hiz 0.2 1 3 10 30
c run --rm --entrypoint python konveyor src/model_yonet.py v2
c run --rm konveyor --ariza yok gurultu
c run --rm --entrypoint python konveyor src/model_yonet.py v1
c run --rm egitim python src/grafik.py
zip -qr teslim_sonuclar.zip sonuclar models
echo "Bitti. teslim_sonuclar.zip dosyasini indirin. Pano: PORTS sekmesi, 8080"
