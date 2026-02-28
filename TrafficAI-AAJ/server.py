"""
server.py
=========
Python stdlib HTTP server (Flask yo'q)
REST API + Static files servisi
"""

import json
import os
import sys
import threading
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime


class TrafficAPIHandler(BaseHTTPRequestHandler):
    # app state - server init qilganida beriladi
    router  = None
    traffic = None

    def log_message(self, fmt, *args):
        ts = datetime.now().strftime("%H:%M:%S")
        print(f"  [{ts}] {fmt % args}")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path   = parsed.path
        params = urllib.parse.parse_qs(parsed.query)

        # ── API endpoints ────────────────────────────────────────────────────

        if path == "/api/traffic":
            self._json(self._api_traffic())

        elif path == "/api/traffic/geojson":
            self._json(self.traffic.get_all_traffic_geojson())

        elif path == "/api/traffic/incidents":
            self._json({"incidents": self.traffic.get_incidents()})

        elif path == "/api/traffic/top":
            self._json({"congested": self.traffic.get_top_congested(8)})

        elif path == "/api/route":
            frm  = params.get("from", [None])[0]
            to   = params.get("to",   [None])[0]
            if not frm or not to:
                self._error(400, "from ve to parametrlari kerak")
                return
            state   = self.traffic.get_state()
            rtr     = self.router.__class__(self.router.adj, state)
            routes  = rtr.find_alternatives(frm, to)
            if not routes:
                self._error(404, f"'{frm}' dan '{to}' ga yo'l topilmadi")
                return
            self._json({"routes": routes, "from": frm, "to": to})

        elif path == "/api/forecast":
            seg  = params.get("segment", [None])[0]
            if not seg:
                self._error(400, "segment parametri kerak")
                return
            data = self.traffic.get_forecast_12h(seg)
            self._json({"segment": seg, "forecast": data})

        elif path == "/api/nodes":
            from core.routing_engine import NODES
            self._json({"nodes": NODES})

        elif path == "/api/model/info":
            self._json(self._api_model_info())

        elif path == "/api/status":
            self._json({
                "status":   "online",
                "time":     datetime.now().isoformat(),
                "segments": len(self.traffic.state),
                "model":    "GradientBoosting (scratch)",
            })

        # ── Static files ─────────────────────────────────────────────────────
        else:
            self._serve_static(path)

    def _api_traffic(self):
        from core.routing_engine import EDGES, NODES
        result = {}
        for seg_id, cong in self.traffic.state.items():
            d = self.traffic.get_segment_detail(seg_id)
            if d:
                result[seg_id] = d
        return result

    def _api_model_info(self):
        m = self.traffic.model
        if not m:
            return {"model": None}
        return {
            "type":               "GradientBoosting",
            "n_estimators":       m.n_estimators,
            "learning_rate":      m.learning_rate,
            "max_depth":          m.max_depth,
            "train_mse_history":  m.train_mse_history,
            "feature_importance": m.feature_importance,
        }

    def _serve_static(self, path):
        if path == "/" or path == "":
            path = "/index.html"

        # Map paths to filesystem
        static_root = os.path.join(os.path.dirname(__file__), "static")
        tmpl_root   = os.path.join(os.path.dirname(__file__), "templates")

        # Try templates first for .html
        if path.endswith(".html"):
            fp = os.path.join(tmpl_root, path.lstrip("/"))
        else:
            fp = os.path.join(static_root, path.lstrip("/").replace("/", os.sep))

        if not os.path.isfile(fp):
            self._error(404, f"Fayl topilmadi: {path}")
            return

        ext = os.path.splitext(fp)[1].lower()
        ct_map = {
            ".html": "text/html; charset=utf-8",
            ".css":  "text/css",
            ".js":   "application/javascript",
            ".json": "application/json",
            ".png":  "image/png",
            ".ico":  "image/x-icon",
            ".svg":  "image/svg+xml",
            ".woff2":"font/woff2",
        }
        content_type = ct_map.get(ext, "application/octet-stream")

        with open(fp, "rb") as f:
            data = f.read()

        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(data)

    def _json(self, data):
        body = json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _error(self, code, msg):
        body = json.dumps({"error": msg}).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def make_handler(router, traffic_manager):
    class Handler(TrafficAPIHandler):
        pass
    Handler.router  = router
    Handler.traffic = traffic_manager
    return Handler


def run_server(host="0.0.0.0", port=8080, router=None, traffic_manager=None):
    handler = make_handler(router, traffic_manager)
    httpd   = HTTPServer((host, port), handler)
    print(f"\n{'='*55}")
    print(f"  🗺  TrafficAI Server ishga tushdi!")
    print(f"  📡  http://localhost:{port}")
    print(f"  📊  API: http://localhost:{port}/api/status")
    print(f"{'='*55}\n")
    httpd.serve_forever()
