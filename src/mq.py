"""MQTT bağlantısı (kullanıcı adı/parola ortam değişkenlerinden)."""
import json, os, socket, struct, time
import paho.mqtt.client as mqtt


def baglan(abonelikler=(), mesaj=None):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    if os.getenv("MQTT_USER"):
        c.username_pw_set(os.environ["MQTT_USER"], os.environ["MQTT_PASS"])
    c.on_connect = lambda c, *a: [c.subscribe(t, 1) for t in abonelikler]
    # küçük mesajlarda Nagle gecikmesini (~40 ms) kapat
    c.on_socket_open = lambda c, u, s: s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    if mesaj:
        c.on_message = lambda c, u, m: mesaj(m.topic, m.payload)
    for _ in range(30):
        try:
            c.connect(os.getenv("MQTT_HOST", "localhost"), int(os.getenv("MQTT_PORT", "1883")))
            break
        except OSError:
            time.sleep(1)
    else:
        raise SystemExit("MQTT aracısına bağlanılamadı")
    c.loop_start()
    t = time.time()
    while not c.is_connected():
        if time.time() - t > 10:
            raise SystemExit("MQTT bağlantısı reddedildi (parolayı kontrol edin)")
        time.sleep(.05)
    time.sleep(.3)
    return c


def yayinla(c, konu, veri, **kw):
    return c.publish(konu, json.dumps(veri), qos=1, **kw)


def paketle(baslik, goruntu):
    b = json.dumps(baslik).encode()
    return struct.pack("<I", len(b)) + b + goruntu


def ac(yuk):
    n = struct.unpack("<I", yuk[:4])[0]
    return json.loads(yuk[4:4 + n]), yuk[4 + n:]
