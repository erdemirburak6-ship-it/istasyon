#!/usr/bin/env bash
# Tek komut: veri zip'ini bulur, acar, her seyi calistirir ve ciktiyi kayit.txt dosyasina yazar.
cd "$(dirname "$0")"
exec > >(tee ../kayit.txt) 2>&1
command -v docker >/dev/null || { echo "HATA: Docker yok. Codespace'i 'Blank' sablonuyla acin."; exit 1; }
mkdir -p data
if [ -z "$(find data -type d -name def_front -not -path 'data/sentetik/*' | head -1)" ]; then
  bulundu=""
  for z in ../*.zip data/*.zip; do
    [ -f "$z" ] || continue
    if unzip -l "$z" 2>/dev/null | grep def_front >/dev/null; then bulundu="$z"; break; fi
  done
  [ -n "$bulundu" ] || { echo "HATA: Kaggle veri zip'i bulunamadi. Sol listeye surukleyin, yukleme bitince tekrar deneyin."; exit 1; }
  echo "Veri aciliyor: $bulundu"
  unzip -q -o "$bulundu" -d data || { echo "HATA: zip acilamadi (yukleme yarim kalmis olabilir)."; exit 1; }
fi
bash calistir.sh && echo "TAMAMLANDI" || echo "HATA: kayit.txt dosyasini gonderin."
