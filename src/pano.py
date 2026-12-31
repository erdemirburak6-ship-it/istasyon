"""İzleme panosu (http://localhost:8080): gecikme, güven dağılımı, giriş kayması, sayaçlar."""
import collections, json, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import mq
from ortak import SONUC

son = collections.deque(maxlen=200)
sayac = collections.Counter()
model = {}
kilit = threading.Lock()


def mesaj(t, p):
    m = json.loads(p)
    with kilit:
        if t == "istasyon/karar":
            son.append(m); sayac[m["karar"]] += 1
            SONUC.mkdir(exist_ok=True)
            with open(SONUC / "telemetri.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps({**m, "duzey": "E"}) + "\n")
        elif t == "istasyon/piston":
            sayac["itildi" if m["itildi"] else "gecti"] += 1
            sayac["yetismedi"] += m["yetismedi"]
        else:
            model.update(m)


def grafik(baslik, v):
    if len(v) < 2:
        return f"<h3>{baslik}</h3><p>veri yok</p>"
    a, u = min(v), max(v)
    d = " ".join(f"{i*800/(len(v)-1):.1f},{100-(x-a)/((u-a) or 1)*95:.1f}" for i, x in enumerate(v))
    return (f"<h3>{baslik}: son {v[-1]:.2f} (en az {a:.2f}, en çok {u:.2f})</h3>"
            f"<svg viewBox='0 0 800 105' width='100%'><polyline fill='none' stroke='#06c' points='{d}'/></svg>")


class H(BaseHTTPRequestHandler):
    def do_GET(self):
        with kilit:
            s = list(son); n = dict(sayac); md = dict(model)
        nedenler = collections.Counter(m["neden"] for m in s if m["neden"])
        html = ("<!doctype html><meta charset=utf-8><meta http-equiv=refresh content=2><title>Ayıklama istasyonu</title>"
                "<body style='font-family:sans-serif;max-width:850px;margin:auto'><h1>Ayıklama istasyonu</h1>"
                f"<p><b>Model:</b> {md.get('surum','?')} ({md.get('sonuc','')})</p><p>"
                + " | ".join(f"<b>{k}</b>: {v}" for k, v in sorted(n.items())) + "</p>"
                + f"<p><b>Uyarı nedenleri (son 200):</b> {dict(nedenler) or '-'}</p>"
                + grafik("Çıkarım gecikmesi (ms, düzey E)", [m["cikarim_ms"] for m in s])
                + grafik("P(kusurlu)", [m["p"] for m in s])
                + grafik("Parlaklık (giriş kayması)", [m["parlaklik"] for m in s])
                + grafik("Keskinlik", [m["keskinlik"] for m in s]))
        self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers()
        self.wfile.write(html.encode())

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    mq.baglan(["istasyon/karar", "istasyon/piston", "istasyon/model/durum"], mesaj)
    ThreadingHTTPServer(("0.0.0.0", 8080), H).serve_forever()
