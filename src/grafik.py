"""sonuclar/*.csv dosyalarından rapor grafiklerini üretir."""
import pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from ortak import SONUC


def kaydet(ax, ad, baslik):
    ax.set_title(baslik); plt.tight_layout(); plt.savefig(SONUC / ad, dpi=200); plt.close()


m = pd.read_csv(SONUC / "model_karsilastirma.csv")
ek = " [SENTETİK VERİ - rapora koymayın]" if m["sentetik_veri"].any() else ""
kaydet(m.pivot(index="model", columns="kume", values="f1").plot.bar(figsize=(10, 4)), "saglamlik_f1.png", "F1 (Ö)" + ek)
for d in ("E", "O"):
    y = SONUC / f"olcum_{d}.csv"
    if y.exists():
        o = pd.read_csv(y); o = o[o.asama == "cikarim"].groupby("model")[["p50_ms", "p95_ms"]].mean()
        kaydet(o.plot.bar(figsize=(9, 4)), f"gecikme_{d}.png", f"Çıkarım gecikmesi, düzey {d.replace('O','Ö')}" + ek)
y = SONUC / "istasyon.csv"
if y.exists():
    s = pd.read_csv(y)
    a = s[s.hiz_m_s == 0.2].groupby("ariza")["maliyet_parca_basi"].last()
    kaydet(a.plot.bar(figsize=(9, 4)), "ariza_maliyet.png", "Arızaya göre parça başı maliyet (E)" + ek)
