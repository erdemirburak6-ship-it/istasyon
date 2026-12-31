# Sanal görsel ayıklama istasyonu (MKM5120 Final, Seçenek A)

```
konveyör+kamera ──görüntü(MQTT)──> kenar (sanal RPi: 1 CPU, 512 MB) ──karar──> sanal piston
   Poisson varış, bütçe d/v          önişleme → int8 model → güvenli karar         zamanında "ok" yoksa iter
                                            └────────── telemetri ──> pano (http://localhost:8080)
```

## 1. Kurulum ve veri
1. Docker Desktop (WSL2) kurun ve açın.
2. Kaggle'dan *"real-life industrial dataset of casting product"* (ravirajsinh45) veri kümesini indirin.
3. **512x512** klasörünü şu hale getirin: `data/casting_512x512/def_front` ve `data/casting_512x512/ok_front`.
   300x300 sürümünü kullanmayın: çoğaltılmış görüntüler eğitim ve teste birlikte düşebilir.
   Veri kümesinin lisansını ve kaynağını raporda belirtin.

## 2. Tek komut
```powershell
powershell -ExecutionPolicy Bypass -File .\calistir.ps1
```
Sırasıyla: imajlar → sızıntısız bölme → eğitim + optimizasyon → ölçüm (E) → istasyon →
hata senaryoları → hız taraması → model güncelleme/geri alma → grafikler.

**Ö ölçümü** (Windows'ta doğrudan; Python 3.13, prize takılı, yüksek performans):
```powershell
pip install -r requirements-kenar.txt psutil
python src\olcum.py --duzey O
docker compose run --rm egitim python src/grafik.py
```

## 3. Çıktılar (`sonuclar/`)
| Dosya | İçerik | Rapor bölümü |
|---|---|---|
| `veri_ozeti.json` | sınıf sayıları, gruplar, bölme | Veri |
| `model_karsilastirma.csv` | F1, duyarlılık, maliyet, boyut, MAC; temiz + 4 bozulma | Optimizasyon, Sağlamlık |
| `olcum_E.csv`, `olcum_O.csv` | aşama bazında ort/p50/p95, 3 tekrar, bellek, enerji (T) | Deneysel sonuçlar |
| `istasyon.csv` | hata senaryoları ve bant hızı: kaçan parça, maliyet, gecikme (E) | Sağlamlık, zaman bütçesi |
| `telemetri.jsonl`, `*.png` | izleme kaydı ve grafikler | İzleme |

`istasyon.csv` içindeki `iletim` = kamera yayını → kenar (MQTT), `uctan_uca` = yakalama anı → karar pistonda.

## 4. Optimizasyon teknikleri
- **Bilgi damıtma** (Edge Impulse dışı): geniş öğretmen → küçük öğrenci.
- **Yapısal kanal budama** (Edge Impulse dışı): L1 normu küçük filtrelerin %40'ı atılır, ince ayar yapılır.
- **Int8 eğitim sonrası nicemleme**: her model float32 ve int8 olarak karşılaştırılır.

`v1` = temel int8, `v2` = damıtılmış + budanmış int8. Elle güncelleme/geri alma:
```powershell
docker compose run --rm --entrypoint python konveyor src/model_yonet.py v2
docker compose run --rm --entrypoint python konveyor src/model_yonet.py v1
```

## 5. Güvenli davranış ve hata enjeksiyonu
Parça yalnızca zamanında `ok` kararı gelirse geçer. Belirsiz tahmin, donmuş kamera, giriş istatistiği
sınır dışı, geç veya kayıp karar → parça ayrılır.
Senaryolar: `gurultu bulanik karanlik donmus kayip ood gecikme kopma`
(`docker compose run --rm konveyor --ariza donmus`). `kopma`, piston tarafında karar kaybını benzetir;
gerçek aracı kesintisini demoda `docker compose stop mqtt` ile gösterebilirsiniz (öncesinde deneyin).

Her arızada "0 kusurlu geçti" sonucu tek başına başarı değildir: her şey atılıyorsa sağlam parça kaybı
(`saglam_atilan`, `supheli_orani`) ile birlikte yorumlayın.

## 6. Tehdit analizi
| Tehdit | Önlem (bu depoda) | Kalan risk |
|---|---|---|
| Açık MQTT aracısı | parola zorunlu, aracı portu dışarı açılmıyor | TLS yok, tek ortak kullanıcı |
| Model dosyasının değiştirilmesi | SHA-256 doğrulaması, reddedilince eski model kalır | manifest imzalı değil |
| Sahte/tekrarlanan sensör verisi | donmuş kare ve giriş istatistiği kontrolü | ikna edici sahte görüntü yakalanmaz |
| Panoya yetkisiz erişim | yalnız 127.0.0.1 | kimlik doğrulama yok |

## 7. Edge Impulse adımları (elle yapılmalı)
1. Yeni görüntü projesi açın. `veri.py` çalıştıktan sonra `data/edge_impulse/training` ve `testing`
   klasörlerini yükleyin (etiket dosya adından alınır; bölme Python ile aynıdır).
2. Impulse: 96x96, gri, Image DSP bloğu + sınıflandırma (veya transfer öğrenme).
3. float32 / int8 ve EON Compiler açık/kapalı sonuçlarını kaydedin (düzey T).
4. Hedef olarak en az Cortex-M4F 80 MHz, Cortex-M7 (veya ESP32-S3) ve Raspberry Pi 4 seçip
   gecikme/RAM/flash tahminlerini tabloya yazın.
5. "Upload your model" ile `models/budanmis_int8.tflite` yükleyip aynı tahminleri alın.
6. Proje kimliğini rapora ekleyin.

Enerji hesabındaki 4000 mW (`config.json`) bir **varsayımdır**; seçtiğiniz hedefin veri sayfasından
kaynaklı değerle değiştirin.

## 8. Benzetim–gerçek farkı (raporda tartışın)
Aktarılabilir: model doğruluğu (aynı görüntü koşullarında), karar mantığı, model boyutu, MAC.
Aktarılamaz: gecikme ve enerji (x86 ≠ ARM; int8 x86'da float32'den yavaş çıkabilir), kamera pozlaması,
hareket bulanıklığı, aydınlatma, piston mekanik gecikmesi, ağ davranışı.
Gerçek donanımda: hedef kartta gecikme/güç ölçümü, yerinde toplanan görüntülerle yeniden doğrulama ve
eşik ayarı, piston tepki süresinin zaman bütçesinden düşülmesi.

## 9. Demo videosu (3–5 dk)
Pano açık → normal koşu → `donmus` veya `ood` senaryosu → `v2` güncelleme → `v1` geri alma →
`istasyon.csv` ve grafikler.

## 10. Yapay zekâ kullanımı
Kod iskeleti ve belgeler üretken yapay zekâ (Claude) yardımıyla hazırlanmıştır; bunu raporda beyan edin.
Ölçümleri ve gösterimleri grubun kendisi yapmalıdır.

## 11. Docker olmadan çalıştırma
Python 3.13 (64 bit) yeterlidir. Klasörü kısa bir yola koyun (ör. `C:\istasyon`), veriyi 1. bölümdeki
gibi yerleştirin ve çalıştırın:
```powershell
powershell -ExecutionPolicy Bypass -File .\calistir_dockersiz.ps1
```
MQTT aracısı Python'dur (`src/araci.py`). Sanal hedefte kenar süreci tek çekirdeğe sabitlenir.
**Raporda belirtin:** bellek sınırı uygulanmaz, konteyner yalıtımı yoktur. Gecikmeler kendi bilgisayarınızda
ölçüldüğü için **Ö** düzeyindedir; "kısıtlı Docker konteyneri" sonucu diye yazmayın. Docker yerine bu yolu
kullanma gerekçenizi yazın ve kabul edilip edilmeyeceğini ders sorumlusuna sorun.
`istasyon.csv` sonuçları benzetim (E) düzeyindedir.
