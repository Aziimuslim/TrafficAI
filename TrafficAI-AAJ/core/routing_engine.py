"""
routing_engine.py
=================
Toshkent yo'l grafi va marshrutlash
- Dijkstra algoritmi (ML traffic weights bilan)
- A* heuristik qidiruv
- Ko'p alternativ yo'llar
- Yo'nalish instruksiyalari (maneuvers)
"""

import math
import heapq


# ── Toshkent Grafi ─────────────────────────────────────────────────────────────

NODES = {
    "yunusobod":         {"name": "Yunusobod",              "lat": 41.3295, "lng": 69.3082, "district": "Yunusobod"},
    "chilonzor":         {"name": "Chilonzor",              "lat": 41.2982, "lng": 69.2178, "district": "Chilonzor"},
    "mirzo_ulugbek":     {"name": "Mirzo Ulug'bek",        "lat": 41.3123, "lng": 69.3456, "district": "Mirzo Ulug'bek"},
    "shayhontohur":      {"name": "Shayhontohur",           "lat": 41.3101, "lng": 69.2678, "district": "Shayhontohur"},
    "olmazor":           {"name": "Olmazor",                "lat": 41.3350, "lng": 69.2540, "district": "Olmazor"},
    "uchtepa":           {"name": "Uchtepa",                "lat": 41.3200, "lng": 69.2088, "district": "Uchtepa"},
    "bektemir":          {"name": "Bektemir",               "lat": 41.2600, "lng": 69.3450, "district": "Bektemir"},
    "sergeli":           {"name": "Sergeli",                "lat": 41.2380, "lng": 69.2650, "district": "Sergeli"},
    "yashnobod":         {"name": "Yashnobod",              "lat": 41.2720, "lng": 69.3320, "district": "Yashnobod"},
    "chorsu":            {"name": "Chorsu",                 "lat": 41.3243, "lng": 69.2576, "district": "Markaz"},
    "mustaqillik":       {"name": "Mustaqillik Maydoni",    "lat": 41.2995, "lng": 69.2403, "district": "Markaz"},
    "amir_temur":        {"name": "Amir Temur Xiyoboni",   "lat": 41.3090, "lng": 69.2780, "district": "Markaz"},
    "navoi":             {"name": "Alisher Navoiy",         "lat": 41.3095, "lng": 69.2820, "district": "Markaz"},
    "buyuk_ipak":        {"name": "Buyuk Ipak Yo'li",      "lat": 41.3148, "lng": 69.3010, "district": "Markaz"},
    "yangi_uzbekiston":  {"name": "Yangi O'zbekiston",     "lat": 41.3420, "lng": 69.3000, "district": "Yunusobod"},
    "tashkent_city":     {"name": "Tashkent City",          "lat": 41.3135, "lng": 69.2960, "district": "Markaz"},
    "shodlik":           {"name": "Shodlik",                "lat": 41.3220, "lng": 69.3005, "district": "Yunusobod"},
    "tinchlik":          {"name": "Tinchlik",               "lat": 41.3180, "lng": 69.2870, "district": "Markaz"},
    "minor":             {"name": "Minor",                  "lat": 41.3062, "lng": 69.2792, "district": "Markaz"},
    "ippodrom":          {"name": "Ippodromi",              "lat": 41.3052, "lng": 69.3240, "district": "Mirzo Ulug'bek"},
    "global_bazar":      {"name": "Global Bozor",           "lat": 41.2878, "lng": 69.2560, "district": "Chilonzor"},
    "samarqand_darvoza": {"name": "Samarqand Darvoza",      "lat": 41.3360, "lng": 69.2840, "district": "Olmazor"},
    "bunyodkor":         {"name": "Bunyodkor",              "lat": 41.3210, "lng": 69.2700, "district": "Shayhontohur"},
    "keles":             {"name": "Keles yo'li",            "lat": 41.2500, "lng": 69.2180, "district": "Sergeli"},
    "ring_road_n":       {"name": "Ring Yo'l (Shimol)",    "lat": 41.3680, "lng": 69.3200, "district": "Tashqi"},
    "ring_road_e":       {"name": "Ring Yo'l (Sharq)",     "lat": 41.2980, "lng": 69.4000, "district": "Tashqi"},
    "airport":           {"name": "Toshkent Aeroporti",     "lat": 41.2580, "lng": 69.2813, "district": "Yakkasaroy"},
    "ttu":               {"name": "TTU",                    "lat": 41.3430, "lng": 69.2900, "district": "Olmazor"},
    "shayxantaxur":      {"name": "Shayxantahur markaz",   "lat": 41.3248, "lng": 69.2560, "district": "Shayhontohur"},
}

EDGES = [
    {"id":"SEG001","from":"yunusobod","to":"shodlik","dist":2.1,"road":"Yunusobod ko'chasi","type":"arterial","speed":50,"cong_factor":1.2},
    {"id":"SEG002","from":"shodlik","to":"tashkent_city","dist":1.5,"road":"Islam Karimov ko'chasi","type":"highway","speed":60,"cong_factor":1.4},
    {"id":"SEG003","from":"tashkent_city","to":"amir_temur","dist":1.2,"road":"Amir Temur xiyoboni","type":"boulevard","speed":50,"cong_factor":1.7},
    {"id":"SEG004","from":"amir_temur","to":"mustaqillik","dist":1.8,"road":"Mustaqillik ko'chasi","type":"boulevard","speed":50,"cong_factor":1.6},
    {"id":"SEG005","from":"chorsu","to":"bunyodkor","dist":0.8,"road":"Chorsu bozor ko'chasi","type":"local","speed":35,"cong_factor":2.2},
    {"id":"SEG006","from":"bunyodkor","to":"shayhontohur","dist":1.5,"road":"Bunyodkor ko'chasi","type":"arterial","speed":50,"cong_factor":1.9},
    {"id":"SEG007","from":"shayhontohur","to":"olmazor","dist":2.4,"road":"Olmazor ko'chasi","type":"arterial","speed":45,"cong_factor":1.3},
    {"id":"SEG008","from":"olmazor","to":"uchtepa","dist":2.8,"road":"Uchtepa yo'li","type":"highway","speed":60,"cong_factor":1.1},
    {"id":"SEG009","from":"uchtepa","to":"chilonzor","dist":3.2,"road":"Chilonzor ko'chasi","type":"arterial","speed":55,"cong_factor":1.2},
    {"id":"SEG010","from":"mirzo_ulugbek","to":"buyuk_ipak","dist":1.9,"road":"Buyuk Ipak Yo'li","type":"highway","speed":60,"cong_factor":1.2},
    {"id":"SEG011","from":"ring_road_n","to":"yunusobod","dist":4.2,"road":"Tashqi Halqa Yo'l","type":"ring_road","speed":80,"cong_factor":0.9},
    {"id":"SEG012","from":"airport","to":"mustaqillik","dist":4.5,"road":"Aeroport yo'li","type":"highway","speed":70,"cong_factor":1.1},
    {"id":"SEG013","from":"sergeli","to":"chilonzor","dist":6.8,"road":"Janubi-G'arbiy yo'l","type":"highway","speed":65,"cong_factor":1.0},
    {"id":"SEG014","from":"yashnobod","to":"bektemir","dist":3.5,"road":"Bektemir yo'li","type":"arterial","speed":65,"cong_factor":1.0},
    {"id":"SEG015","from":"navoi","to":"minor","dist":0.7,"road":"Navoiy ko'chasi","type":"local","speed":40,"cong_factor":1.1},
    {"id":"SEG016","from":"ttu","to":"samarqand_darvoza","dist":1.0,"road":"TTU yo'li","type":"arterial","speed":55,"cong_factor":1.0},
    {"id":"SEG017","from":"global_bazar","to":"chilonzor","dist":1.8,"road":"Global Bozor yo'li","type":"local","speed":40,"cong_factor":1.7},
    {"id":"SEG018","from":"ippodrom","to":"yashnobod","dist":4.0,"road":"Sharqiy magistral","type":"highway","speed":65,"cong_factor":1.1},
    {"id":"SEG019","from":"ttu","to":"yunusobod","dist":1.5,"road":"Yunusobod shimoli","type":"arterial","speed":60,"cong_factor":1.0},
    {"id":"SEG020","from":"ring_road_e","to":"yashnobod","dist":3.0,"road":"Sharqiy Halqa","type":"ring_road","speed":70,"cong_factor":0.95},
    {"id":"SEG021","from":"mustaqillik","to":"shayhontohur","dist":2.1,"road":"Shayhontohur ko'chasi","type":"arterial","speed":45,"cong_factor":1.4},
    {"id":"SEG022","from":"amir_temur","to":"bunyodkor","dist":1.8,"road":"Amir Temur-Bunyodkor","type":"boulevard","speed":50,"cong_factor":1.6},
    {"id":"SEG023","from":"navoi","to":"amir_temur","dist":0.5,"road":"Navoiy-Amir Temur","type":"boulevard","speed":45,"cong_factor":1.5},
    {"id":"SEG024","from":"tinchlik","to":"navoi","dist":0.7,"road":"Tinchlik ko'chasi","type":"local","speed":50,"cong_factor":1.1},
    {"id":"SEG025","from":"shodlik","to":"tinchlik","dist":0.9,"road":"Shodlik-Tinchlik","type":"local","speed":45,"cong_factor":1.3},
    {"id":"SEG026","from":"buyuk_ipak","to":"tashkent_city","dist":1.0,"road":"Tashkent City yo'li","type":"highway","speed":55,"cong_factor":1.3},
    {"id":"SEG027","from":"mirzo_ulugbek","to":"ippodrom","dist":1.4,"road":"Ippodrom yo'li","type":"arterial","speed":60,"cong_factor":1.0},
    {"id":"SEG028","from":"samarqand_darvoza","to":"olmazor","dist":1.2,"road":"Samarqand Darvoza-Olmazor","type":"arterial","speed":50,"cong_factor":1.4},
    {"id":"SEG029","from":"minor","to":"mustaqillik","dist":1.2,"road":"Minor-Mustaqillik","type":"arterial","speed":50,"cong_factor":1.0},
    {"id":"SEG030","from":"minor","to":"global_bazar","dist":2.5,"road":"Global Bozor yo'li","type":"local","speed":45,"cong_factor":1.5},
    {"id":"SEG031","from":"olmazor","to":"samarqand_darvoza","dist":1.5,"road":"Olmazor-Samarqand Darvoza","type":"arterial","speed":50,"cong_factor":1.3},
    {"id":"SEG032","from":"sergeli","to":"keles","dist":3.0,"road":"Keles yo'li","type":"highway","speed":70,"cong_factor":0.9},
    {"id":"SEG033","from":"bektemir","to":"sergeli","dist":5.2,"road":"Janubiy yo'l","type":"highway","speed":60,"cong_factor":1.1},
    {"id":"SEG034","from":"ring_road_n","to":"mirzo_ulugbek","dist":3.5,"road":"Tashqi Halqa Yo'l","type":"ring_road","speed":80,"cong_factor":0.9},
    {"id":"SEG035","from":"airport","to":"sergeli","dist":3.8,"road":"Aeroport-Sergeli","type":"highway","speed":65,"cong_factor":1.0},
    {"id":"SEG036","from":"shayxantaxur","to":"olmazor","dist":2.4,"road":"Shayxantahur-Olmazor","type":"arterial","speed":45,"cong_factor":1.3},
    {"id":"SEG037","from":"chorsu","to":"shayxantaxur","dist":0.6,"road":"Eski shahar","type":"local","speed":30,"cong_factor":2.2},
    {"id":"SEG038","from":"yunusobod","to":"yangi_uzbekiston","dist":1.8,"road":"Yangi O'zbekiston yo'li","type":"boulevard","speed":60,"cong_factor":1.1},
    {"id":"SEG039","from":"yangi_uzbekiston","to":"ttu","dist":1.2,"road":"TTU-Yangi O'zbekiston","type":"arterial","speed":55,"cong_factor":1.0},
    {"id":"SEG040","from":"tashkent_city","to":"shodlik","dist":0.8,"road":"Shodlik ko'chasi","type":"local","speed":50,"cong_factor":1.2},
]


def build_adjacency():
    adj = {nid: [] for nid in NODES}
    for e in EDGES:
        adj[e["from"]].append(e)
        rev = dict(e)
        rev["from"], rev["to"] = e["to"], e["from"]
        adj[e["to"]].append(rev)
    return adj


ADJ = build_adjacency()


def haversine(lat1, lng1, lat2, lng2):
    R = 6371.0
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)**2
    return R * 2 * math.asin(math.sqrt(a))


def bearing(lat1, lng1, lat2, lng2):
    lat1, lat2 = math.radians(lat1), math.radians(lat2)
    dlng = math.radians(lng2 - lng1)
    y = math.sin(dlng) * math.cos(lat2)
    x = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlng)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def get_turn_instruction(bear_diff):
    if bear_diff < -135 or bear_diff > 135:
        return "↩ Orqaga qayting"
    elif bear_diff < -45:
        return "↰ Chapga buriling"
    elif bear_diff < -15:
        return "↖ Biroz chapga"
    elif bear_diff < 15:
        return "↑ To'g'ri davom eting"
    elif bear_diff < 45:
        return "↗ Biroz o'ngga"
    else:
        return "↱ O'ngga buriling"


def compute_travel_time(dist, speed, congestion):
    """Yo'l vaqti (minutlarda)"""
    eff_speed = speed / max(congestion, 0.1)
    return (dist / eff_speed) * 60


# ── Dijkstra Router ────────────────────────────────────────────────────────────

class TrafficRouter:
    def __init__(self, adj, traffic_state=None):
        self.adj = adj
        self.traffic_state = traffic_state or {}

    def get_congestion(self, seg_id, fallback=1.0):
        return self.traffic_state.get(seg_id, fallback)

    def dijkstra(self, start, end, mode="fastest"):
        """
        mode: 'fastest' | 'shortest' | 'eco' (avoid highways)
        Returns: { path, edges, total_dist, total_time, maneuvers }
        """
        if start not in self.adj or end not in self.adj:
            return None

        dist_map = {n: float('inf') for n in self.adj}
        time_map = {n: float('inf') for n in self.adj}
        prev     = {n: None for n in self.adj}
        prev_edge= {n: None for n in self.adj}

        dist_map[start] = 0.0
        time_map[start] = 0.0

        # heap: (cost, node)
        heap = [(0.0, start)]

        while heap:
            cost, u = heapq.heappop(heap)
            if u == end:
                break

            for edge in self.adj.get(u, []):
                v = edge["to"]
                cong = self.get_congestion(edge["id"])
                t = compute_travel_time(edge["dist"], edge["speed"], cong)

                if mode == "fastest":
                    edge_cost = t
                elif mode == "shortest":
                    edge_cost = edge["dist"]
                elif mode == "eco":
                    # Avoid high-speed roads
                    penalty = 1.5 if edge["type"] in ("highway", "ring_road") else 1.0
                    edge_cost = edge["dist"] * penalty
                else:
                    edge_cost = t

                new_dist = dist_map[u] + edge["dist"]
                new_time = time_map[u] + t
                new_cost = cost + edge_cost

                if new_cost < (time_map[v] if mode == "fastest" else dist_map[v]):
                    dist_map[v] = new_dist
                    time_map[v] = new_time
                    prev[v]      = u
                    prev_edge[v] = edge
                    heapq.heappush(heap, (new_cost, v))

        if prev[end] is None and end != start:
            return None

        # Reconstruct path
        path = []
        edges = []
        cur = end
        while cur is not None:
            path.append(cur)
            if prev_edge[cur]:
                edges.append(prev_edge[cur])
            cur = prev[cur]

        path.reverse()
        edges.reverse()

        maneuvers = self._build_maneuvers(path, edges)

        return {
            "path": path,
            "edges": edges,
            "coords": [[NODES[n]["lat"], NODES[n]["lng"]] for n in path],
            "total_dist": round(dist_map[end], 2),
            "total_time": round(time_map[end]),
            "maneuvers": maneuvers,
        }

    def _build_maneuvers(self, path, edges):
        maneuvers = []
        for i, edge in enumerate(edges):
            node = NODES[edge["from"]]
            next_node = NODES[edge["to"]]
            cong = self.get_congestion(edge["id"])
            eff_speed = round(edge["speed"] / max(cong, 0.1))

            instr = "↑ To'g'ri davom eting"
            if i > 0:
                prev_e = edges[i-1]
                pn = NODES[prev_e["from"]]
                b1 = bearing(pn["lat"], pn["lng"], node["lat"], node["lng"])
                b2 = bearing(node["lat"], node["lng"], next_node["lat"], next_node["lng"])
                diff = b2 - b1
                if diff > 180: diff -= 360
                if diff < -180: diff += 360
                instr = get_turn_instruction(diff)

            cong_label = "Erkin"
            color = "#00ff9d"
            if cong >= 3.0:   cong_label = "Tiqilinch"; color = "#cc0033"
            elif cong >= 2.0: cong_label = "Qattiq";    color = "#ff4466"
            elif cong >= 1.4: cong_label = "O'rtacha";  color = "#ff9900"

            t = compute_travel_time(edge["dist"], edge["speed"], cong)

            maneuvers.append({
                "instruction":    instr,
                "road":           edge["road"],
                "dist":           round(edge["dist"], 2),
                "time_min":       round(t, 1),
                "speed":          eff_speed,
                "congestion":     round(cong, 2),
                "cong_label":     cong_label,
                "cong_color":     color,
                "from_node":      edge["from"],
                "to_node":        edge["to"],
                "segment_id":     edge["id"],
            })

        if maneuvers:
            last_node = NODES[path[-1]]
            maneuvers.append({
                "instruction": "🏁 Manzilga yetib keldingiz!",
                "road": last_node["name"],
                "dist": 0, "time_min": 0, "speed": 0,
                "congestion": 0, "cong_label": "", "cong_color": "#00ff9d",
                "from_node": path[-1], "to_node": path[-1],
                "segment_id": ""
            })

        return maneuvers

    def find_alternatives(self, start, end):
        """3 ta alternativ yo'l"""
        routes = []

        r1 = self.dijkstra(start, end, mode="fastest")
        if r1: routes.append({**r1, "mode": "fastest", "label": "Eng Tez"})

        r2 = self.dijkstra(start, end, mode="shortest")
        if r2 and (not r1 or r2["path"] != r1["path"]):
            routes.append({**r2, "mode": "shortest", "label": "Eng Qisqa"})

        r3 = self.dijkstra(start, end, mode="eco")
        if r3 and all(r3["path"] != r["path"] for r in routes):
            routes.append({**r3, "mode": "eco", "label": "Asosiy Yo'l"})

        # Traffic score
        for r in routes:
            congs = [self.get_congestion(e["id"]) for e in r["edges"]]
            r["avg_congestion"] = round(sum(congs)/len(congs), 2) if congs else 1.0
            r["traffic_score"]  = r["avg_congestion"]
            c = r["avg_congestion"]
            if c < 1.2:   r["traffic_label"] = "Erkin"
            elif c < 1.8: r["traffic_label"] = "O'rtacha"
            elif c < 2.5: r["traffic_label"] = "Qattiq"
            else:          r["traffic_label"] = "Tiqilinch"

        return routes


def create_router(traffic_state=None):
    return TrafficRouter(ADJ, traffic_state)
