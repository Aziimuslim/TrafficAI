"""
ml_model.py
===========
Gradient Boosting Traffic Prediction Model
Scratch implementatsiya (numpy/sklearn yo'q)
Kaggle dataset asosida o'qitiladi

Features:
  hour, day_of_week, is_weekend, is_holiday,
  month, temperature_c, weather_encoded,
  segment_hotspot, speed_limit, lanes,
  lag_1h, lag_2h, rolling_mean_3h

Target: congestion_index (0.0 → 4.0)
"""

import math
import json
import os
import random
from collections import defaultdict


# ── Yordamchi funksiyalar ──────────────────────────────────────────────────────

def mean(lst):
    return sum(lst) / len(lst) if lst else 0.0

def variance(lst):
    if len(lst) < 2: return 0.0
    m = mean(lst)
    return sum((x - m) ** 2 for x in lst) / len(lst)

def clamp(val, lo, hi):
    return max(lo, min(hi, val))


# ── Decision Tree (Regression) ───────────────────────────────────────────────

class DecisionNode:
    __slots__ = ['feature', 'threshold', 'left', 'right', 'value']

    def __init__(self):
        self.feature   = None
        self.threshold = None
        self.left      = None
        self.right     = None
        self.value     = None  # leaf value


class DecisionTreeRegressor:
    def __init__(self, max_depth=4, min_samples=5):
        self.max_depth   = max_depth
        self.min_samples = min_samples
        self.root        = None

    def fit(self, X, y):
        self.root = self._build(X, y, depth=0)

    def _build(self, X, y, depth):
        node = DecisionNode()
        if depth >= self.max_depth or len(y) < self.min_samples:
            node.value = mean(y)
            return node

        best_feat, best_thresh, best_score = None, None, float('inf')
        n_features = len(X[0])

        # Feature subsample (sqrt)
        feat_idx = random.sample(range(n_features), max(1, int(math.sqrt(n_features))))

        for f in feat_idx:
            vals = sorted(set(row[f] for row in X))
            thresholds = [(vals[i] + vals[i+1]) / 2 for i in range(len(vals)-1)]
            for t in thresholds[:20]:  # max 20 threshold per feature
                left_y  = [y[i] for i, row in enumerate(X) if row[f] <= t]
                right_y = [y[i] for i, row in enumerate(X) if row[f] > t]
                if not left_y or not right_y:
                    continue
                score = (len(left_y) * variance(left_y) + len(right_y) * variance(right_y)) / len(y)
                if score < best_score:
                    best_score = score
                    best_feat  = f
                    best_thresh = t

        if best_feat is None:
            node.value = mean(y)
            return node

        node.feature   = best_feat
        node.threshold = best_thresh
        left_idx  = [i for i, row in enumerate(X) if row[best_feat] <= best_thresh]
        right_idx = [i for i, row in enumerate(X) if row[best_feat] > best_thresh]
        node.left  = self._build([X[i] for i in left_idx],  [y[i] for i in left_idx],  depth+1)
        node.right = self._build([X[i] for i in right_idx], [y[i] for i in right_idx], depth+1)
        return node

    def predict_one(self, x):
        node = self.root
        while node.value is None:
            if x[node.feature] <= node.threshold:
                node = node.left
            else:
                node = node.right
        return node.value

    def predict(self, X):
        return [self.predict_one(x) for x in X]


# ── Gradient Boosting Regressor ───────────────────────────────────────────────

class GradientBoostingTrafficModel:
    """
    Gradient Boosting Regressor
    L2 loss (MSE), shrinkage (learning rate)
    """
    def __init__(self, n_estimators=40, learning_rate=0.12, max_depth=4):
        self.n_estimators   = n_estimators
        self.learning_rate  = learning_rate
        self.max_depth      = max_depth
        self.trees          = []
        self.initial_pred   = 0.0
        self.feature_names  = []
        self.feature_importance = {}
        self.train_mse_history  = []

    # Feature extraction
    WEATHER_MAP = {"clear": 0, "cloudy": 1, "rain": 2, "fog": 3, "snow": 4, "windy": 5}
    ROAD_MAP    = {"local": 0, "arterial": 1, "boulevard": 1, "highway": 2, "ring_road": 3}

    SEGMENT_HOTSPOT = {
        "SEG005": 2.2, "SEG006": 1.9, "SEG003": 1.7,
        "SEG004": 1.6, "SEG017": 1.7
    }

    def extract_features(self, row, lag1=None, lag2=None, roll3=None):
        """CSV satırdan feature vector chiqarish"""
        h   = int(row["hour"])
        dow = int(row["day_of_week"])
        mon = int(row["month"])

        # Sinus/cosinus encoding for cyclical features
        sin_h  = math.sin(2 * math.pi * h / 24)
        cos_h  = math.cos(2 * math.pi * h / 24)
        sin_d  = math.sin(2 * math.pi * dow / 7)
        cos_d  = math.cos(2 * math.pi * dow / 7)
        sin_m  = math.sin(2 * math.pi * mon / 12)
        cos_m  = math.cos(2 * math.pi * mon / 12)

        weather  = self.WEATHER_MAP.get(row.get("weather", "clear"), 0)
        road_t   = self.ROAD_MAP.get(row.get("road_type", "arterial"), 1)
        hotspot  = self.SEGMENT_HOTSPOT.get(row.get("segment_id", ""), 1.0)
        temp     = float(row.get("temperature_c", 15))
        is_we    = int(row.get("is_weekend", 0))
        is_hol   = int(row.get("is_holiday", 0))
        lanes    = int(row.get("lanes", 4))
        sl       = float(row.get("speed_limit", 50))

        # Rush hour flags
        is_morning_rush = 1 if 7 <= h <= 9 else 0
        is_evening_rush = 1 if 17 <= h <= 20 else 0
        is_lunch        = 1 if 12 <= h <= 14 else 0
        is_night        = 1 if h < 6 or h >= 23 else 0

        # Rain/snow impact
        weather_impact = [0.0, 0.15, 0.45, 0.60, 0.90, 0.20][weather]

        feat = [
            h / 23,               # 0
            dow / 6,              # 1
            mon / 12,             # 2
            sin_h, cos_h,         # 3,4
            sin_d, cos_d,         # 5,6
            sin_m, cos_m,         # 7,8
            is_we,                # 9
            is_hol,               # 10
            is_morning_rush,      # 11
            is_evening_rush,      # 12
            is_lunch,             # 13
            is_night,             # 14
            weather / 5,          # 15
            weather_impact,       # 16
            temp / 40,            # 17
            road_t / 3,           # 18
            hotspot / 2.5,        # 19
            lanes / 6,            # 20
            sl / 80,              # 21
            lag1 if lag1 is not None else 1.0,   # 22
            lag2 if lag2 is not None else 1.0,   # 23
            roll3 if roll3 is not None else 1.0, # 24
        ]
        return feat

    def fit(self, rows):
        """Dataset bo'yicha model o'qitish"""
        print(f"[ML] Building lag features...")
        # Segment bo'yicha vaqt seriyasi
        seg_history = defaultdict(list)
        for r in rows:
            seg_history[r["segment_id"]].append((r["date_time"], float(r["congestion_index"])))

        for seg in seg_history:
            seg_history[seg].sort(key=lambda x: x[0])

        lag_map = {}
        for seg, hist in seg_history.items():
            for i, (dt, val) in enumerate(hist):
                lag1  = hist[i-1][1] if i >= 1 else None
                lag2  = hist[i-2][1] if i >= 2 else None
                roll3 = mean([h[1] for h in hist[max(0,i-3):i]]) if i >= 1 else None
                lag_map[(seg, dt)] = (lag1, lag2, roll3)

        print(f"[ML] Extracting features from {len(rows):,} rows...")
        X = []
        y = []
        for r in rows:
            key = (r["segment_id"], r["date_time"])
            lags = lag_map.get(key, (None, None, None))
            X.append(self.extract_features(r, *lags))
            y.append(float(r["congestion_index"]))

        # Sample for speed (use 20% of data)
        indices = random.sample(range(len(X)), min(len(X), 25000))
        X = [X[i] for i in indices]
        y = [y[i] for i in indices]

        print(f"[ML] Training GradientBoosting ({self.n_estimators} trees, lr={self.learning_rate})...")
        self.initial_pred = mean(y)
        residuals = [yi - self.initial_pred for yi in y]

        for t in range(self.n_estimators):
            tree = DecisionTreeRegressor(max_depth=self.max_depth, min_samples=8)
            tree.fit(X, residuals)
            preds = tree.predict(X)
            residuals = [r - self.learning_rate * p for r, p in zip(residuals, preds)]
            self.trees.append(tree)

            if (t + 1) % 10 == 0:
                # MSE hisoblash
                final_preds = self._predict_raw(X)
                mse = mean([(yi - pi) ** 2 for yi, pi in zip(y, final_preds)])
                self.train_mse_history.append(round(mse, 4))
                print(f"  Tree {t+1:3d}/{self.n_estimators} | Train MSE: {mse:.4f}")

        print("[ML] Training complete!")
        self._compute_feature_importance(X, y)

    def _predict_raw(self, X):
        preds = [self.initial_pred] * len(X)
        for tree in self.trees:
            tp = tree.predict(X)
            preds = [p + self.learning_rate * t for p, t in zip(preds, tp)]
        return preds

    def predict(self, row, lag1=None, lag2=None, roll3=None):
        """Bir qator uchun bashorat"""
        x = self.extract_features(row, lag1, lag2, roll3)
        pred = self.initial_pred
        for tree in self.trees:
            pred += self.learning_rate * tree.predict_one(x)
        return round(clamp(pred, 0.1, 4.0), 3)

    def predict_segment(self, segment_id, hour, day_of_week, month=6,
                        weather="clear", temperature=25, is_weekend=0,
                        is_holiday=0, lag1=None, lag2=None, roll3=None):
        """Segment uchun bashorat (to'g'ridan-to'g'ri parametrlar)"""
        from data.dataset_generator import SEGMENT_HOTSPOT
        row = {
            "hour": hour, "day_of_week": day_of_week, "month": month,
            "weather": weather, "temperature_c": temperature,
            "is_weekend": is_weekend, "is_holiday": is_holiday,
            "segment_id": segment_id, "road_type": "arterial",
            "lanes": 4, "speed_limit": 50
        }
        return self.predict(row, lag1, lag2, roll3)

    def _compute_feature_importance(self, X, y, n_perturb=500):
        """Permutation importance"""
        baseline = mean([(yi - pi)**2 for yi, pi in zip(y, self._predict_raw(X))])
        names = [
            "hour_norm", "dow_norm", "month_norm",
            "sin_hour", "cos_hour", "sin_dow", "cos_dow", "sin_month", "cos_month",
            "is_weekend", "is_holiday", "morning_rush", "evening_rush", "lunch", "night",
            "weather_code", "weather_impact", "temperature",
            "road_type", "hotspot", "lanes", "speed_limit",
            "lag_1h", "lag_2h", "rolling_3h"
        ]
        subs = random.sample(range(len(X)), min(n_perturb, len(X)))
        X_sub = [X[i] for i in subs]
        y_sub = [y[i] for i in subs]

        importances = {}
        for fi in range(len(names)):
            X_perm = [list(row) for row in X_sub]
            vals = [row[fi] for row in X_perm]
            random.shuffle(vals)
            for i, row in enumerate(X_perm):
                row[fi] = vals[i]
            perm_mse = mean([(yi - pi)**2 for yi, pi in zip(y_sub, self._predict_raw(X_perm))])
            importances[names[fi]] = round(max(0, perm_mse - baseline), 5)

        total = sum(importances.values()) or 1
        self.feature_importance = {k: round(v/total*100, 2) for k, v in importances.items()}

    def save(self, path="models/traffic_model.json"):
        """Modelni JSON ga saqlash"""
        os.makedirs(os.path.dirname(path), exist_ok=True)

        def node_to_dict(node):
            if node is None: return None
            if node.value is not None:
                return {"v": round(node.value, 6)}
            return {
                "f": node.feature,
                "t": round(node.threshold, 6),
                "l": node_to_dict(node.left),
                "r": node_to_dict(node.right)
            }

        data = {
            "initial_pred":       self.initial_pred,
            "learning_rate":      self.learning_rate,
            "n_estimators":       self.n_estimators,
            "feature_importance": self.feature_importance,
            "train_mse_history":  self.train_mse_history,
            "trees": [node_to_dict(tree.root) for tree in self.trees]
        }
        with open(path, "w") as f:
            json.dump(data, f, separators=(',', ':'))
        size_kb = os.path.getsize(path) / 1024
        print(f"[ML] Model saved → {path} ({size_kb:.1f} KB)")

    def load(self, path="models/traffic_model.json"):
        """JSON dan modelni yuklash"""
        with open(path, "r") as f:
            data = json.load(f)
        self.initial_pred       = data["initial_pred"]
        self.learning_rate      = data["learning_rate"]
        self.n_estimators       = data["n_estimators"]
        self.feature_importance = data.get("feature_importance", {})
        self.train_mse_history  = data.get("train_mse_history", [])

        def dict_to_node(d):
            if d is None: return None
            node = DecisionNode()
            if "v" in d:
                node.value = d["v"]
            else:
                node.feature   = d["f"]
                node.threshold = d["t"]
                node.left      = dict_to_node(d["l"])
                node.right     = dict_to_node(d["r"])
            return node

        self.trees = []
        for td in data["trees"]:
            tree = DecisionTreeRegressor()
            tree.root = dict_to_node(td)
            self.trees.append(tree)
        print(f"[ML] Model loaded from {path} ({self.n_estimators} trees)")


def train_and_save():
    """Dataset generatsiya + model o'qitish + saqlash"""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from data.dataset_generator import generate_dataset

    rows = generate_dataset(days=60, output_path="data/traffic_dataset.csv")
    model = GradientBoostingTrafficModel(n_estimators=40, learning_rate=0.12, max_depth=4)
    model.fit(rows)
    model.save("models/traffic_model.json")
    return model


def load_model():
    model = GradientBoostingTrafficModel()
    model.load("models/traffic_model.json")
    return model


if __name__ == "__main__":
    train_and_save()
