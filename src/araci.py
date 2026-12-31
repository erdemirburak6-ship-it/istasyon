"""Docker/Mosquitto kurulamayan bilgisayarlar için Python MQTT aracısı (yalnız 127.0.0.1, parolalı)."""
import asyncio, os, tempfile
from amqtt.broker import Broker
from pwdlib import PasswordHash


async def main():
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".pw", encoding="utf-8") as f:
        f.write(f"{os.environ['MQTT_USER']}:{PasswordHash.recommended().hash(os.environ['MQTT_PASS'])}\n")
    araci = Broker({"listeners": {"default": {"type": "tcp", "bind": f"127.0.0.1:{os.getenv('MQTT_PORT', '1883')}",
                                              "max_connections": 20}},
                    "plugins": {"amqtt.plugins.authentication.FileAuthPlugin": {"password_file": f.name}}})
    await araci.start()
    print("aracı hazır", flush=True)
    await asyncio.Event().wait()


if __name__ == "__main__":
    asyncio.run(main())
