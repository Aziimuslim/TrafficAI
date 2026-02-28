"""
dataset_generator.py
====================
Kaggle Traffic Dataset formatida Toshkent yo'l ma'lumotlarini
generatsiya qiladi. Real Kaggle datasetlari bilan bir xil struktura:
  - Metro Interstate Traffic Volume (kaggle.com)
  - Road Traffic Severity Classification (kaggle.com)
  - Traffic Prediction Dataset (kaggle.com)

Kolonlar:
  date_time, road_segment_id, from_node, to_node,
  traffic_volume, avg_speed_kmh, congestion_index,
  weather, temperature, is_holiday, day_of_week, hour,
  road_type, distance_km, incident, severity
"""

import csv
import json
import math
import random
import os
from datetime import datetime, timedelta

ROAD_SEGMENTS = [
    {"id": "SEG001", "from": "yunusobod",      "to": "shodlik",           "dist": 2.1,  "road": "Yunusobod ko'chasi",        "type": "arterial",  "lanes": 4, "speed_limit": 50},
    {"id": "SEG002", "from": "shodlik",        "to": "tashkent_city",     "dist": 1.5,  "road": "Islam Karimov ko'chasi",    "type": "highway",   "lanes": 6, "speed_limit": 60},
    {"id": "SEG003", "from": "tashkent_city",  "to": "amir_temur",        "dist": 1.2,  "road": "Amir Temur xiyoboni",       "type": "boulevard", "lanes": 4, "speed_limit": 50},
    {"id": "SEG004", "from": "amir_temur",     "to": "mustaqillik",       "dist": 1.8,  "road": "Mustaqillik ko'chasi",      "type": "boulevard", "lanes": 4, "speed_limit": 50},
    {"id": "SEG005", "from": "chorsu",         "to": "bunyodkor",         "dist": 0.8,  "road": "Chorsu bozor ko'chasi",     "type": "local",     "lanes": 2, "speed_limit": 35},
    {"id": "SEG006", "from": "bunyodkor",      "to": "shayhontohur",      "dist": 1.5,  "road": "Bunyodkor ko'chasi",        "type": "arterial",  "lanes": 4, "speed_limit": 50},
    {"id": "SEG007", "from": "shayhontohur",   "to": "olmazor",           "dist": 2.4,  "road": "Olmazor ko'chasi",          "type": "arterial",  "lanes": 4, "speed_limit": 45},
    {"id": "SEG008", "from": "olmazor",        "to": "uchtepa",           "dist": 2.8,  "road": "Uchtepa yo'li",             "type": "highway",   "lanes": 6, "speed_limit": 60},
    {"id": "SEG009", "from": "uchtepa",        "to": "chilonzor",         "dist": 3.2,  "road": "Chilonzor ko'chasi",        "type": "arterial",  "lanes": 4, "speed_limit": 55},
    {"id": "SEG010", "from": "mirzo_ulugbek",  "to": "buyuk_ipak",        "dist": 1.9,  "road": "Buyuk Ipak Yo'li",          "type": "highway",   "lanes": 6, "speed_limit": 60},
    {"id": "SEG011", "from": "ring_road_n",    "to": "yunusobod",         "dist": 4.2,  "road": "Tashqi Halqa Yo'l",        "type": "ring_road", "lanes": 6, "speed_limit": 80},
    {"id": "SEG012", "from": "airport",        "to": "mustaqillik",       "dist": 4.5,  "road": "Aeroport yo'li",            "type": "highway",   "lanes": 4, "speed_limit": 70},
    {"id": "SEG013", "from": "sergeli",        "to": "chilonzor",         "dist": 6.8,  "road": "Janubi-G'arbiy yo'l",      "type": "highway",   "lanes": 4, "speed_limit": 65},
    {"id": "SEG014", "from": "yashnobod",      "to": "bektemir",          "dist": 3.5,  "road": "Bektemir yo'li",            "type": "arterial",  "lanes": 4, "speed_limit": 65},
    {"id": "SEG015", "from": "navoi",          "to": "minor",             "dist": 0.7,  "road": "Navoiy ko'chasi",           "type": "local",     "lanes": 2, "speed_limit": 40},
    {"id": "SEG016", "from": "samarqand_darvoza", "to": "ttu",            "dist": 1.0,  "road": "TTU yo'li",                 "type": "arterial",  "lanes": 4, "speed_limit": 55},
    {"id": "SEG017", "from": "global_bazar",   "to": "chilonzor",         "dist": 1.8,  "road": "Global Bozor yo'li",        "type": "local",     "lanes": 2, "speed_limit": 40},
    {"id": "SEG018", "from": "ippodrom",       "to": "yashnobod",         "dist": 4.0,  "road": "Sharqiy magistral",         "type": "highway",   "lanes": 4, "speed_limit": 65},
    {"id": "SEG019", "from": "ttu",            "to": "samarqand_darvoza", "dist": 1.2,  "road": "Samarqand Darvoza",         "type": "arterial",  "lanes": 4, "speed_limit": 50},
    {"id": "SEG020", "from": "ring_road_e",    "to": "yashnobod",         "dist": 3.0,  "road": "Sharqiy Halqa",             "type": "ring_road", "lanes": 4, "speed_limit": 70},
]

WEATHER_CONDITIONS = ["clear", "cloudy", "rain", "fog", "snow", "windy"]
WEATHER_WEIGHTS    = [0.45,    0.25,     0.15,   0.08,  0.04,   0.03]
INCIDENTS          = ["none", "accident", "road_work", "event", "breakdown"]
INCIDENT_WEIGHTS   = [0.85,  0.06,       0.05,        0.02,    0.02]

# Soatlik asosiy traffic profil (0-23)
HOURLY_PROFILE = [
    0.15, 0.10, 0.08, 0.08, 0.12, 0.40,  # 00-05
    0.85, 1.80, 2.20, 1.60, 1.20, 1.30,  # 06-11
    1.50, 1.25, 1.10, 1.00, 1.30, 2.00,  # 12-17
    2.30, 1.80, 1.40, 1.00, 0.65, 0.35   # 18-23
]

SEGMENT_HOTSPOT = {
    "SEG005": 2.2,  # Chorsu
    "SEG006": 1.9,  # Bunyodkor
    "SEG003": 1.7,  # Amir Temur
    "SEG004": 1.6,  # Mustaqillik
    "SEG017": 1.7,  # Global Bozor
}

HOLIDAYS_2024 = {
    "2024-01-01", "2024-03-08", "2024-03-21", "2024-03-22", "2024-03-23",
    "2024-04-10", "2024-05-09", "2024-06-16", "2024-06-17",
    "2024-09-01", "2024-10-01", "2024-12-08"
}


def weighted_choice(items, weights):
    r = random.random()
    cumulative = 0.0
    for item, w in zip(items, weights):
        cumulative += w
        if r <= cumulative:
            return item
    return items[-1]


def generate_traffic_record(segment, dt: datetime):
    h   = dt.hour
    dow = dt.weekday()  # 0=Mon, 6=Sun
    date_str = dt.strftime("%Y-%m-%d")

    is_holiday = 1 if date_str in HOLIDAYS_2024 else 0
    is_weekend = 1 if dow >= 5 else 0

    # Bazaviy profil
    base = HOURLY_PROFILE[h]
    weekend_factor = 0.75 if is_weekend else 1.0
    holiday_factor = 0.60 if is_holiday else 1.0
    hotspot_factor = SEGMENT_HOTSPOT.get(segment["id"], 1.0)

    weather = weighted_choice(WEATHER_CONDITIONS, WEATHER_WEIGHTS)
    weather_factor = {"clear": 1.0, "cloudy": 1.05, "rain": 1.35,
                      "fog": 1.50, "snow": 1.80, "windy": 1.10}[weather]

    incident = weighted_choice(INCIDENTS, INCIDENT_WEIGHTS)
    incident_factor = {"none": 1.0, "accident": 1.8, "road_work": 1.5,
                       "event": 1.4, "breakdown": 1.3}[incident]

    noise = random.gauss(1.0, 0.08)
    congestion_idx = base * weekend_factor * holiday_factor * hotspot_factor * weather_factor * incident_factor * noise
    congestion_idx = max(0.05, min(congestion_idx, 4.0))
    congestion_idx = round(congestion_idx, 3)

    # Tezlik hisoblash
    free_flow = segment["speed_limit"]
    avg_speed = free_flow / congestion_idx
    avg_speed = round(max(5.0, min(avg_speed, free_flow * 1.05)), 1)

    # Traffic volume (mashina/soat)
    max_capacity = segment["lanes"] * 1800  # veh/hour/lane
    volume = int(max_capacity * min(congestion_idx / 3.0, 1.0) * random.uniform(0.85, 1.15))

    # Og'irlik indeksi (0-10)
    severity = round(min(congestion_idx / 4.0 * 10, 10.0), 1)

    temperature = {
        1: random.gauss(-2, 4), 2: random.gauss(2, 4),
        3: random.gauss(10, 5), 4: random.gauss(17, 5),
        5: random.gauss(23, 4), 6: random.gauss(29, 4),
        7: random.gauss(32, 3), 8: random.gauss(31, 3),
        9: random.gauss(24, 4), 10: random.gauss(16, 5),
        11: random.gauss(8, 4),  12: random.gauss(1, 4)
    }.get(dt.month, random.gauss(15, 8))

    travel_time = round((segment["dist"] / avg_speed) * 60, 2)

    return {
        "date_time":       dt.strftime("%Y-%m-%d %H:%M:%S"),
        "year":            dt.year,
        "month":           dt.month,
        "day":             dt.day,
        "hour":            h,
        "day_of_week":     dow,
        "is_weekend":      is_weekend,
        "is_holiday":      is_holiday,
        "segment_id":      segment["id"],
        "from_node":       segment["from"],
        "to_node":         segment["to"],
        "road_name":       segment["road"],
        "road_type":       segment["type"],
        "lanes":           segment["lanes"],
        "speed_limit":     segment["speed_limit"],
        "distance_km":     segment["dist"],
        "traffic_volume":  volume,
        "avg_speed_kmh":   avg_speed,
        "congestion_index":congestion_idx,
        "travel_time_min": travel_time,
        "weather":         weather,
        "temperature_c":   round(temperature, 1),
        "incident":        incident,
        "severity_score":  severity,
    }


def generate_dataset(days=90, output_path="data/traffic_dataset.csv"):
    """90 kunlik soatlik ma'lumot generatsiya qilish (Kaggle formati)"""
    random.seed(42)
    start_date = datetime(2024, 1, 1, 0, 0, 0)
    records = []

    print(f"[Dataset] Generating {days * 24 * len(ROAD_SEGMENTS):,} records...")

    for day_offset in range(days):
        dt_day = start_date + timedelta(days=day_offset)
        for hour in range(24):
            dt = dt_day.replace(hour=hour)
            for seg in ROAD_SEGMENTS:
                records.append(generate_traffic_record(seg, dt))

    os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)

    print(f"[Dataset] Saved {len(records):,} records → {output_path}")
    return records


def load_dataset(path="data/traffic_dataset.csv"):
    if not os.path.exists(path):
        generate_dataset(output_path=path)
    rows = []
    with open(path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


if __name__ == "__main__":
    generate_dataset(days=90)
