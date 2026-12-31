"""Sanal kenar cihazı: görüntü -> önişleme -> model -> karar. Model güncelleme/geri alma burada."""
import hashlib, json, os, queue, time
import numpy as np
from PIL import Image
import mq
from ortak import AYAR, manifest, surum_yukle, kucult, normalize, istatistik


def main():
    if os.getenv("CEKIRDEK") == "1":               # Docker yoksa: sanal hedefi tek çekirdeğe sabitle
        import psutil
        psutil.Process().cpu_affinity([0])
    kuyruk = queue.Queue()
    c = mq.baglan(["istasyon/goruntu", "istasyon/model"], lambda t, p: kuyruk.put((t, p)))
    surum = "v1"
    model, bilgi = surum_yukle(surum)
    mq.yayinla(c, "istasyon/model/durum", {"surum": surum, "sonuc": "hazir"}, retain=True)
    onceki = None
    print("kenar hazır:", surum, bilgi["ad"], flush=True)
    while True:
        konu, yuk = kuyruk.get()
        if konu == "istasyon/model":
            istek = json.loads(yuk)["surum"]
            try:                                   # yeni model doğrulanmadan eskisi bırakılmaz
                yeni, yb = surum_yukle(istek)
                yeni.olasilik(np.zeros((AYAR["goruntu_boyutu"],) * 2 + (1,), np.float32))
                model, bilgi, surum, sonuc = yeni, yb, istek, "yuklendi"
            except Exception as h:
                sonuc = f"reddedildi: {h}"
            mq.yayinla(c, "istasyon/model/durum", {"surum": surum, "istek": istek, "sonuc": sonuc}, retain=True)
            print("model:", istek, sonuc, flush=True)
            continue
        t0 = time.time(); p0 = time.perf_counter()
        baslik, ham = mq.ac(yuk)
        ozet = hashlib.sha1(ham).digest()
        x = kucult(Image.frombytes("L", tuple(baslik["boyut"]), ham))
        st = istatistik(x)
        xn = normalize(x)
        p1 = time.perf_counter()
        p = model.olasilik(xn)
        p2 = time.perf_counter()
        sinir = manifest()["giris_sinirlari"]
        neden = ""
        if ozet == onceki:
            neden = "donmus_kamera"
        else:
            neden = ",".join(k for k, (a, u) in sinir.items() if not a <= st[k] <= u)
        onceki = ozet
        if neden:
            karar = "supheli"                      # güvenli davranış: hattan ayır
        elif abs(p - bilgi["esik"]) < AYAR["belirsizlik_payi"] * min(bilgi["esik"], 1 - bilgi["esik"]):
            karar, neden = "supheli", "belirsiz"
        else:
            karar = "kusurlu" if p >= bilgi["esik"] else "ok"
        p3 = time.perf_counter()
        mq.yayinla(c, "istasyon/karar", {"kosu": baslik["kosu"], "id": baslik["id"], "karar": karar,
                   "neden": neden, "p": p, "surum": surum, **st,
                   "iletim_ms": 1e3 * (t0 - baslik["t"]), "onisleme_ms": 1e3 * (p1 - p0),
                   "cikarim_ms": 1e3 * (p2 - p1), "karar_ms": 1e3 * (p3 - p2), "t_karar": time.time()})


if __name__ == "__main__":
    main()
