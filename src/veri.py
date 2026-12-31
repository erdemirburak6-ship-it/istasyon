"""Veri hazırlama: tarama, sızıntısız (grup temelli) bölme, bozulmuş test kümeleri."""
import argparse, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from ortak import KOK, AYAR, BOYUT, SONUC, kucult

ISLENMIS = KOK / "data" / "islenmis.npz"


def sentetik_uret(hedef, n=600, tohum=0):
    """YALNIZ BORU HATTI TESTİ İÇİN yapay döküm görüntüsü. Sonuçları rapora konmaz."""
    r = np.random.default_rng(tohum)
    for sinif in ("ok_front", "def_front"):
        (hedef / sinif).mkdir(parents=True, exist_ok=True)
        for i in range(n // 2):
            img = Image.new("L", (256, 256), int(r.integers(150, 190)))
            d = ImageDraw.Draw(img)
            cx, cy, R = 128 + r.integers(-8, 9), 128 + r.integers(-8, 9), r.integers(95, 112)
            d.ellipse([cx - R, cy - R, cx + R, cy + R], fill=int(r.integers(95, 125)))
            d.ellipse([cx - 30, cy - 30, cx + 30, cy + 30], fill=int(r.integers(40, 70)))
            if sinif == "def_front":
                for _ in range(r.integers(1, 4)):
                    a, m, k = r.uniform(0, 6.28), r.uniform(45, 85), r.integers(5, 13)
                    x, y = cx + m * np.cos(a), cy + m * np.sin(a)
                    d.ellipse([x - k, y - k, x + k, y + k], fill=int(r.integers(20, 60)))
            a = np.asarray(img, np.float32) + r.normal(0, 6, (256, 256))
            Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).save(hedef / sinif / f"{i:04d}.png")


def klasor_bul(kok):
    """ok_front/def_front çiftini bulur; 512x512 (çoğaltılmamış) sürümü tercih eder."""
    adaylar = [p.parent for p in kok.rglob("def_front") if (p.parent / "ok_front").is_dir()]
    if not adaylar:
        raise SystemExit(f"{kok} altında ok_front/def_front klasörleri yok. README'deki veri adımına bakın.")
    return sorted(adaylar, key=lambda p: ("512" not in str(p), "sentetik" in str(p), str(p)))[0]


def gruplar(X, esik):
    """Neredeyse aynı görüntüleri (kopya, 90° döndürülmüş, aynalanmış) aynı gruba koyar.

    Ölçüt: 32x32'ye küçültülmüş, parlaklığı sıfırlanmış görüntülerin ortalama mutlak farkı.
    Parçalar birbirine çok benzediği için eşik bilerek sıkıdır.
    """
    K = np.stack([np.asarray(Image.fromarray(x).resize((32, 32), Image.BOX), np.float32) for x in X])
    K -= K.mean((1, 2), keepdims=True)
    D = K.reshape(len(X), -1)
    ata = list(range(len(X)))
    def kok(i):
        while ata[i] != i:
            ata[i] = ata[ata[i]]
            i = ata[i]
        return i
    for i, k in enumerate(K):
        for v in (k, k[:, ::-1]):
            for d in range(4):
                fark = np.abs(D - np.rot90(v, d).ravel()).mean(1)
                for j in np.flatnonzero(fark <= esik):
                    ata[kok(int(j))] = kok(i)
    return np.array([kok(i) for i in range(len(X))])


def bol(y, g, tohum):
    """Sınıf dengeli 70/15/15; bir grup yalnızca tek bir parçaya düşer."""
    r = np.random.default_rng(tohum)
    parca = np.empty(len(y), dtype="<U5")
    hedef = {"egit": .70, "dogr": .15, "test": .15}
    sayac = {p: np.zeros(2) for p in hedef}
    toplam = np.bincount(y, minlength=2)
    kimlik = r.permutation(np.unique(g))
    kimlik = sorted(kimlik, key=lambda k: -(g == k).sum())
    for k in kimlik:
        idx = np.flatnonzero(g == k)
        h = np.bincount(y[idx], minlength=2)
        p = max(hedef, key=lambda p: ((hedef[p] * toplam - sayac[p]) * h).sum() / h.sum() / hedef[p])
        parca[idx] = p
        sayac[p] += h
    return parca


def boz(x, tur, r):
    """Tek görüntüye (uint8, BOYUTxBOYUT) gerçekçi bozulma uygular."""
    if tur == "gurultu":
        return np.clip(x + r.normal(0, 25, x.shape), 0, 255).astype(np.uint8)
    if tur == "bulanik":
        return np.asarray(Image.fromarray(x).filter(ImageFilter.GaussianBlur(2)))
    if tur == "karanlik":
        return (x * 0.45).astype(np.uint8)
    if tur == "kayip":                       # eksik satırlar: görüntünün alt yarısı gelmedi
        y = x.copy(); y[len(y) // 2:] = 0; return y
    return x

BOZULMALAR = ["gurultu", "bulanik", "karanlik", "kayip"]


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--sentetik", action="store_true", help="yalnız test için yapay veri üret")
    a = a.parse_args()
    veri_kok = KOK / "data"
    if a.sentetik:
        veri_kok = KOK / "data" / "sentetik"
        sentetik_uret(veri_kok)
    kaynak = klasor_bul(veri_kok)
    yollar, y = [], []
    for etiket, ad in enumerate(("ok_front", "def_front")):
        for p in sorted((kaynak / ad).iterdir()):
            if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp"):
                yollar.append(p); y.append(etiket)
    X = np.stack([kucult(Image.open(p)) for p in yollar])
    y = np.array(y)
    g = gruplar(X, AYAR["benzerlik_esigi"])
    parca = bol(y, g, AYAR["tohum"])
    np.savez_compressed(ISLENMIS, X=X, y=y, parca=parca, yol=np.array([p.relative_to(KOK).as_posix() for p in yollar]),
                        sentetik="sentetik" in str(kaynak))
    ozet = {"kaynak": str(kaynak.relative_to(KOK)), "sentetik": "sentetik" in str(kaynak),
            "toplam": len(y), "grup_sayisi": int(len(np.unique(g))),
            "en_buyuk_grup": int(np.bincount(g).max()),
            "bolme": {p: {"ok": int(((parca == p) & (y == 0)).sum()),
                          "kusurlu": int(((parca == p) & (y == 1)).sum())} for p in ("egit", "dogr", "test")}}
    SONUC.mkdir(exist_ok=True)
    (SONUC / "veri_ozeti.json").write_text(json.dumps(ozet, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(ozet, indent=2, ensure_ascii=False))
    # Edge Impulse'a yüklemek için aynı bölmenin klasör hali
    ei = KOK / "data" / "edge_impulse"
    shutil.rmtree(ei, ignore_errors=True)
    for i, p in enumerate(yollar):
        bolum = "testing" if parca[i] == "test" else "training"
        d = ei / bolum; d.mkdir(parents=True, exist_ok=True)
        Image.fromarray(X[i]).save(d / f"{['ok','kusurlu'][y[i]]}.{i:05d}.png")


if __name__ == "__main__":
    main()
