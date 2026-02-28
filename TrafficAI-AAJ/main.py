"""
main.py
=======
TrafficAI - Asosiy kirish nuqtasi
  1. Dataset generatsiya (Kaggle formati)
  2. ML Model o'qitish / yuklash
  3. Traffic Manager ishga tushirish
  4. Web server ishga tushirish

Ishlatish:
  python main.py              # Normal ishga tushirish
  python main.py --retrain    # Modelni qayta o'qitish
  python main.py --port 9000  # Boshqa port
"""

import os
import sys
import json
import argparse
import threading
import time
from datetime import datetime

# Project root
ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)


def print_banner():
    print("""
╔══════════════════════════════════════════════════════════╗
║                                                          ║
║        🗺  TrafficAI — Toshkent Navigatsiya             ║
║        ML asosida tirbandlik bashorat tizimi             ║
║                                                          ║
║        Kaggle dataset + Gradient Boosting (scratch)      ║
║                                                          ║
╚══════════════════════════════════════════════════════════╝
    """)


def setup_model(retrain=False):
    """Model yuklash yoki o'qitish"""
    model_path   = os.path.join(ROOT, "models", "traffic_model.json")
    dataset_path = os.path.join(ROOT, "data", "traffic_dataset.csv")

    from models.ml_model import GradientBoostingTrafficModel

    if not retrain and os.path.exists(model_path):
        print("[★] Mavjud model yuklanmoqda...")
        model = GradientBoostingTrafficModel()
        model.load(model_path)
        return model

    print("[★] Dataset generatsiya qilinmoqda (Kaggle formati)...")
    os.makedirs(os.path.join(ROOT, "data"),   exist_ok=True)
    os.makedirs(os.path.join(ROOT, "models"), exist_ok=True)

    from data.dataset_generator import generate_dataset
    rows = generate_dataset(days=60, output_path=dataset_path)

    print("[★] ML Model o'qitilmoqda (GradientBoosting scratch)...")
    model = GradientBoostingTrafficModel(n_estimators=40, learning_rate=0.12, max_depth=4)
    model.fit(rows)
    model.save(model_path)
    return model


def main():
    print_banner()
    parser = argparse.ArgumentParser(description="TrafficAI Server")
    parser.add_argument("--port",    type=int,  default=8080, help="HTTP port")
    parser.add_argument("--retrain", action="store_true",     help="Modelni qayta o'qitish")
    parser.add_argument("--host",    type=str,  default="0.0.0.0")
    args = parser.parse_args()

    # 1. Model
    model = setup_model(retrain=args.retrain)

    # 2. Traffic Manager
    print("[★] Traffic Manager ishga tushmoqda...")
    from core.traffic_manager import TrafficManager
    traffic = TrafficManager(model=model)
    traffic.start_realtime(interval=15)  # 15 soniyada yangilanish
    print(f"    {len(traffic.state)} segment monitoring qilinmoqda")

    # 3. Router
    from core.routing_engine import create_router
    router = create_router(traffic.get_state())

    # 4. Server
    from server import run_server
    run_server(host=args.host, port=args.port, router=router, traffic_manager=traffic)


if __name__ == "__main__":
    main()
