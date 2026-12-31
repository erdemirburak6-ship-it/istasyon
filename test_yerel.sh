# Docker olmadan hızlı uçtan uca deneme (mosquitto kurulu olmalı, sentetik veriyle)
printf 'listener 1883\nallow_anonymous true\nset_tcp_nodelay true\n' > /tmp/m.conf; mosquitto -c /tmp/m.conf -d
python src/kenar.py & K=$!; python src/piston.py > /tmp/piston.log & P=$!; python src/pano.py & N=$!
sleep 4
python src/konveyor.py --parca 80 --varis 10 --ariza yok gurultu bulanik karanlik donmus kayip ood gecikme kopma
python src/konveyor.py --parca 80 --varis 20 --hiz 10 100
python src/model_yonet.py v2; python src/konveyor.py --parca 80 --varis 10; python src/model_yonet.py v1
echo x >> models/budanmis_int8.tflite; python src/model_yonet.py v2
curl -s localhost:8080 | head -c 500; echo
kill $K $P $N; pkill mosquitto
