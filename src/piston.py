"""Sanal piston: parça pistona vardığında eldeki karara göre iter ya da geçirir ve koşuyu puanlar."""
import csv, json, queue, time
import numpy as np
import mq
from ortak import AYAR, SONUC


def puanla(kosu, parcalar):
    n = len(parcalar)
    kus = [p for p in parcalar if p["gercek"]]
    sag = [p for p in parcalar if not p["gercek"]]
    kacan = sum(not p["itildi"] for p in kus)
    bosa = sum(p["itildi"] for p in sag)
    gec = [p for p in parcalar if "uctan_uca_ms" in p]
    s = {**kosu, "parca": n, "kusurlu": len(kus), "kusurlu_gecen": kacan, "saglam_atilan": bosa,
         "karar_yetismeyen_orani": sum(p["yetismedi"] for p in parcalar) / n,
         "supheli_orani": sum(p.get("karar") == "supheli" for p in parcalar) / n,
         "maliyet_parca_basi": (kacan * AYAR["maliyet"]["kusurlu_gecti"] + bosa * AYAR["maliyet"]["saglam_atildi"]) / n}
    for ad in ("iletim_ms", "onisleme_ms", "cikarim_ms", "karar_ms", "uctan_uca_ms"):
        v = [p[ad] for p in gec if ad in p]
        for q in (50, 95):
            s[f"{ad[:-3]}_p{q}_ms"] = round(float(np.percentile(v, q)), 3) if v else ""
    s["duzey"] = "E"
    return s


def main():
    kuyruk = queue.Queue()
    c = mq.baglan(["istasyon/kosu", "istasyon/parca", "istasyon/karar"],
                  lambda t, p: kuyruk.put((t, json.loads(p), time.time())))
    kosu, parcalar, bitti = {}, {}, False
    print("piston hazır", flush=True)
    while True:
        try:
            konu, m, simdi = kuyruk.get(timeout=.002)
            if konu == "istasyon/kosu":
                if m["olay"] == "basla":
                    kosu, parcalar, bitti = m["kosu"], {}, False
                else:
                    bitti = True
            elif konu == "istasyon/parca":
                parcalar[m["id"]] = {**m, "itildi": None}
            elif m["id"] in parcalar and m["kosu"] == kosu.get("kimlik"):
                p = parcalar[m["id"]]
                kopuk = kosu["ariza"] == "kopma" and .3 <= m["id"] / kosu["n"] < .6
                if not kopuk and "karar" not in p:
                    gecikme = kosu["gecikme_ms"] / 1e3
                    p.update(m, varis=simdi + gecikme)
                    p["uctan_uca_ms"] = 1e3 * (p["varis"] - p["t"])
        except queue.Empty:
            pass
        for p in parcalar.values():
            if p["itildi"] is None and time.time() >= p["son_tarih"]:
                yetisti = p.get("varis", 9e18) <= p["son_tarih"]
                # arıza güvenli: zamanında "ok" gelmediyse parça hattan ayrılır
                p["itildi"] = not (yetisti and p["karar"] == "ok")
                p["yetismedi"] = not yetisti
                mq.yayinla(c, "istasyon/piston", {"id": p["id"], "itildi": p["itildi"], "yetismedi": not yetisti})
        if bitti and parcalar and all(p["itildi"] is not None for p in parcalar.values()):
            s = puanla(kosu, list(parcalar.values()))
            SONUC.mkdir(exist_ok=True)
            yol = SONUC / "istasyon.csv"
            yeni = not yol.exists()
            with open(yol, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=s.keys())
                if yeni:
                    w.writeheader()
                w.writerow(s)
            mq.yayinla(c, "istasyon/sonuc", s)
            print(json.dumps(s, ensure_ascii=False), flush=True)
            bitti, parcalar = False, {}


if __name__ == "__main__":
    main()
