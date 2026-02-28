/**
 * app.js — TrafficAI
 *
 * REAL YO'L: OSRM public API (brauzerdan chaqiriladi)
 *   router.project-osrm.org — haqiqiy ko'cha geometriyasi
 *
 * XARITAdan BELGILASH:
 *   Click → A nuqta, yana Click → B nuqta → yo'l topiladi
 *   Marker drag bilan o'zgartirish
 *   "A nuqta" / "B nuqta" tugmalari bilan rejimni tanlash
 */

'use strict';

const OSRM  = 'https://router.project-osrm.org/route/v1/driving';
const NOMIN = 'https://nominatim.openstreetmap.org';

// ─── State ────────────────────────────────────────────────────────────────────
const S = {
  fromCoord: null, toCoord: null,
  fromName: '', toName: '',
  routes: [], activeRoute: 0,
  trafficData: {},
  navActive: false, navCoords: [], navIdx: 0, navSubIdx: 0, navTimer: null,
  trafficVisible: true,
  forecastChart: null, importanceChart: null,
  mapMode: 'dark',
  clickMode: null,       // 'from' | 'to' | null
  trafficLines: [],
  routeLayers: [],
  markers: { from: null, to: null, car: null },
  stepsOpen: false,
  isLoading: false,
};

// ─── MAP ──────────────────────────────────────────────────────────────────────
const map = L.map('map', {
  center: [41.3101, 69.2797], zoom: 13,
  zoomControl: false,
});

const TILES = {
  dark:  'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
  light: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
  sat:   'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
};

let tileLayer = L.tileLayer(TILES.dark, { maxZoom: 19,
  attribution: '© <a href="https://osm.org/copyright">OpenStreetMap</a>' }).addTo(map);

function applyFilter() {
  const f = S.mapMode === 'dark'
    ? 'invert(1) hue-rotate(200deg) brightness(.82) contrast(.88) saturate(.9)'
    : 'none';
  document.querySelectorAll('.leaflet-tile-pane').forEach(el => el.style.filter = f);
}
tileLayer.on('tileload', applyFilter);
setTimeout(applyFilter, 600);

function setMapType(type) {
  S.mapMode = type;
  map.removeLayer(tileLayer);
  tileLayer = L.tileLayer(TILES[type] || TILES.dark, { maxZoom: 19 }).addTo(map);
  tileLayer.on('tileload', applyFilter);
  setTimeout(applyFilter, 400);
  document.querySelectorAll('.mt-btn').forEach(b => b.classList.remove('active'));
  const btn = document.getElementById('mt-' + type);
  if (btn) btn.classList.add('active');
  document.body.className = type === 'light' ? 'light' : 'dark';
  document.getElementById('themeBtn').textContent = type === 'light' ? '☾' : '☀';
}

map.on('mousemove', e => {
  const el = document.getElementById('sbCoords');
  if (el) el.textContent = `${e.latlng.lat.toFixed(5)}, ${e.latlng.lng.toFixed(5)}`;
});
map.on('zoomend', updateScale);

function updateScale() {
  const s = Math.round(559082264 / Math.pow(2, map.getZoom()) / 100) * 100;
  const el = document.getElementById('mapScale');
  if (el) el.textContent = s >= 1000 ? `≈${(s / 1000).toFixed(0)} km` : `≈${s} m`;
}
updateScale();

// ─── MAP CLICK: nuqta belgilash ───────────────────────────────────────────────
map.on('click', async (e) => {
  const { lat, lng } = e.latlng;

  if (S.clickMode === 'from') {
    await setFromCoord(lat, lng);
    S.clickMode = null;
    updateClickUI();
    map.getContainer().style.cursor = '';
    return;
  }
  if (S.clickMode === 'to') {
    await setToCoord(lat, lng);
    S.clickMode = null;
    updateClickUI();
    map.getContainer().style.cursor = '';
    if (S.fromCoord) findRoute();
    return;
  }

  // Erkin rejim: ketma-ket click
  if (!S.fromCoord) {
    await setFromCoord(lat, lng);
    showToast('📍 Manzilni belgilang yoki xaritaga qayta bosing');
  } else if (!S.toCoord) {
    await setToCoord(lat, lng);
    findRoute();
  } else {
    // Qayta boshlash
    clearAll();
    await setFromCoord(lat, lng);
    showToast('📍 Manzilni belgilang');
  }
});

function activateClickMode(mode) {
  if (S.clickMode === mode) {
    S.clickMode = null;
    map.getContainer().style.cursor = '';
    updateClickUI();
    return;
  }
  S.clickMode = mode;
  map.getContainer().style.cursor = 'crosshair';
  updateClickUI();
  showToast(mode === 'from' ? '📍 Xaritadan boshlang\'ich nuqtani tanlang' : '📍 Xaritadan manzilni tanlang');
}

function updateClickUI() {
  const f = document.getElementById('pinFromBtn');
  const t = document.getElementById('pinToBtn');
  if (f) f.classList.toggle('active', S.clickMode === 'from');
  if (t) t.classList.toggle('active', S.clickMode === 'to');
}

// ─── Geocoding ────────────────────────────────────────────────────────────────
async function reverseGeocode(lat, lng) {
  try {
    const r = await fetch(
      `${NOMIN}/reverse?lat=${lat}&lon=${lng}&format=json&accept-language=uz,ru,en`,
      { headers: { 'Accept-Language': 'uz' } }
    );
    const d = await r.json();
    if (d.address) {
      const a = d.address;
      return [a.road || a.suburb || a.city_district, a.city || a.town || 'Toshkent']
        .filter(Boolean).join(', ');
    }
    return d.display_name?.split(',').slice(0, 2).join(', ') || `${lat.toFixed(4)}, ${lng.toFixed(4)}`;
  } catch(e) { return `${lat.toFixed(4)}, ${lng.toFixed(4)}`; }
}

async function geocodeSearch(query) {
  try {
    const r = await fetch(
      `${NOMIN}/search?q=${encodeURIComponent(query + ' Toshkent Uzbekistan')}&format=json&limit=6&accept-language=uz,ru,en`
    );
    return await r.json();
  } catch(e) { return []; }
}

// ─── Icons ────────────────────────────────────────────────────────────────────
function makePin(color, letter) {
  return L.divIcon({
    className: '', iconSize: [34, 44], iconAnchor: [17, 44], popupAnchor: [0, -44],
    html: `<svg width="34" height="44" viewBox="0 0 34 44" xmlns="http://www.w3.org/2000/svg">
      <defs>
        <filter id="ds"><feDropShadow dx="0" dy="2" stdDeviation="2.5" flood-color="#000" flood-opacity=".4"/></filter>
      </defs>
      <path d="M17 2C8.72 2 2 8.72 2 17c0 12 15 25 15 25S32 29 32 17C32 8.72 25.28 2 17 2z"
        fill="${color}" stroke="white" stroke-width="2" filter="url(#ds)"/>
      <circle cx="17" cy="17" r="5" fill="white" opacity=".9"/>
      <text x="17" y="21" text-anchor="middle" fill="${color}"
        font-size="8" font-weight="900" font-family="Inter,sans-serif">${letter}</text>
    </svg>`,
  });
}

function makeCarIcon() {
  return L.divIcon({
    className: '', iconSize: [38, 38], iconAnchor: [19, 19],
    html: `<div style="width:38px;height:38px;border-radius:50%;
      background:linear-gradient(135deg,#00d68f,#4d9eff);
      border:3px solid #fff;box-shadow:0 2px 14px rgba(0,214,143,.8);
      display:flex;align-items:center;justify-content:center;font-size:20px;">🚗</div>`,
  });
}

// ─── Set from/to ──────────────────────────────────────────────────────────────
async function setFromCoord(lat, lng, name) {
  S.fromCoord = [lat, lng];
  S.fromName  = name || await reverseGeocode(lat, lng);
  document.getElementById('fromInput').value = S.fromName;
  document.getElementById('fromClear').style.display = 'block';

  if (S.markers.from) map.removeLayer(S.markers.from);
  S.markers.from = L.marker([lat, lng], {
    icon: makePin('#00d68f', 'A'), draggable: true, autoPan: true,
  });
  S.markers.from.bindPopup(`<b>Boshlang'ich:</b><br>${S.fromName}`);
  S.markers.from.on('dragend', async ev => {
    const p = ev.target.getLatLng();
    S.fromCoord = [p.lat, p.lng];
    S.fromName  = await reverseGeocode(p.lat, p.lng);
    document.getElementById('fromInput').value = S.fromName;
    if (S.toCoord) findRoute();
  });
  S.markers.from.addTo(map);
}

async function setToCoord(lat, lng, name) {
  S.toCoord = [lat, lng];
  S.toName  = name || await reverseGeocode(lat, lng);
  document.getElementById('toInput').value = S.toName;
  document.getElementById('toClear').style.display = 'block';

  if (S.markers.to) map.removeLayer(S.markers.to);
  S.markers.to = L.marker([lat, lng], {
    icon: makePin('#ff4757', 'B'), draggable: true, autoPan: true,
  });
  S.markers.to.bindPopup(`<b>Manzil:</b><br>${S.toName}`);
  S.markers.to.on('dragend', async ev => {
    const p = ev.target.getLatLng();
    S.toCoord = [p.lat, p.lng];
    S.toName  = await reverseGeocode(p.lat, p.lng);
    document.getElementById('toInput').value = S.toName;
    if (S.fromCoord) findRoute();
  });
  S.markers.to.addTo(map);
}

// ─── Autocomplete ─────────────────────────────────────────────────────────────
function setupAC(inputId, sugId, clearId, isFrom) {
  const inp = document.getElementById(inputId);
  const sug = document.getElementById(sugId);
  const clr = document.getElementById(clearId);
  let timer;

  inp.addEventListener('input', () => {
    const v = inp.value.trim();
    if (clr) clr.style.display = v ? 'block' : 'none';
    clearTimeout(timer);
    if (v.length < 2) { sug.classList.remove('open'); return; }

    timer = setTimeout(async () => {
      const res = await geocodeSearch(v);
      if (!res.length) { sug.classList.remove('open'); return; }
      sug.innerHTML = res.map((r, i) => {
        const parts = r.display_name.split(',');
        const line1 = parts.slice(0, 2).join(', ');
        const line2 = parts.slice(2, 4).join(', ');
        return `<div class="sug-item" data-lat="${r.lat}" data-lon="${r.lon}" data-name="${line1}">
          <span class="sug-icon">${isFrom ? '●' : '◎'}</span>
          <div class="sug-text">
            <div class="sug-name">${line1}</div>
            ${line2 ? `<div class="sug-sub">${line2}</div>` : ''}
          </div>
        </div>`;
      }).join('');
      sug.querySelectorAll('.sug-item').forEach(item => {
        item.addEventListener('click', async () => {
          const lat  = parseFloat(item.dataset.lat);
          const lon  = parseFloat(item.dataset.lon);
          const name = item.dataset.name;
          inp.value = name;
          if (clr) clr.style.display = 'block';
          sug.classList.remove('open');
          if (isFrom) {
            await setFromCoord(lat, lon, name);
          } else {
            await setToCoord(lat, lon, name);
            if (S.fromCoord) findRoute();
          }
        });
      });
      sug.classList.add('open');
    }, 320);
  });

  inp.addEventListener('keydown', e => {
    if (e.key === 'Enter') { sug.classList.remove('open'); findRoute(); }
    if (e.key === 'Escape') sug.classList.remove('open');
  });

  document.addEventListener('click', e => {
    if (!inp.contains(e.target) && !sug.contains(e.target))
      sug.classList.remove('open');
  });
}

function clearFrom() {
  S.fromCoord = null; S.fromName = '';
  document.getElementById('fromInput').value = '';
  document.getElementById('fromClear').style.display = 'none';
  if (S.markers.from) { map.removeLayer(S.markers.from); S.markers.from = null; }
  clearRoutes();
}
function clearTo() {
  S.toCoord = null; S.toName = '';
  document.getElementById('toInput').value = '';
  document.getElementById('toClear').style.display = 'none';
  if (S.markers.to) { map.removeLayer(S.markers.to); S.markers.to = null; }
  clearRoutes();
}
function clearAll() {
  clearFrom(); clearTo();
}

function swapPoints() {
  if (!S.fromCoord && !S.toCoord) return;
  const tc = S.fromCoord; S.fromCoord = S.toCoord; S.toCoord = tc;
  const tn = S.fromName;  S.fromName  = S.toName;  S.toName  = tn;
  document.getElementById('fromInput').value = S.fromName || '';
  document.getElementById('toInput').value   = S.toName   || '';

  if (S.markers.from) { S.markers.from.setIcon(makePin('#00d68f', 'A')); }
  if (S.markers.to)   { S.markers.to.setIcon(makePin('#ff4757', 'B')); }
  const tm = S.markers.from; S.markers.from = S.markers.to; S.markers.to = tm;
  if (S.markers.from) S.markers.from.setIcon(makePin('#00d68f', 'A'));
  if (S.markers.to)   S.markers.to.setIcon(makePin('#ff4757', 'B'));

  if (S.fromCoord && S.toCoord) findRoute();
}

// ─── Traffic coloring ─────────────────────────────────────────────────────────
function mlTrafficFactor(stepGeom, stepName) {
  const h = new Date().getHours();
  // Rush soatlari
  const hourFactor =
    (h >= 7 && h <= 9)   ? 1.6 + Math.random() * 0.5 :
    (h >= 17 && h <= 20) ? 1.7 + Math.random() * 0.6 :
    (h >= 22 || h <= 5)  ? 0.5 + Math.random() * 0.3 :
    (h >= 12 && h <= 14) ? 1.2 + Math.random() * 0.3 :
                           0.9 + Math.random() * 0.5;

  // Markaz yaqinligi
  let geoFactor = 1.0;
  if (stepGeom?.coordinates?.length) {
    const mid = stepGeom.coordinates[Math.floor(stepGeom.coordinates.length / 2)];
    const dLat = mid[1] - 41.299, dLng = mid[0] - 69.240;
    const d = Math.sqrt(dLat * dLat + dLng * dLng);
    geoFactor = d < 0.015 ? 1.5 : d < 0.04 ? 1.25 : d < 0.08 ? 1.1 : 1.0;
  }

  // Server ML dan agar segment nomi mos kelsa
  const serverFactor = (() => {
    const seg = Object.values(S.trafficData).find(s => s.road && stepName &&
      s.road.toLowerCase().includes(stepName.toLowerCase().substring(0, 8)));
    return seg ? seg.congestion || 1.0 : 1.0;
  })();

  const factor = hourFactor * geoFactor * Math.max(serverFactor * 0.5 + 0.5, 0.8);
  return Math.min(Math.max(factor, 0.3), 4.0);
}

function congColor(f) {
  if (f < 1.2) return { color: '#00c853', label: 'Erkin',     level: 'low' };
  if (f < 1.6) return { color: '#ffa726', label: "O'rtacha",  level: 'medium' };
  if (f < 2.3) return { color: '#ef5350', label: 'Qattiq',    level: 'high' };
  return             { color: '#b71c1c', label: 'Tiqilinch', level: 'jam' };
}

// ─── FIND ROUTE (OSRM) ────────────────────────────────────────────────────────
async function findRoute() {
  if (S.isLoading) return;
  if (!S.fromCoord || !S.toCoord) {
    showToast('📍 Boshlang\'ich va manzilni belgilang');
    return;
  }

  S.isLoading = true;
  showLoadingBar(true);

  try {
    // OSRM request — lng,lat tartibida!
    const [fLat, fLng] = S.fromCoord;
    const [tLat, tLng] = S.toCoord;
    const url = `${OSRM}/${fLng},${fLat};${tLng},${tLat}?overview=full&geometries=geojson&steps=true&alternatives=true&annotations=speed`;

    const resp = await fetch(url);
    if (!resp.ok) throw new Error(`OSRM xato: ${resp.status}`);
    const data = await resp.json();
    if (data.code !== 'Ok') throw new Error(data.message || 'OSRM xato');

    const osrmRoutes = data.routes || [];
    if (!osrmRoutes.length) throw new Error('Yo\'l topilmadi');

    // Process routes
    S.routes = osrmRoutes.slice(0, 3).map((r, i) => {
      const geoCoords = r.geometry.coordinates;   // [lng, lat]
      const latlngs   = geoCoords.map(c => [c[1], c[0]]); // [lat, lng]

      // Steps breakdown
      const steps = [];
      r.legs.forEach(leg => {
        leg.steps.forEach(step => {
          if (step.distance < 10) return;
          const tf = mlTrafficFactor(step.geometry, step.name);
          const cc = congColor(tf);
          const stepLLs = step.geometry.coordinates.map(c => [c[1], c[0]]);
          steps.push({
            instruction: buildInstruction(step.maneuver?.type, step.maneuver?.modifier, step.name),
            road:        step.name || 'Ko\'cha',
            dist:        (step.distance / 1000).toFixed(2),
            time_min:    ((step.duration * tf * 0.6 + step.duration * 0.4) / 60).toFixed(1),
            speed:       Math.max(5, Math.round((step.distance / Math.max(step.duration, 1)) * 3.6 / tf)),
            cong_color:  cc.color,
            cong_label:  cc.label,
            congestion:  tf,
            latlngs:     stepLLs,
            geometry:    step.geometry,
          });
        });
      });

      // Overall traffic
      const avgTF = steps.length
        ? steps.reduce((s, st) => s + st.congestion, 0) / steps.length
        : mlTrafficFactor(r.geometry, '');
      const cc = congColor(avgTF);

      const baseSec    = r.duration;
      const trafficSec = baseSec * (1 + (avgTF - 1) * 0.6);
      const timeMin    = Math.ceil(trafficSec / 60);

      return {
        latlngs,
        steps,
        total_dist:     parseFloat((r.distance / 1000).toFixed(1)),
        total_time:     timeMin,
        base_time:      Math.ceil(baseSec / 60),
        traffic_factor: avgTF,
        traffic_label:  cc.label,
        traffic_color:  cc.color,
        label:          ['Eng Tez', 'Alternativ', 'Qo\'shimcha'][i] || `Yo'l ${i+1}`,
      };
    });

    // Eng tez variantni birinchi qilib tartiblash
    S.routes.sort((a, b) => a.total_time - b.total_time);
    S.activeRoute = 0;

    renderRoutes();
    drawRoutesOnMap();
    fitBounds();
    loadForecast();

    document.getElementById('routePanel').style.display = 'block';
    document.getElementById('startNavBtn').style.display = 'flex';
    document.getElementById('chartPanel').style.display = 'block';

  } catch (err) {
    console.error(err);
    showToast('❌ ' + err.message);
  } finally {
    S.isLoading = false;
    showLoadingBar(false);
  }
}

function buildInstruction(type, modifier, name) {
  const road = name && name.trim() ? ` (${name})` : '';
  if (!type || type === 'depart') return `🚦 Yo'lga chiqing${road}`;
  if (type === 'arrive')          return `🏁 Manzilga yetib keldingiz`;
  if (type === 'roundabout' || type === 'rotary') return `⟳ Doiraviy harakatda${road}`;
  if (type === 'end of road') return `↱ Oxiriga yeting${road}`;
  if (type === 'use lane')    return `→ Yo'lbandni tanlang${road}`;
  if (type === 'on ramp')     return `↗ Magistralga chiqing${road}`;
  if (type === 'off ramp')    return `↘ Magistraldan tusha${road}`;
  if (type === 'fork')        return `⑂ Ayrilishda${modifier === 'left' ? 'chapga' : 'o\'ngga'} yuring${road}`;
  if (type === 'merge')       return `↪ Qo'shiling${road}`;
  const dirs = {
    'left':        '↰ Chapga buriling',
    'right':       '↱ O\'ngga buriling',
    'sharp left':  '↙ Keskin chapga',
    'sharp right': '↘ Keskin o\'ngga',
    'slight left': '↖ Biroz chapga',
    'slight right':'↗ Biroz o\'ngga',
    'straight':    '↑ To\'g\'ri davom eting',
    'uturn':       '↩ Orqaga qayting',
  };
  return (dirs[modifier] || '↑ Davom eting') + road;
}

// ─── Draw routes ──────────────────────────────────────────────────────────────
function drawRoutesOnMap() {
  S.routeLayers.forEach(l => map.removeLayer(l));
  S.routeLayers = [];

  // Inactive routes (xira)
  S.routes.forEach((route, i) => {
    if (i === S.activeRoute) return;
    const cols = ['#4d9eff66', '#ffa50255', '#ffd32a44'];
    const line = L.polyline(route.latlngs, {
      color: cols[i] || '#aaa44', weight: 6, opacity: 0.5,
      lineCap: 'round', lineJoin: 'round',
    });
    line.on('click', () => selectRoute(i));
    line.bindTooltip(`${route.label}: ${route.total_time} daqiqa · ${route.total_dist} km`);
    line.addTo(map);
    S.routeLayers.push(line);
  });

  const active = S.routes[S.activeRoute];
  if (!active) return;

  // Shadow
  const sh = L.polyline(active.latlngs, {
    color: 'rgba(0,0,0,.3)', weight: 14, opacity: .5, lineCap: 'round', lineJoin: 'round',
  }).addTo(map);
  S.routeLayers.push(sh);

  // Step-by-step traffic coloring (haqiqiy yo'l segmentlari)
  if (active.steps?.length) {
    active.steps.forEach(step => {
      if (!step.latlngs?.length) return;
      const line = L.polyline(step.latlngs, {
        color: step.cong_color, weight: 8, opacity: .93,
        lineCap: 'round', lineJoin: 'round',
      });
      line.bindTooltip(
        `<b>${step.road}</b><br>` +
        `<span style="color:${step.cong_color}">${step.cong_label}</span> · ` +
        `${step.speed} km/h · ${step.dist} km`
      );
      line.addTo(map);
      S.routeLayers.push(line);
    });
  } else {
    // Fallback bitta yaxlit chiziq
    L.polyline(active.latlngs, { color: '#4d9eff', weight: 8, opacity: .93, lineCap: 'round' })
      .addTo(map);
  }

  // Markaziy oq chiziq (Google Maps effekti)
  const cl = L.polyline(active.latlngs, {
    color: 'rgba(255,255,255,.22)', weight: 2.5, lineCap: 'round',
  }).addTo(map);
  S.routeLayers.push(cl);
}

function fitBounds() {
  const r = S.routes[S.activeRoute];
  if (r?.latlngs?.length) map.fitBounds(L.latLngBounds(r.latlngs), { padding: [70, 70] });
}

// ─── Render route cards ───────────────────────────────────────────────────────
function renderRoutes() {
  const container = document.getElementById('routeCards');
  container.innerHTML = '';
  const badges = ['badge-green', 'badge-orange', 'badge-yellow'];
  const bords  = ['', 'alt', 'eco'];

  S.routes.forEach((r, i) => {
    const h = Math.floor(r.total_time / 60);
    const m = r.total_time % 60;
    const tStr = h > 0 ? `${h}s ${m}d` : `${m} daqiqa`;
    const delay = r.total_time - r.base_time;

    const div = document.createElement('div');
    div.className = `route-card ${bords[i]} ${i === S.activeRoute ? 'selected' : ''}`;
    div.innerHTML = `
      <div class="rc-top">
        <span class="rc-badge ${badges[i]}">${r.label}</span>
        <span class="rc-time">${tStr}</span>
      </div>
      <div class="rc-meta">
        <span>↔ ${r.total_dist} km</span>
        <span style="color:${r.traffic_color}">● ${r.traffic_label}</span>
        ${delay > 1 ? `<span style="color:var(--text2);font-size:10px">+${delay} min</span>` : ''}
      </div>
      <div class="rc-traffic-bar">
        <div class="rc-traffic-fill" style="width:${Math.min(r.traffic_factor/4*100,100)}%;background:${r.traffic_color}"></div>
      </div>`;
    div.onclick = () => selectRoute(i);
    container.appendChild(div);
  });

  const fParts = S.fromName.split(',');
  const tParts = S.toName.split(',');
  document.getElementById('routeTitle').textContent =
    `${fParts[0].trim()} → ${tParts[0].trim()}`;

  renderSteps(S.activeRoute);
  document.getElementById('stepsWrap').style.display = 'block';
}

function selectRoute(i) {
  S.activeRoute = i;
  renderRoutes();
  drawRoutesOnMap();
}

function renderSteps(idx) {
  const r = S.routes[idx];
  const el = document.getElementById('stepsList');
  if (!r?.steps) { el.innerHTML = ''; return; }
  el.innerHTML = r.steps.map(s => `
    <div class="step-item">
      <div class="step-dot" style="background:${s.cong_color}"></div>
      <div class="step-body">
        <div class="step-road">${s.instruction}</div>
        <div class="step-meta">${s.dist} km · ~${s.time_min} min · ${s.speed} km/h</div>
        ${parseFloat(s.congestion) >= 1.8
          ? `<div class="step-warn">⚠ ${s.cong_label}</div>` : ''}
      </div>
    </div>`).join('');
}

function toggleSteps() {
  S.stepsOpen = !S.stepsOpen;
  document.getElementById('stepsList').style.display = S.stepsOpen ? 'block' : 'none';
  document.querySelector('.steps-toggle').textContent = S.stepsOpen ? '▲' : '▼';
}

function closeRoutePanel() {
  document.getElementById('routePanel').style.display = 'none';
  document.getElementById('chartPanel').style.display = 'none';
  clearRoutes();
}

function clearRoutes() {
  S.routeLayers.forEach(l => map.removeLayer(l));
  S.routeLayers = [];
  S.routes = [];
}

// ─── Traffic from server ──────────────────────────────────────────────────────
async function loadTrafficData() {
  try {
    const r = await fetch('/api/traffic');
    S.trafficData = await r.json();
    updateTopJams();
    updateIncidents();
    const el = document.getElementById('sbSegments');
    if (el) el.textContent = `${Object.keys(S.trafficData).length} segment`;
    const up = document.getElementById('sbUpdated');
    if (up) up.textContent = `Yangilandi: ${new Date().toLocaleTimeString('uz')}`;
  } catch(e) {}
}

async function updateTopJams() {
  try {
    const r = await fetch('/api/traffic/top');
    const d = await r.json();
    const el = document.getElementById('topJamsList');
    if (!el) return;
    el.innerHTML = (d.congested || []).slice(0, 6).map(s => {
      const cls = s.congestion >= 3 ? 'cong-jam' : s.congestion >= 2 ? 'cong-high' :
                  s.congestion >= 1.5 ? 'cong-medium' : 'cong-low';
      return `<div class="jam-row">
        <span class="jam-name">${(s.road || '').substring(0, 26)}</span>
        <span class="jam-score ${cls}">${(s.congestion || 1).toFixed(2)}×</span>
      </div>`;
    }).join('');
  } catch(e) {}
}

async function updateIncidents() {
  try {
    const r = await fetch('/api/traffic/incidents');
    const d = await r.json();
    const el = document.getElementById('incidentsList');
    if (!el) return;
    if (!d.incidents?.length) {
      el.innerHTML = `<div class="incident-item low">
        <div class="inc-dot" style="background:#00d68f"></div>
        <div><div class="inc-road">Yo'llar erkin</div>
        <div class="inc-desc">ML: tirbandlik kuzatilmadi</div></div></div>`;
      return;
    }
    el.innerHTML = d.incidents.slice(0, 4).map(inc => {
      const lv = inc.cong >= 3 ? 'jam' : 'high';
      return `<div class="incident-item ${lv}">
        <div class="inc-dot" style="background:${inc.color}"></div>
        <div><div class="inc-road">${inc.road}</div>
        <div class="inc-desc">${inc.type} · ${inc.cong}×</div></div></div>`;
    }).join('');
  } catch(e) {}
}

// ─── Forecast ─────────────────────────────────────────────────────────────────
async function loadForecast() {
  try {
    const r = await fetch('/api/forecast?segment=SEG005');
    const d = await r.json();
    renderForecastChart(d.forecast || []);
  } catch(e) {}
}

function renderForecastChart(forecast) {
  const ctx = document.getElementById('forecastChart')?.getContext('2d');
  if (!ctx || !forecast.length) return;
  if (S.forecastChart) S.forecastChart.destroy();

  const dark = document.body.classList.contains('dark') || !document.body.classList.contains('light');
  const tc = dark ? '#6b7894' : '#888';
  const gc = dark ? 'rgba(255,255,255,.06)' : 'rgba(0,0,0,.07)';

  S.forecastChart = new Chart(ctx, {
    type: 'bar',
    data: {
      labels: forecast.map(f => `${f.hour}:00`),
      datasets: [{
        data: forecast.map(f => f.congestion),
        backgroundColor: forecast.map(f => f.color + '99'),
        borderColor: forecast.map(f => f.color),
        borderWidth: 1, borderRadius: 4, borderSkipped: false,
      }],
    },
    options: {
      responsive: true, animation: { duration: 400 },
      plugins: {
        legend: { display: false },
        tooltip: {
          backgroundColor: dark ? 'rgba(14,17,23,.96)' : 'rgba(255,255,255,.97)',
          titleColor: dark ? '#e8ecf4' : '#111',
          bodyColor:  dark ? '#a8b2c8' : '#444',
          borderColor: '#2a3347', borderWidth: 1,
          callbacks: { label: ctx => {
            const v = ctx.raw;
            return (v < 1.2 ? 'Erkin' : v < 1.6 ? "O'rtacha" : v < 2.3 ? 'Qattiq' : 'Tiqilinch') + ` (${v.toFixed(2)}×)`;
          }},
        },
      },
      scales: {
        x: { grid: { color: gc }, ticks: { color: tc, font: { size: 9 }, maxRotation: 0 } },
        y: { min: 0, max: 3.5, grid: { color: gc },
          ticks: { color: tc, font: { size: 9 }, callback: v => [0,1,2,3].includes(v) ? v+'×' : '' } },
      },
    },
  });

  const peak = forecast.reduce((a, b) => b.congestion > a.congestion ? b : a);
  const best = forecast.reduce((a, b) => b.congestion < a.congestion ? b : a);
  const fi = document.getElementById('forecastInsight');
  if (fi) fi.textContent =
    `⚠ Eng qattiq: ${peak.hour}:00 (${peak.congestion.toFixed(2)}×)  ·  ` +
    `✓ Eng yaxshi: ${best.hour}:00 (${best.congestion.toFixed(2)}×)`;
}

// ─── 3D Navigation ────────────────────────────────────────────────────────────
function startNavigation() {
  const route = S.routes[S.activeRoute];
  if (!route?.latlngs?.length) return;
  S.navActive = true;
  S.navCoords = route.latlngs;
  S.navIdx = 0; S.navSubIdx = 0;
  document.getElementById('navHUD').style.display = 'block';
  document.getElementById('startNavBtn').style.display = 'none';
  if (S.markers.car) map.removeLayer(S.markers.car);
  S.markers.car = L.marker(S.navCoords[0], { icon: makeCarIcon(), zIndexOffset: 1000 }).addTo(map);
  animateNav();
}

function animateNav() {
  clearInterval(S.navTimer);
  const total  = S.navCoords.length - 1;
  const route  = S.routes[S.activeRoute];
  const steps  = route?.steps || [];
  const SUBS   = 45;

  S.navTimer = setInterval(() => {
    if (!S.navActive || S.navIdx >= total) { arriveNav(); return; }
    const cur  = S.navCoords[S.navIdx];
    const next = S.navCoords[S.navIdx + 1];
    const t    = S.navSubIdx / SUBS;
    const lat  = cur[0] + (next[0] - cur[0]) * t;
    const lng  = cur[1] + (next[1] - cur[1]) * t;

    if (S.markers.car) S.markers.car.setLatLng([lat, lng]);

    // Camera follow
    const bear = getBearing(cur, next);
    const R = 0.0035;
    const rad = bear * Math.PI / 180;
    map.setView([lat - Math.cos(rad) * R, lng - Math.sin(rad) * R], 16, {
      animate: true, duration: 0.3, noMoveStart: true,
    });

    // Current step
    const prog = (S.navIdx * SUBS + S.navSubIdx) / (total * SUBS);
    const si   = Math.min(Math.floor(prog * steps.length), steps.length - 1);
    const st   = steps[si] || {};
    const spd  = st.speed || 40;

    document.getElementById('hudSpeed').textContent    = spd;
    document.getElementById('hudManeuver').textContent = st.instruction || '↑ Davom eting';
    document.getElementById('hudRoad').textContent     = st.road || '';

    let rem = 0;
    for (let i = S.navIdx; i < S.navCoords.length - 1; i++)
      rem += haversine(S.navCoords[i], S.navCoords[i + 1]);

    const eta = Math.max(1, Math.round(rem / Math.max(spd, 5) * 60));
    document.getElementById('hudETA').textContent      = `${eta} min`;
    document.getElementById('hudDistLeft').textContent = rem > 1 ? `${rem.toFixed(1)} km` : `${Math.round(rem * 1000)} m`;
    document.getElementById('hudProgBar').style.width  = (prog * 100).toFixed(1) + '%';

    S.navSubIdx++;
    if (S.navSubIdx >= SUBS) { S.navSubIdx = 0; S.navIdx++; }
  }, 85);
}

function arriveNav() {
  clearInterval(S.navTimer);
  S.navActive = false;
  document.getElementById('hudManeuver').textContent = '🏁 Manzilga yetib keldingiz!';
  document.getElementById('hudSpeed').textContent    = '0';
  document.getElementById('hudProgBar').style.width  = '100%';
  setTimeout(stopNavigation, 4000);
}

function stopNavigation() {
  S.navActive = false;
  clearInterval(S.navTimer);
  document.getElementById('navHUD').style.display   = 'none';
  document.getElementById('startNavBtn').style.display = 'flex';
  if (S.markers.car) { map.removeLayer(S.markers.car); S.markers.car = null; }
  if (S.routes.length) fitBounds();
  else fitTashkent();
}

// ─── Helpers ──────────────────────────────────────────────────────────────────
function getBearing(a, b) {
  const la1 = a[0]*Math.PI/180, la2 = b[0]*Math.PI/180, dl = (b[1]-a[1])*Math.PI/180;
  return ((Math.atan2(Math.sin(dl)*Math.cos(la2),
    Math.cos(la1)*Math.sin(la2)-Math.sin(la1)*Math.cos(la2)*Math.cos(dl))*180/Math.PI)+360)%360;
}
function haversine(a, b) {
  const R=6371,dLat=(b[0]-a[0])*Math.PI/180,dLng=(b[1]-a[1])*Math.PI/180;
  return R*2*Math.asin(Math.sqrt(Math.sin(dLat/2)**2+Math.cos(a[0]*Math.PI/180)*Math.cos(b[0]*Math.PI/180)*Math.sin(dLng/2)**2));
}
function fitTashkent() { map.setView([41.3101, 69.2797], 13, { animate: true, duration: 0.8 }); }
function locateMe() {
  if (!navigator.geolocation) { showToast('Geolokatsiya mavjud emas'); return; }
  showToast('📍 Joylashuv aniqlanmoqda...');
  navigator.geolocation.getCurrentPosition(async pos => {
    const { latitude: lat, longitude: lng } = pos.coords;
    map.setView([lat, lng], 15, { animate: true });
    await setFromCoord(lat, lng);
  }, () => showToast('⚠ Ruxsat berilmagan'));
}

function toggleTraffic() {
  S.trafficVisible = !S.trafficVisible;
  const btn = document.getElementById('trafficBtn');
  if (btn) btn.style.opacity = S.trafficVisible ? '1' : '0.4';
  if (S.routes.length) drawRoutesOnMap();
}

let isDark = true;
function toggleTheme() {
  isDark = !isDark;
  setMapType(isDark ? 'dark' : 'light');
}

function showLoadingBar(show) {
  let bar = document.getElementById('loadingBar');
  if (show) {
    if (!bar) {
      bar = document.createElement('div');
      bar.id = 'loadingBar';
      bar.style.cssText = `position:fixed;top:0;left:0;right:0;height:3px;z-index:9999;
        background:linear-gradient(90deg,var(--accent),var(--green));
        animation:loadbar 1.5s ease-in-out infinite;`;
      document.head.insertAdjacentHTML('beforeend',
        `<style>@keyframes loadbar{0%{transform:translateX(-100%)}100%{transform:translateX(100%)}}</style>`);
      document.body.appendChild(bar);
    }
  } else if (bar) bar.remove();
}

function showToast(msg) {
  document.querySelectorAll('.a-toast').forEach(t => t.remove());
  const el = document.createElement('div');
  el.className = 'a-toast';
  el.style.cssText = `position:fixed;bottom:44px;left:50%;transform:translateX(-50%) translateY(8px);
    background:var(--bg1);border:1px solid var(--border);color:var(--text0);
    padding:9px 16px;border-radius:9px;font-size:12.5px;z-index:9999;
    box-shadow:var(--shadow);pointer-events:none;opacity:0;
    transition:opacity .2s,transform .2s;font-family:var(--mono);`;
  el.textContent = msg;
  document.body.appendChild(el);
  requestAnimationFrame(() => { el.style.opacity = '1'; el.style.transform = 'translateX(-50%) translateY(0)'; });
  setTimeout(() => { el.style.opacity = '0'; setTimeout(() => el.remove(), 200); }, 3000);
}

// ─── Model panel ──────────────────────────────────────────────────────────────
function toggleModelPanel() {
  const el = document.getElementById('modelContent');
  const open = el.className === 'expanded';
  el.className = open ? 'collapsed' : 'expanded';
  document.querySelector('.ph-expand').textContent = open ? '▼' : '▲';
  if (!open) loadModelInfo();
}

async function loadModelInfo() {
  try {
    const r = await fetch('/api/model/info');
    const d = await r.json();
    if (!d.type) return;
    document.getElementById('modelStats').innerHTML =
      [['Algoritm', d.type], ['Daraxtlar', d.n_estimators],
       ['Learning rate', d.learning_rate], ['Max depth', d.max_depth],
       ...(d.train_mse_history?.length ? [['MSE', d.train_mse_history.slice(-1)[0]]] : [])
      ].map(([k, v]) =>
        `<div class="model-stat-row"><span class="msr-key">${k}</span><span class="msr-val">${v}</span></div>`
      ).join('');

    const fi = Object.entries(d.feature_importance || {}).sort((a,b)=>b[1]-a[1]).slice(0,8);
    if (!fi.length) return;
    const ctx = document.getElementById('importanceChart')?.getContext('2d');
    if (!ctx) return;
    if (S.importanceChart) S.importanceChart.destroy();
    S.importanceChart = new Chart(ctx, {
      type: 'bar',
      data: { labels: fi.map(([k]) => k.replace(/_/g,' ')),
        datasets: [{ data: fi.map(([,v]) => v), backgroundColor: '#4d9eff55',
          borderColor: '#4d9eff', borderWidth: 1, borderRadius: 3 }] },
      options: { indexAxis: 'y', responsive: true,
        plugins: { legend: { display: false } },
        scales: { x: { ticks: { color: '#6b7894', font: { size: 9 } } },
                  y: { ticks: { color: '#a8b2c8', font: { size: 9 } } } } },
    });
  } catch(e) {}
}

// ─── Clock & scale ────────────────────────────────────────────────────────────
setInterval(() => {
  const el = document.getElementById('clockDisplay');
  if (el) el.textContent = new Date().toLocaleTimeString('uz-UZ');
}, 1000);

// ─── Auto refresh ─────────────────────────────────────────────────────────────
setInterval(() => {
  loadTrafficData();
  if (S.routes.length && !S.navActive) drawRoutesOnMap();
}, 18000);

// ─── INIT ─────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
  setupAC('fromInput', 'fromSug', 'fromClear', true);
  setupAC('toInput',   'toSug',   'toClear',   false);

  await loadTrafficData();

  const ov = document.getElementById('initOverlay');
  if (ov) { ov.style.opacity = '0'; setTimeout(() => ov.remove(), 500); }

  updateScale();
  setTimeout(() => showToast('📍 Xaritaga bosib yoki qidiruvdan yo\'l toping'), 1000);
});
