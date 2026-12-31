"""Eğitim, ölçüm ve çalışma zamanının paylaştığı önişleme ve model sarmalayıcı."""
import hashlib, json, os
from pathlib import Path
import numpy as np
from PIL import Image

KOK = Path(__file__).resolve().parent.parent
AYAR = json.loads((KOK / "config.json").read_text(encoding="utf-8"))
BOYUT = AYAR["goruntu_boyutu"]
SINIFLAR = ["ok", "kusurlu"]          # indeks 1 = kusurlu
MODELLER = KOK / "models"
SONUC = KOK / "sonuclar"


def kucult(img):
    """PIL görüntüsü -> (BOYUT, BOYUT) uint8 gri."""
    return np.asarray(img.convert("L").resize((BOYUT, BOYUT), Image.BILINEAR), np.uint8)


def normalize(x):
    return (x.astype(np.float32) / 127.5 - 1.0)[..., None]


def istatistik(x):
    """Giriş sağlık göstergeleri: parlaklık, kontrast, keskinlik (Laplasyen varyansı)."""
    f = x.astype(np.float32)
    lap = f[:-2, 1:-1] + f[2:, 1:-1] + f[1:-1, :-2] + f[1:-1, 2:] - 4 * f[1:-1, 1:-1]
    return {"parlaklik": float(f.mean()), "kontrast": float(f.std()), "keskinlik": float(lap.var())}


def sha256(yol):
    return hashlib.sha256(Path(yol).read_bytes()).hexdigest()


class Model:
    """LiteRT (TFLite) modeli. Float32 ve int8 dosyalarını aynı arayüzle çalıştırır."""

    def __init__(self, yol, is_parcacigi=1):
        from ai_edge_litert.interpreter import Interpreter
        self.it = Interpreter(model_path=str(yol), num_threads=is_parcacigi)
        self.it.allocate_tensors()
        self.g, self.c = self.it.get_input_details()[0], self.it.get_output_details()[0]

    def olasilik(self, x):
        """x: normalize edilmiş (BOYUT, BOYUT, 1). Dönüş: P(kusurlu)."""
        v = x[None]
        if self.g["dtype"] == np.int8:
            s, z = self.g["quantization"]
            v = np.clip(np.round(v / s + z), -128, 127).astype(np.int8)
        self.it.set_tensor(self.g["index"], v)
        self.it.invoke()
        y = self.it.get_tensor(self.c["index"])[0].astype(np.float32)
        if self.c["dtype"] == np.int8:
            s, z = self.c["quantization"]
            y = (y - z) * s
        return float(y[1])


def manifest():
    return json.loads((MODELLER / "manifest.json").read_text(encoding="utf-8"))


def surum_yukle(surum, is_parcacigi=1):
    """Sürümü özet (SHA-256) doğrulamasıyla yükler; dosya değiştirilmişse hata verir."""
    bilgi = manifest()["surumler"][surum]
    yol = MODELLER / bilgi["dosya"]
    if sha256(yol) != bilgi["sha256"]:
        raise ValueError(f"{surum}: model özeti uyuşmuyor, dosya değiştirilmiş olabilir")
    return Model(yol, is_parcacigi), bilgi
