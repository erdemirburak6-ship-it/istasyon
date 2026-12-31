"""Çalışan sistemde model güncelleme / geri alma:  python model_yonet.py v2   |   python model_yonet.py v1"""
import json, queue, sys
import mq

if __name__ == "__main__":
    istek = sys.argv[1]
    q = queue.Queue()
    c = mq.baglan(["istasyon/model/durum"], lambda t, p: q.put(json.loads(p)))
    mq.yayinla(c, "istasyon/model", {"surum": istek}).wait_for_publish()
    while True:
        m = q.get(timeout=15)
        if m.get("istek") == istek:
            print(m); break
