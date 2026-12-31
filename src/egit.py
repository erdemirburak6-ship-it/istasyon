"""Temel model + optimizasyonlar (damıtma, yapısal kanal budama, int8 PTQ), değerlendirme, sürümleme."""
import argparse, csv, json, tempfile, time
import numpy as np
import tensorflow as tf
import keras
from keras import layers
from ortak import AYAR, BOYUT, MODELLER, SONUC, Model, normalize, istatistik, sha256
from veri import ISLENMIS, boz, BOZULMALAR

GENISLIK = [16, 32, 64, 64, 128]          # temel model
OGRETMEN = [32, 64, 128, 128, 256]


def ag(gen, ad):
    g = keras.Input((BOYUT, BOYUT, 1))
    x = layers.Conv2D(gen[0], 3, 2, "same", use_bias=False, name="c0")(g)
    x = layers.ReLU(6.0)(layers.BatchNormalization(momentum=0.9, name="b0")(x))
    for i, f in enumerate(gen[1:], 1):
        x = layers.DepthwiseConv2D(3, 2, "same", use_bias=False, name=f"d{i}")(x)
        x = layers.ReLU(6.0)(layers.BatchNormalization(momentum=0.9, name=f"bd{i}")(x))
        x = layers.Conv2D(f, 1, use_bias=False, name=f"c{i}")(x)
        x = layers.ReLU(6.0)(layers.BatchNormalization(momentum=0.9, name=f"b{i}")(x))
    # 3x3 ızgara: küçük kusurların konumu tek ortalamada kaybolmasın
    x = layers.AveragePooling2D(x.shape[1] // 3 or 1)(x)
    x = layers.Dropout(0.2)(layers.Flatten()(x))
    x = layers.Dense(2, name="logit")(x)
    return keras.Model(g, layers.Softmax()(x), name=ad)


def cogalt(x, r):
    """Yalnız eğitim parçasına uygulanan çoğaltma (döndürme, ayna, parlaklık)."""
    x = x.copy()
    for i in range(len(x)):
        x[i] = np.rot90(x[i], r.integers(4))
        if r.random() < .5:
            x[i] = x[i][:, ::-1]
        x[i] = np.clip(x[i] * r.uniform(.85, 1.15) + r.normal(0, 3, x[i].shape), 0, 255)
    return x


def egit(m, X, y, Xd, yd, tur, ogretmen=None, T=3.0, alfa=0.5, lr=2e-3):
    r = np.random.default_rng(AYAR["tohum"])
    opt = keras.optimizers.Adam(lr)
    agirlik = len(y) / (2 * np.bincount(y))
    Nd = np.stack([normalize(a) for a in Xd])
    en_iyi, sakla = 1e9, m.get_weights()

    @tf.function(reduce_retracing=True)
    def adim(xb, yb, wb, soft):
        with tf.GradientTape() as t:
            p = m(xb, training=True)
            kayip = keras.losses.sparse_categorical_crossentropy(yb, p)
            if ogretmen is not None:
                ps = tf.nn.softmax(tf.math.log(p + 1e-7) / T)
                kd = tf.reduce_sum(soft * (tf.math.log(soft + 1e-7) - tf.math.log(ps + 1e-7)), 1)
                kayip = (1 - alfa) * kayip + alfa * T * T * kd
            L = tf.reduce_mean(kayip * wb)
        opt.apply_gradients(zip(t.gradient(L, m.trainable_variables), m.trainable_variables))

    for e in range(tur):
        sira = r.permutation(len(y))
        for s in range(0, len(y), 32):
            i = sira[s:s + 32]
            xb = np.stack([normalize(a) for a in cogalt(X[i], r)])
            soft = np.zeros((len(i), 2), np.float32)
            if ogretmen is not None:
                soft = tf.nn.softmax(tf.math.log(ogretmen(xb, training=False) + 1e-7) / T)
            adim(xb, y[i], agirlik[y[i]].astype(np.float32), soft)
        pd = m.predict(Nd, verbose=0)
        kd = float(-np.mean(np.log(pd[np.arange(len(yd)), yd] + 1e-7)))
        if kd < en_iyi:
            en_iyi, sakla = kd, m.get_weights()
        print(f"  {m.name} tur {e+1}/{tur}  dogrulama_kaybi={kd:.4f}  dogruluk={(pd.argmax(1)==yd).mean():.3f}")
    m.set_weights(sakla)
    return m


def buda(m, gen, oran):
    """L1 normu küçük filtreleri atar (yapısal budama): daha dar, gerçekten daha hızlı bir ağ."""
    yeni_gen = [max(8, int(round(f * (1 - oran) / 4)) * 4) for f in gen]
    n = ag(yeni_gen, "budanmis")
    onceki = None
    for i, f in enumerate(yeni_gen):
        if i:
            d = m.get_layer(f"d{i}").get_weights()[0]
            n.get_layer(f"d{i}").set_weights([d[:, :, onceki, :]])
            n.get_layer(f"bd{i}").set_weights([w[onceki] for w in m.get_layer(f"bd{i}").get_weights()])
        k = m.get_layer(f"c{i}").get_weights()[0]
        if onceki is not None:
            k = k[:, :, onceki, :]
        sec = np.sort(np.argsort(-np.abs(k).sum((0, 1, 2)))[:f])
        n.get_layer(f"c{i}").set_weights([k[..., sec]])
        n.get_layer(f"b{i}").set_weights([w[sec] for w in m.get_layer(f"b{i}").get_weights()])
        onceki = sec
    W, b = m.get_layer("logit").get_weights()
    hucre = W.shape[0] // gen[-1]
    sec = (np.arange(hucre)[:, None] * gen[-1] + onceki).ravel()
    n.get_layer("logit").set_weights([W[sec], b])
    return n, yeni_gen


def tflite_yaz(m, yol, temsil=None):
    with tempfile.TemporaryDirectory() as d:
        m.export(d, verbose=False)
        c = tf.lite.TFLiteConverter.from_saved_model(d)
        if temsil is not None:            # tam tamsayı (int8) eğitim sonrası nicemleme
            c.optimizations = [tf.lite.Optimize.DEFAULT]
            c.representative_dataset = lambda: ([normalize(a)[None]] for a in temsil)
            c.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
            c.inference_input_type = c.inference_output_type = tf.int8
        yol.write_bytes(c.convert())


def macs(m):
    t = 0
    for k in m.layers:
        if isinstance(k, layers.DepthwiseConv2D):
            s = k.output.shape; t += s[1] * s[2] * s[3] * 9
        elif isinstance(k, layers.Conv2D):
            s = k.output.shape; t += s[1] * s[2] * s[3] * k.kernel_size[0] ** 2 * k.input.shape[-1]
        elif isinstance(k, layers.Dense):
            t += k.input.shape[-1] * k.units
    return int(t)


def olcutler(p, y, esik):
    t = p >= esik
    TP, FP = int((t & (y == 1)).sum()), int((t & (y == 0)).sum())
    FN, TN = int((~t & (y == 1)).sum()), int((~t & (y == 0)).sum())
    kes, duy = TP / max(TP + FP, 1), TP / max(TP + FN, 1)
    return {"dogruluk": (TP + TN) / len(y), "kesinlik": kes, "duyarlilik": duy,
            "f1": 2 * kes * duy / max(kes + duy, 1e-9), "TP": TP, "FP": FP, "FN": FN, "TN": TN,
            "maliyet_parca_basi": (FN * AYAR["maliyet"]["kusurlu_gecti"] + FP * AYAR["maliyet"]["saglam_atildi"]) / len(y)}


def esik_sec(p, y):
    """Doğrulama kümesinde maliyeti en aza indiren karar eşiği (test kümesine bakılmaz)."""
    adaylar = np.linspace(0.05, 0.95, 91)
    m = [olcutler(p, y, e)["maliyet_parca_basi"] for e in adaylar]
    en = adaylar[np.flatnonzero(np.array(m) == min(m))]
    return float(en[len(en) // 2])


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--tur", type=int, default=AYAR["egitim_turu"])
    a = a.parse_args()
    keras.utils.set_random_seed(AYAR["tohum"])
    v = np.load(ISLENMIS)
    X, y, parca = v["X"], v["y"], v["parca"]
    (Xe, ye), (Xd, yd), (Xt, yt) = [(X[parca == p], y[parca == p]) for p in ("egit", "dogr", "test")]
    MODELLER.mkdir(exist_ok=True); SONUC.mkdir(exist_ok=True)

    ogretmen = egit(ag(OGRETMEN, "ogretmen"), Xe, ye, Xd, yd, a.tur)
    temel = egit(ag(GENISLIK, "temel"), Xe, ye, Xd, yd, a.tur)
    damitik = egit(ag(GENISLIK, "damitik"), Xe, ye, Xd, yd, a.tur, ogretmen=ogretmen)
    budanmis, gen = buda(damitik, GENISLIK, AYAR["budama_orani"])
    budanmis = egit(budanmis, Xe, ye, Xd, yd, max(a.tur // 2, 1), ogretmen=ogretmen, lr=5e-4)

    temsil = Xe[np.random.default_rng(0).choice(len(Xe), min(200, len(Xe)), replace=False)]
    rt = np.random.default_rng(AYAR["tohum"])
    kumeler = {"temiz": Xt, **{t: np.stack([boz(x, t, rt) for x in Xt]) for t in BOZULMALAR}}
    satirlar, bilgiler = [], {}
    for m in (ogretmen, temel, damitik, budanmis):
        for tip in ("float32", "int8"):
            ad = f"{m.name}_{tip}"
            yol = MODELLER / f"{ad}.tflite"
            tflite_yaz(m, yol, temsil if tip == "int8" else None)
            lr = Model(yol)
            esik = esik_sec(np.array([lr.olasilik(normalize(x)) for x in Xd]), yd)
            for kume, Xk in kumeler.items():
                p = np.array([lr.olasilik(normalize(x)) for x in Xk])
                satirlar.append({"model": ad, "kume": kume, "esik": round(esik, 2), **olcutler(p, yt, esik),
                                 "parametre": m.count_params(), "MAC": macs(m),
                                 "boyut_kB": round(yol.stat().st_size / 1024, 1), "duzey": "Ö",
                                 "sentetik_veri": bool(v["sentetik"])})
            bilgiler[ad] = {"dosya": yol.name, "sha256": sha256(yol), "esik": esik}

    with open(SONUC / "model_karsilastirma.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=satirlar[0].keys()); w.writeheader(); w.writerows(satirlar)
    st = [istatistik(x) for x in Xe]
    sinir = {k: [float(np.percentile([s[k] for s in st], 0.5) * 0.85),
                 float(np.percentile([s[k] for s in st], 99.5) * 1.15)] for k in st[0]}
    (MODELLER / "manifest.json").write_text(json.dumps({
        "olusturma": time.strftime("%Y-%m-%d %H:%M"), "sentetik_veri": bool(v["sentetik"]),
        "giris_sinirlari": sinir,
        "surumler": {"v1": {**bilgiler["temel_int8"], "ad": "temel_int8"},
                     "v2": {**bilgiler["budanmis_int8"], "ad": "budanmis_int8"}}},
        indent=2, ensure_ascii=False), encoding="utf-8")
    for s in satirlar:
        if s["kume"] == "temiz":
            print(f"{s['model']:18s} f1={s['f1']:.3f} duyarlilik={s['duyarlilik']:.3f} {s['boyut_kB']} kB MAC={s['MAC']}")


if __name__ == "__main__":
    main()
