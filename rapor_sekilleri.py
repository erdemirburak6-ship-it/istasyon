"""Rapordaki şekilleri sonuclar/ ve models/ altındaki verilerden üretir: python src/rapor_sekilleri.py
Gerekenler: pandas, numpy, matplotlib. Çıktı: sonuclar/sekiller/. Şekil 6 (pano) ekran fotoğrafıdır."""
import json
from pathlib import Path
import pandas as pd, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
KOK=Path(__file__).resolve().parent.parent
S=str(KOK/"sonuclar")+"/"
C=KOK/"sonuclar"/"sekiller"; C.mkdir(parents=True,exist_ok=True)
plt.rcParams.update({"font.size":8,"font.family":"DejaVu Serif"})
def save(n): plt.tight_layout(); plt.savefig(C/n,dpi=250); plt.close()
# mimari
fig,ax=plt.subplots(figsize=(3.4,2.7)); ax.set_xlim(0,10); ax.set_ylim(0,10.2); ax.axis("off")
def box(x,y,w,h,t,c="#eef3fa"):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0.08",fc=c,ec="#234",lw=.8)); ax.text(x+w/2,y+h/2,t,ha="center",va="center",fontsize=7)
def ok(a,b,t="",dx=0,dy=0):
    ax.annotate("",b,a,arrowprops=dict(arrowstyle="->",lw=.8)); ax.text((a[0]+b[0])/2+dx,(a[1]+b[1])/2+dy,t,fontsize=6,ha="center")
box(.2,7.8,3.8,1.6,"Konveyör + kamera\n(Poisson varış, bütçe d/v,\nhata enjeksiyonu)")
box(6,7.8,3.8,2.1,"Kenar düğümü\n1 CPU, 512 MB\nönişleme → int8 model\n→ güvenli karar","#fff1d6")
box(3.1,4.6,3.8,1.4,"MQTT aracısı\n(Mosquitto, parolalı)","#eee")
box(.2,1.2,3.8,1.4,"Sanal piston\n(son tarih denetimi)")
box(6,1.2,3.8,1.4,"İzleme panosu\n(:8080, telemetri)")
ok((2,7.7),(4,6.1),"görüntü",-.7); ok((6,6.1),(8,7.7),"görüntü / model isteği",1.4,-.2); ok((7.2,7.7),(5.7,6.1),"karar",-.1,.1)
ok((4,4.5),(2,2.7),"karar, parça",-.9); ok((6,4.5),(8,2.7),"telemetri",.8)
save("mimari.png")
m=pd.read_csv(S+"model_karsilastirma.csv")
ad={"ogretmen":"Öğretmen","temel":"Temel","damitik":"Damıtılmış","budanmis":"Budanmış"}
p=m.pivot(index="model",columns="kume",values="f1")
ks=["temiz","bulanik","gurultu","karanlik","kayip"]; kn=["temiz","bulanık","gürültü","karanlık","kayıp"]
sec=["ogretmen_int8","temel_int8","damitik_int8","budanmis_int8"]
fig,ax=plt.subplots(figsize=(3.4,2.2)); x=np.arange(4)
for i,k in enumerate(ks): ax.bar(x+(i-2)*.16,p.loc[sec,k],.16,label=kn[i])
ax.axhline(2*117/(2*117+78),ls="--",c="k",lw=.7); ax.set_xticks(x,[ad[s[:-5]]+"\nint8" for s in sec]); ax.set_ylim(0,1.18); ax.set_ylabel("F1 (E)"); ax.legend(ncol=5,fontsize=5.5,loc="upper center"); save("saglamlik.png")
s=pd.read_csv(S+"istasyon.csv"); f=s.iloc[:9]
fig,ax=plt.subplots(figsize=(3.4,2.3)); x=np.arange(9)
ax.bar(x,f.kusurlu_gecen*10/200,label="kaçan kusurlu (×10)"); ax.bar(x,f.saglam_atilan/200,bottom=f.kusurlu_gecen*10/200,label="atılan sağlam (×1)")
ax.set_xticks(x,["yok","gürültü","bulanık","karanlık","donmuş","kayıp","OOD","gecikme","kopma"],rotation=45); ax.set_ylabel("maliyet / parça (E)"); ax.set_ylim(0,.68); ax.legend(fontsize=6); save("ariza.png")
o=pd.read_csv(S+"olcum_E.csv"); g=o[o.asama=="cikarim"].groupby("model").p50_ms.mean()
fig,ax=plt.subplots(figsize=(3.4,2.0))
for t,c,mk in [("float32","#1f77b4","o"),("int8","#d62728","s")]:
    ids=["budanmis","temel","damitik","ogretmen"]; mac=[m[(m.model==i+"_"+t)].MAC.iloc[0]/1e6 for i in ids]
    ax.scatter(mac,[g[i+"_"+t] for i in ids],c=c,marker=mk,label=t)
ax.set_xlabel("MAC (milyon, T)"); ax.set_ylabel("çıkarım p50, ms (E)"); ax.set_ylim(0,.26); ax.legend(); save("mac.png")
# maliyet - kusur oranı
m=pd.read_csv(S+"model_karsilastirma.csv"); m=m[m.kume=="temiz"].set_index("model")
q=np.linspace(0,.8,200)
fig,ax=plt.subplots(figsize=(3.4,2.3))
for k,n in [("temel_int8","v1 (temel int8)"),("budanmis_int8","v2 (budanmış int8)"),("ogretmen_int8","öğretmen int8")]:
    r=m.loc[k]; ax.plot(q*100,q*r.FN/117*10+(1-q)*r.FP/78,label=n)
ax.plot(q*100,1-q,"k--",lw=.8,label="hepsini at"); ax.plot(q*100,10*q,"k:",lw=.8,label="hepsini geçir")
ax.set_ylim(0,1.1); ax.set_xlabel("hattaki kusur oranı (%)"); ax.set_ylabel("parça başı maliyet (T)"); ax.legend(fontsize=6); save("oran.png")
