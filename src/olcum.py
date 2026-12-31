"""Bölüm 4 yöntemi: 20 ısınma + 200 tur, 3 tekrar, tek iş parçacığı; aşama bazında p50/p95."""
import argparse, csv, json, platform, subprocess, sys, time
import numpy as np
from PIL import Image
from ortak import AYAR, KOK, MODELLER, SONUC, Model, kucult, normalize
from veri import ISLENMIS

ASAMA = ["yakalama", "onisleme", "cikarim", "karar", "toplam"]


def tepe_bellek_MB():
    try:
        import resource                         # Linux
        return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    except ImportError:
        import psutil                           # Windows
        return psutil.Process().memory_info().peak_wset / 2**20


def tek(ad, isinma=20, tur=200):
    v = np.load(ISLENMIS)
    yollar = v["yol"][v["parca"] == "test"]
    m = Model(MODELLER / f"{ad}.tflite", 1)
    k = []
    for i in range(isinma + tur):
        t0 = time.perf_counter(); g = Image.open(KOK / str(yollar[i % len(yollar)])); g.load()
        t1 = time.perf_counter(); x = normalize(kucult(g))
        t2 = time.perf_counter(); p = m.olasilik(x)
        t3 = time.perf_counter(); _ = "kusurlu" if p >= .5 else "ok"
        t4 = time.perf_counter()
        if i >= isinma:
            k.append([t1 - t0, t2 - t1, t3 - t2, t4 - t3, t4 - t0])
    a = 1e3 * np.array(k)
    return {"sure": {n: {"ort": a[:, j].mean(), "p50": np.percentile(a[:, j], 50), "p95": np.percentile(a[:, j], 95)}
                     for j, n in enumerate(ASAMA)},
            "tepe_bellek_MB": tepe_bellek_MB()}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--duzey", choices=["E", "O"], default="E", help="E: kısıtlı konteyner, O: kısıtsız ana makine")
    a.add_argument("--tek")
    a = a.parse_args()
    if a.tek:
        print(json.dumps(tek(a.tek))); return
    duzey = "Ö" if a.duzey == "O" else "E"
    P = AYAR["aktif_guc_mW"]["rpi4_sinifi"]
    satirlar = []
    for yol in sorted(MODELLER.glob("*.tflite")):
        for tekrar in (1, 2, 3):
            r = json.loads(subprocess.check_output([sys.executable, __file__, "--tek", yol.stem], text=True).splitlines()[-1])
            for asama, s in r["sure"].items():
                satirlar.append({"model": yol.stem, "tekrar": tekrar, "asama": asama,
                                 **{f"{k}_ms": round(x, 4) for k, x in s.items()},
                                 "verim_parca_s": round(1000 / s["ort"], 1) if asama == "toplam" else "",
                                 "tepe_bellek_MB": round(r["tepe_bellek_MB"], 1),
                                 "enerji_mJ_T": round(P * s["p50"] / 1000, 3) if asama == "toplam" else "",
                                 "duzey": duzey})
        t = [s for s in satirlar if s["model"] == yol.stem and s["asama"] == "cikarim"]
        print(f"{yol.stem:18s} çıkarım p50={np.mean([s['p50_ms'] for s in t]):.3f} ms "
              f"(tekrarlar arası ±{np.std([s['p50_ms'] for s in t]):.3f})  p95={np.mean([s['p95_ms'] for s in t]):.3f}")
    SONUC.mkdir(exist_ok=True)
    with open(SONUC / f"olcum_{a.duzey}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=satirlar[0].keys()); w.writeheader(); w.writerows(satirlar)
    try:
        cpu = next(l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    except (OSError, StopIteration):
        cpu = platform.processor() or "?"
    (SONUC / f"ortam_{a.duzey}.json").write_text(json.dumps(
        {"islemci": cpu, "sistem": platform.platform(), "python": platform.python_version(), "duzey": duzey,
         "aktif_guc_mW_varsayim": P}, indent=2, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
