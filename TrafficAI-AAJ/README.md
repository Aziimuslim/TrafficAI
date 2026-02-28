# 🗺 TrafficAI — Toshkent Yo'l Navigatori
### ML asosida tirbandlik bashorat qiluvchi navigatsiya tizimi

---

## 🚀 Ishga tushirish

```bash
# 1. Python 3.8+ kerak (boshqa hech narsa o'rnatish shart emas!)
python main.py

# 2. Brauzer oching:
# http://localhost:8080

# Modelni qayta o'qitish:
python main.py --retrain

# Boshqa portda:
python main.py --port 9000
```

---

## 📁 Loyiha Tuzilmasi

```
TrafficAI-Python/
│
├── main.py                    ← Asosiy kirish nuqtasi
├── server.py                  ← HTTP Server (stdlib, Flask yo'q)
├── requirements.txt           ← (bo'sh — faqat stdlib)
│
├── core/
│   ├── routing_engine.py      ← Dijkstra + A* marshrutlash
│   └── traffic_manager.py     ← Real vaqt traffic boshqaruvi
│
├── models/
│   ├── ml_model.py            ← Gradient Boosting (scratch)
│   └── traffic_model.json     ← O'qitilgan model (auto-yaratiladi)
│
├── data/
│   ├── dataset_generator.py   ← Kaggle formatida dataset
│   └── traffic_dataset.csv    ← 60 kunlik ma'lumot (auto-yaratiladi)
│
├── templates/
│   └── index.html             ← Google Maps kabi UI
│
└── static/
    ├── css/
    │   └── style.css          ← Professional dark/light tema
    └── js/
        └── app.js             ← To'liq frontend mantiq
```

---

## 🤖 ML Model

### Algoritm: Gradient Boosting Regressor (scratch)
- **Paket yo'q** — NumPy, Scikit-learn ishlatilmagan
- **Feature Engineering:**
  - Sinus/cosinus encoding (soat, kun, oy)
  - Lag features (1h, 2h oldingi qiymatlar)
  - Rolling mean (3 soatlik o'rtacha)
  - Weather impact, hotspot factors
  - Rush hour flags
- **Dataset:** 60 kun × 24 soat × 20 segment = ~28,000 qator
- **Format:** Kaggle Traffic Dataset (Metro Interstate + Road Severity)

### O'qitish jarayoni:
```
[Dataset] 28,800 records generated
[ML] Training GradientBoosting (40 trees, lr=0.12)
  Tree 10/40 | Train MSE: 0.0821
  Tree 20/40 | Train MSE: 0.0643
  Tree 30/40 | Train MSE: 0.0521
  Tree 40/40 | Train MSE: 0.0445
[ML] Model saved → models/traffic_model.json
```

---

## 🛣 Toshkent Yo'l Grafi

| Statistika | Qiymat |
|-----------|--------|
| Tugunlar  | 29 ta (tumanlari, metro, bozorlar) |
| Qirralar  | 40 ta (ikki tomonlama = 80) |
| Yo'l turlari | local, arterial, boulevard, highway, ring_road |

---

## 🌐 API Endpoints

| Endpoint | Tavsif |
|----------|--------|
| `GET /api/status` | Server holati |
| `GET /api/nodes` | Barcha tugunlar |
| `GET /api/traffic` | Real vaqt traffic |
| `GET /api/traffic/geojson` | GeoJSON format |
| `GET /api/traffic/incidents` | Tirbandlik hodisalari |
| `GET /api/traffic/top` | Eng qattiq nuqtalar |
| `GET /api/route?from=X&to=Y` | Yo'l hisoblash |
| `GET /api/forecast?segment=SEG001` | 12 soat prognoz |
| `GET /api/model/info` | ML model statistika |

---

## ✨ Funksiyalar

| Funksiya | Tavsif |
|---------|--------|
| 🗺 Real xarita | OpenStreetMap (Leaflet.js) |
| 🤖 ML Bashorat | Gradient Boosting, 15s yangilanish |
| 🛣 3 Alternativ yo'l | Eng tez, eng qisqa, asosiy |
| 🚗 3D Navigatsiya | Animatsiyali harakatlanish |
| 📊 12h Prognoz | Grafik ko'rinishida |
| 🚦 Traffic Layer | Rang-barang tirbandlik qatlami |
| ⚠ Hodisalar | Real vaqt xabarlar |
| 🌙 Qorong'i/Yorug' | Tema almashtirish |
| 📡 Auto-refresh | 15 soniyada yangilanish |
| 📱 Responsive | Mobil moslashgan |

---

## ⚙ Texnik tafsilotlar

- **Til:** Python 3.8+ (faqat stdlib)
- **Frontend:** Vanilla JS + Leaflet.js + Chart.js
- **Server:** `http.server.HTTPServer`
- **ML:** Gradient Boosting (Decision Trees scratch)
- **Routing:** Dijkstra + Haversine mesafe
- **Ports:** 8080 (default)
