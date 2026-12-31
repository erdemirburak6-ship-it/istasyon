"""Konveyör ve kamera benzetimi: Poisson varış, zaman bütçesi d/v, hata enjeksiyonu."""
import argparse, json, queue, time
import numpy as np
from PIL import Image, ImageFilter
import mq
from ortak import AYAR, KOK
from veri import ISLENMIS

ARIZALAR = ["yok", "gurultu", "bulanik", "karanlik", "donmus", "kayip", "ood", "gecikme", "kopma"]


def boz(x, ariza, r, ilk):
    if ariza == "gurultu":
        return np.clip(x + r.normal(0, 60, x.shape), 0, 255).astype(np.uint8)
    if ariza == "bulanik":
        return np.asarray(Image.fromarray(x).filter(ImageFilter.GaussianBlur(6)))
    if ariza == "karanlik":
        return (x * 0.35).astype(np.uint8)
    if ariza == "donmus":
        return ilk
    if ariza == "kayip":
        y = x.copy(); y[len(y) // 2:] = 0; return y
    if ariza == "ood":                      # hatta yabancı nesne: dama deseni
        return ((np.indices(x.shape).sum(0) // 25 % 2) * r.integers(120, 255)).astype(np.uint8)
    return x


def kos(c, sonuclar, ariza="yok", n=200, hiz=None, mesafe=None, varis=None, gecikme_ms=None, tohum=1):
    b = AYAR["bant"]
    hiz, mesafe, varis = hiz or b["hiz_m_s"], mesafe or b["mesafe_m"], varis or b["varis_hizi_parca_s"]
    butce = mesafe / hiz
    if gecikme_ms is None:
        gecikme_ms = 1e3 * butce * 1.2 if ariza == "gecikme" else 0
    v = np.load(ISLENMIS)
    test = np.flatnonzero(v["parca"] == "test")
    r = np.random.default_rng(tohum)
    secim = r.choice(test, n)
    onbellek = {int(i): np.asarray(Image.open(KOK / str(v["yol"][i])).convert("L"))
                for i in np.unique(secim)}
    kimlik = f"{ariza}-{time.time_ns()}"
    kosu = {"kimlik": kimlik, "ariza": ariza, "n": n, "hiz_m_s": hiz, "mesafe_m": mesafe,
            "butce_ms": round(1e3 * butce, 2), "varis_parca_s": varis, "gecikme_ms": gecikme_ms,
            "surum": sonuclar["surum"], "sentetik_veri": bool(v["sentetik"])}
    mq.yayinla(c, "istasyon/kosu", {"olay": "basla", "kosu": kosu}).wait_for_publish()
    sira = time.time()
    for k, i in enumerate(secim):
        sira += r.exponential(1 / varis)
        time.sleep(max(0, sira - time.time()))
        x = boz(onbellek[int(i)], ariza, r, onbellek[int(secim[0])])
        t = time.time()
        mq.yayinla(c, "istasyon/parca", {"id": k, "gercek": int(v["y"][i]), "t": t, "son_tarih": t + butce})
        c.publish("istasyon/goruntu", mq.paketle({"kosu": kimlik, "id": k, "t": t, "boyut": [x.shape[1], x.shape[0]]},
                                                 x.tobytes()), qos=1)
    time.sleep(butce + .5)
    mq.yayinla(c, "istasyon/kosu", {"olay": "bitir"}).wait_for_publish()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--ariza", nargs="+", default=["yok"], choices=ARIZALAR)
    a.add_argument("--hiz", type=float, nargs="+", default=[AYAR["bant"]["hiz_m_s"]])
    a.add_argument("--parca", type=int, default=200)
    a.add_argument("--varis", type=float, default=AYAR["bant"]["varis_hizi_parca_s"])
    a = a.parse_args()
    gelen = queue.Queue()
    durum = {"surum": "?"}

    def mesaj(t, p):
        if t == "istasyon/sonuc":
            gelen.put(json.loads(p))
        else:
            durum.update(json.loads(p))

    c = mq.baglan(["istasyon/sonuc", "istasyon/model/durum"], mesaj)
    for ariza in a.ariza:
        for hiz in a.hiz:
            kos(c, durum, ariza, a.parca, hiz=hiz, varis=a.varis)
            s = gelen.get(timeout=60)
            print(f"{ariza:9s} v={hiz:<5} bütçe={s['butce_ms']}ms  kusurlu_geçen={s['kusurlu_gecen']}/{s['kusurlu']}  "
                  f"sağlam_atılan={s['saglam_atilan']}  yetişmeyen=%{100*s['karar_yetismeyen_orani']:.1f}  "
                  f"şüpheli=%{100*s['supheli_orani']:.1f}  maliyet={s['maliyet_parca_basi']:.2f}  "
                  f"p95={s['uctan_uca_p95_ms']}ms", flush=True)
            time.sleep(.5)


if __name__ == "__main__":
    main()
