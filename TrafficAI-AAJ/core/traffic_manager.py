"""
traffic_manager.py
==================
Real vaqt traffic holati boshqaruvi
ML model bilan integratsiya
"""

import json
import math
import time
import threading
import random
from datetime import datetime
from core.routing_engine import EDGES, NODES


class TrafficManager:
    def __init__(self, model=None):
        self.model   = model
        self.state   = {}      # seg_id → congestion_index
        self.history = {}      # seg_id → [last 24h values]
        self._lock   = threading.Lock()
        self._compute_initial()

    # ── Hourly base profile ───────────────────────────────────────────────────
    HOURLY = [
        0.15,0.10,0.08,0.08,0.12,0.40,
        0.85,1.80,2.20,1.60,1.20,1.30,
        1.50,1.25,1.10,1.00,1.30,2.00,
        2.30,1.80,1.40,1.00,0.65,0.35
    ]
    HOTSPOTS = {
        "SEG005":2.2,"SEG006":1.9,"SEG003":1.7,"SEG004":1.6,"SEG017":1.7
    }

    def _predict_segment(self, edge):
        now = datetime.now()
        h   = now.hour
        dow = now.weekday()
        mon = now.month
        is_we  = 1 if dow >= 5 else 0

        if self.model:
            row = {
                "hour": h, "day_of_week": dow, "month": mon,
                "weather": "clear", "temperature_c": 20,
                "is_weekend": is_we, "is_holiday": 0,
                "segment_id": edge["id"],
                "road_type": edge.get("type","arterial"),
                "lanes": 4, "speed_limit": edge.get("speed", 50)
            }
            lag1  = self.state.get(edge["id"])
            lag2  = None
            roll3 = None
            hist  = self.history.get(edge["id"], [])
            if len(hist) >= 1: lag1  = hist[-1]
            if len(hist) >= 2: lag2  = hist[-2]
            if len(hist) >= 3: roll3 = sum(hist[-3:])/3
            try:
                return self.model.predict(row, lag1, lag2, roll3)
            except Exception:
                pass

        # Fallback: heuristic
        base   = self.HOURLY[h]
        wdfact = 0.75 if is_we else 1.0
        hot    = self.HOTSPOTS.get(edge["id"], 1.0)
        cf     = edge.get("cong_factor", 1.0)
        noise  = random.gauss(1.0, 0.07)
        val    = base * wdfact * hot * cf * noise
        return round(max(0.1, min(val, 4.0)), 3)

    def _compute_initial(self):
        for e in EDGES:
            val = self._predict_segment(e)
            self.state[e["id"]] = val
            self.history[e["id"]] = [val]

    def update_all(self):
        """Barcha segmentlar uchun ML bashorat yangilash"""
        with self._lock:
            for e in EDGES:
                val = self._predict_segment(e)
                self.state[e["id"]] = val
                hist = self.history.setdefault(e["id"], [])
                hist.append(val)
                if len(hist) > 24:
                    hist.pop(0)

    def start_realtime(self, interval=20):
        """Background threadda yangilash"""
        def loop():
            while True:
                time.sleep(interval)
                self.update_all()
        t = threading.Thread(target=loop, daemon=True)
        t.start()
        return t

    def get_state(self):
        with self._lock:
            return dict(self.state)

    def get_segment_detail(self, seg_id):
        """Segment to'liq ma'lumot"""
        cong = self.state.get(seg_id, 1.0)
        edge = next((e for e in EDGES if e["id"] == seg_id), None)
        if not edge:
            return None
        eff_speed = round(edge["speed"] / max(cong, 0.1))
        travel = round((edge["dist"] / eff_speed) * 60, 1)

        if cong < 1.2:   level, color, label = "low",    "#00ff9d", "Erkin"
        elif cong < 1.8: level, color, label = "medium", "#ff9900", "O'rtacha"
        elif cong < 2.5: level, color, label = "high",   "#ff4466", "Qattiq"
        else:            level, color, label = "jam",    "#cc0033", "Tiqilinch"

        return {
            "segment_id":   seg_id,
            "road":         edge["road"],
            "from_node":    edge["from"],
            "to_node":      edge["to"],
            "congestion":   round(cong, 3),
            "level":        level,
            "color":        color,
            "label":        label,
            "eff_speed":    eff_speed,
            "travel_min":   travel,
            "dist_km":      edge["dist"],
        }

    def get_all_traffic_geojson(self):
        """Barcha segmentlar GeoJSON formatda (xarita uchun)"""
        features = []
        for e in EDGES:
            fn = NODES.get(e["from"])
            tn = NODES.get(e["to"])
            if not fn or not tn:
                continue
            detail = self.get_segment_detail(e["id"])
            if not detail:
                continue

            # Interpol koordinatalar (ko'proq realistik ko'rinishi uchun)
            coords = [
                [fn["lng"], fn["lat"]],
                [(fn["lng"]+tn["lng"])/2 + random.gauss(0,0.002),
                 (fn["lat"]+tn["lat"])/2 + random.gauss(0,0.002)],
                [tn["lng"], tn["lat"]]
            ]

            features.append({
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": coords},
                "properties": {
                    "segment_id": e["id"],
                    "road":       e["road"],
                    "color":      detail["color"],
                    "weight":     3 + int(detail["congestion"]),
                    "label":      detail["label"],
                    "speed":      detail["eff_speed"],
                    "congestion": detail["congestion"],
                }
            })

        return {"type": "FeatureCollection", "features": features}

    def get_forecast_12h(self, seg_id):
        """Keyingi 12 soat bashorat"""
        now = datetime.now()
        edge = next((e for e in EDGES if e["id"] == seg_id), None)
        if not edge:
            return []

        result = []
        for i in range(12):
            h   = (now.hour + i) % 24
            dow = now.weekday()
            is_we = 1 if dow >= 5 else 0
            base  = self.HOURLY[h]
            hot   = self.HOTSPOTS.get(seg_id, 1.0)
            cf    = edge.get("cong_factor", 1.0)
            val   = base * (0.75 if is_we else 1.0) * hot * cf * random.gauss(1.0, 0.05)
            val   = round(max(0.1, min(val, 4.0)), 2)
            if val < 1.2:   color = "#00ff9d"
            elif val < 1.8: color = "#ff9900"
            elif val < 2.5: color = "#ff4466"
            else:           color = "#cc0033"
            result.append({"hour": h, "congestion": val, "color": color})
        return result

    def get_top_congested(self, n=8):
        return sorted(
            [self.get_segment_detail(e["id"]) for e in EDGES if self.get_segment_detail(e["id"])],
            key=lambda x: x["congestion"], reverse=True
        )[:n]

    def get_incidents(self):
        """Yuqori tirbandlikdagi joylarni 'incident' sifatida qaytarish"""
        incidents = []
        for e in EDGES:
            c = self.state.get(e["id"], 1.0)
            if c >= 2.0:
                fn = NODES.get(e["from"])
                tn = NODES.get(e["to"])
                if fn and tn:
                    t = "Jiddiy tiqilinch" if c >= 3.0 else "Qattiq tirbandlik"
                    incidents.append({
                        "lat":   (fn["lat"]+tn["lat"])/2,
                        "lng":   (fn["lng"]+tn["lng"])/2,
                        "road":  e["road"],
                        "type":  t,
                        "cong":  round(c, 2),
                        "color": "#cc0033" if c >= 3.0 else "#ff4466"
                    })
        return incidents
