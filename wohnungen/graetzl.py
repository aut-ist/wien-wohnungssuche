"""Grätzlprofil je Nest-/Brutkasten-Wohnung (Saad 2026-12-03), nur Standardbibliothek.

Daten: geo/graetzl.json aus tools/graetzl.py (Zonen, Zählsprengel, Wahlsprengel, Altersraster, Häuser, Umfeld, Bezirkswerte).
Live im build: Angebotspreise ringsum aus data/listings.json (ohne eigene Wohnungen) und Straßenlärm (laerminfo.at,
Zwischenspeicher data/laerm_cache.json). Ergebnis: w["graetzl"] (Block unter "Lage") und docs/graetzl.json (Kartenebene).
"""
import json
import math
import re
import statistics as st
import time
import urllib.parse
import urllib.request

K_LON = math.cos(math.radians(48.2)) * 111320
K_LAT = 111200


def _m(lon1, lat1, lon2, lat2):
    return math.hypot((lon1 - lon2) * K_LON, (lat1 - lat2) * K_LAT)


def _in_ring(x, y, ring):
    c = False
    n = len(ring)
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            c = not c
    return c


def _in(x, y, ringe):
    """ringe = [[außen, loch, ...], ...]"""
    return any(_in_ring(x, y, p[0]) and not any(_in_ring(x, y, h) for h in p[1:]) for p in ringe)


def _abstand_ringe(x, y, ringe):
    if _in(x, y, ringe):
        return 0.0
    best = 1e18
    for p in ringe:
        for r in p:
            for (ax, ay), (bx, by) in zip(r, r[1:]):
                ax, ay, bx, by = (ax - x) * K_LON, (ay - y) * K_LAT, (bx - x) * K_LON, (by - y) * K_LAT
                dx, dy = bx - ax, by - ay
                L = dx * dx + dy * dy
                t = 0 if L == 0 else max(0, min(1, -(ax * dx + ay * dy) / L))
                best = min(best, math.hypot(ax + t * dx, ay + t * dy))
    return best


def _bbox(ringe):
    xs = [p[0] for pl in ringe for p in pl[0]]
    ys = [p[1] for pl in ringe for p in pl[0]]
    return min(xs), min(ys), max(xs), max(ys)


def _nah(bb, x, y, m):
    dx, dy = m / K_LON, m / K_LAT
    return bb[0] - dx <= x <= bb[2] + dx and bb[1] - dy <= y <= bb[3] + dy


# ---------- Preise ----------
def klasse(r):
    """erst = Erstbezug (Projekt, neu ausgebautes DG, sanierte Altbauwohnung als Erstbezug); alt = Altbau-Bestand (vor 1919);
    nachkrieg = Bestand nach 1919; ? = unbekannt. Aus Bauart, Baujahr, Zustand und Titel des Inserats."""
    try:
        bj = int(str(r.get('baujahr'))[:4])
    except Exception:
        bj = None
    t = f"{r.get('titel') or ''} {r.get('typ') or ''}"
    if ((r.get('quelle') or '').startswith('Bautr') or r.get('zustand') == 'Erstbezug' or r.get('bauart') == 'Neubauprojekt'
            or (bj and bj >= 2023) or re.search(r'erstbezug', t, re.I)):
        return 'erst'
    if r.get('bauart') == 'Altbau' or (bj and bj < 1919) or (not bj and re.search(r'altbau|gründerzeit|stilaltbau|jahrhundertwende', t, re.I)):
        return 'alt'
    if r.get('bauart') == 'Neubau' or (bj and bj >= 1919):
        return 'nachkrieg'
    return '?'


def _haeuser(xs):
    """Inserate im selben Haus (gleicher Punkt auf ~10 m, gleiche Art) zu einem Wert, damit große Projekte nicht dominieren"""
    g = {}
    for x in xs:
        k = (round(x['lat'], 4), round(x['lon'], 4), x['k']) if x['genau'] == 'adresse' else (x['id'], 0, x['k'])
        g.setdefault(k, []).append(x['qm'])
    return [{'qm': st.median(v), 'k': k[2]} for k, v in g.items()]


def _qm(r, eigennutzer_preis):
    if not r.get('preis') or not r.get('flaeche') or not 40 <= r['flaeche'] <= 250:
        return None
    e = eigennutzer_preis(r)
    qm = (e['preis'] if e else r['preis']) / r['flaeche']
    return qm if 2500 <= qm <= 25000 else None


def preis_pool(listings, eigene, eigene_punkte, eigennutzer_preis):
    """Vergleichsangebote: alle gescrapten Inserate mit Adresse oder Straße, ohne eigene Wohnungen, ohne Dubletten"""
    pool = {}
    for r in listings.values():
        if r['id'] in eigene or not r.get('lat') or r.get('lage_genauigkeit') not in ('adresse', 'strasse'):
            continue
        qm = _qm(r, eigennutzer_preis)
        if not qm:
            continue
        key = (round(r['lat'], 3), round(r['lon'], 3), round(r['flaeche']))
        alt = pool.get(key)
        if alt and abs(alt['qm'] / qm - 1) < 0.03:
            continue
        x = {'id': r['id'], 'lat': r['lat'], 'lon': r['lon'], 'qm': qm, 'fl': r['flaeche'], 'k': klasse(r), 'genau': r['lage_genauigkeit']}
        # dieselbe eigene Wohnung über ein anderes Portal/einen anderen Makler
        if any(_m(x['lon'], x['lat'], lo, la) < 25 and abs(x['fl'] - fl) < 2.5 for lo, la, fl in eigene_punkte):
            continue
        pool[key if not alt else key + (r['id'],)] = x
    return list(pool.values())


def _median_klasse(xs, plz_listings=None):
    hs = _haeuser(xs)
    out = {'haeuser': len(hs), 'median': round(st.median([h['qm'] for h in hs])) if hs else None}
    for k in ('alt', 'erst', 'nachkrieg'):
        kk = [h['qm'] for h in hs if h['k'] == k]
        if len(kk) >= 4:
            out[k] = round(st.median(kk))
    return out


def preis_wohnung(w, k, pool, bez_alt):
    qm = round(w['preis'] / w['flaeche']) if w.get('preis') and w.get('flaeche') else None
    lon, lat = w['lon'], w['lat']
    for rad in (400, 600, 800):
        um = [x for x in pool if _m(lon, lat, x['lon'], x['lat']) <= rad]
        if len(_haeuser(um)) >= 20:
            break
    hs = _haeuser(um)
    res = {'qm': qm, 'k': k, 'r': rad, 'h': len(hs), 'median': round(st.median([h['qm'] for h in hs])) if hs else None}
    alt = [h['qm'] for h in hs if h['k'] == 'alt']
    if len(alt) >= 8:
        res['alt_um'] = round(st.median(alt))
    if bez_alt:
        res['alt_bez'] = bez_alt
    if k != '?':
        for rg in (400, 600, 800, 1000):
            gl = [h['qm'] for h in _haeuser([x for x in pool if _m(lon, lat, x['lon'], x['lat']) <= rg]) if h['k'] == k]
            if len(gl) >= 12:  # Saad 2026-12-03: nicht auf 6 Häuser stützen
                break
        if len(gl) >= 8:
            res['gl'] = {'r': rg, 'h': len(gl), 'median': round(st.median(gl))}
            if qm:
                res['gl']['rang'] = round(100 * sum(1 for x in gl if x < qm) / len(gl))
                res['ab'] = round(100 * (qm / res['gl']['median'] - 1))
    return res


# ---------- Lärm ----------
LAERM_URL = 'https://inspire.lfrz.gv.at/000804/wms?'


def _laerm_abfrage(lon, lat, ebene, r=40):
    x = lon * 20037508.34 / 180
    y = math.log(math.tan((90 + lat) * math.pi / 360)) / (math.pi / 180) * 20037508.34 / 180
    q = {'SERVICE': 'WMS', 'VERSION': '1.3.0', 'REQUEST': 'GetFeatureInfo', 'LAYERS': ebene, 'QUERY_LAYERS': ebene, 'STYLES': '',
         'CRS': 'EPSG:3857', 'BBOX': f'{x - r},{y - r},{x + r},{y + r}', 'WIDTH': '5', 'HEIGHT': '5', 'I': '2', 'J': '2',
         'INFO_FORMAT': 'text/plain', 'FEATURE_COUNT': '20', 'BUFFER': '2'}
    req = urllib.request.Request(LAERM_URL + urllib.parse.urlencode(q), headers={'User-Agent': 'wien-wohnungssuche (privat)'})
    t = urllib.request.urlopen(req, timeout=20).read().decode('utf-8', 'replace')
    return re.findall(r'category = (\w+)', t)


def _db(cats):
    """['Lden6064', 'Lden6569'] -> [65, 69] (lauteste Stufe); 'Lden75' -> [75, None]"""
    best = None
    for c in cats:
        d = re.findall(r'\d+', c)
        if not d:
            continue
        s = d[0]
        st_ = [int(s[:2]), int(s[2:4])] if len(s) == 4 else [int(s[:2]), None]
        if not best or st_[0] > best[0]:
            best = st_
    return best


# ---------- Text-Bausteine fürs Profil ----------
def _naechste(x, y, punkte, n=1):
    return sorted((round(_m(x, y, p['p'][0], p['p'][1])), p['n']) for p in punkte)[:n]


class Graetzl:
    def __init__(self, pfad, log=print):
        self.log = log
        self.d = json.loads(pfad.read_text(encoding='utf-8'))
        d = self.d
        for z in d['zonen'].values():
            z['_bb'] = _bbox(z['ringe'])
        for s in d['sprengel'].values():
            s['_bb'] = _bbox(s['ringe'])
        for s in d['wahl']:
            s['_bb'] = _bbox(s['ringe'])
        for p in d['parks']:
            p['_bb'] = _bbox(p['ringe'])
        self.gb = None

    def zone_von(self, x, y):
        for zid, z in self.d['zonen'].items():
            if _nah(z['_bb'], x, y, 0) and _in(x, y, z['ringe']):
                return zid
        return None

    def sprengel_von(self, x, y):
        for c, s in self.d['sprengel'].items():
            if _nah(s['_bb'], x, y, 0) and _in(x, y, s['ringe']):
                return c
        return None

    def profil(self, w, gemeindebauten, laerm):
        d, x, y = self.d, w['lon'], w['lat']
        zid = self.zone_von(x, y)
        zc = self.sprengel_von(x, y)
        s = d['sprengel'].get(zc) or {}
        bez = str(int(zc[:2])) if zc else str((w.get('plz') or 0) // 10 % 100)
        out = {'zone': zid, 'sprengel': zc, 'bez': bez}
        if s.get('hh'):
            out['eink'] = {'hh': s['hh'], 'p': s['p'], 'haushalte': s.get('haushalte')}
        # Alter: Zelle ums Haus, sonst Zone
        zelle = next((c for c in d['raster'] if _in_ring(x, y, c['ring'])), None)
        if zelle:
            out['alter'] = {k: zelle[k] for k in ('ew', 'u15', 'a3044', 'a75')}
        elif zid and d['zonen'][zid].get('alter'):
            out['alter'] = {**d['zonen'][zid]['alter'], 'zone': True}
        zb = s.get('zbez')
        if zb and zb in d['zbez']:
            out['herk'] = {'zbez': zb, 'geb_ausland': d['zbez'][zb]['geb_ausland']}
        ws = next((v for v in d['wahl'] if _nah(v['_bb'], x, y, 0) and _in(x, y, v['ringe'])), None)
        if ws and ws.get('bet'):
            out['wahl'] = {k: v for k, v in ws.items() if not k.startswith('_') and k != 'ringe'}
        # Häuser in 150 m
        hs = [h[2] for h in d['haeuser'] if abs(h[0] - x) < 0.0021 and abs(h[1] - y) < 0.0014 and _m(x, y, h[0], h[1]) <= 150]
        if hs:
            out['haeuser'] = {'n': len(hs), 'vor1919': round(100 * hs.count('v') / len(hs)), 'nach1945': round(100 * hs.count('n') / len(hs))}
        # Gemeindebauten in 300 m
        gbs = []
        for f, bb in gemeindebauten:
            if not _nah(bb, x, y, 300):
                continue
            ringe = f['geometry']['coordinates'] if f['geometry']['type'] == 'MultiPolygon' else [f['geometry']['coordinates']]
            a = _abstand_ringe(x, y, [[[pt[:2] for pt in r] for r in pl] for pl in ringe])
            if a <= 300:
                q = f['properties']
                name = q.get('HOFNAME') or ''
                name = q.get('ADRESSE') if not name or name.isupper() else name
                gbs.append((round(a), name, q.get('WOHNUNGSANZAHL') or 0, q.get('BAUJAHR')))
        gbs.sort()
        out['gb'] = {'n': len(gbs), 'whg': sum(g[2] for g in gbs), 'naechster': list(gbs[0]) if gbs else None}
        # Umfeld
        parks = sorted((round(_abstand_ringe(x, y, p['ringe'])), p['n'], p['ha']) for p in d['parks'] if _nah(p['_bb'], x, y, 1200))
        gross = [p for p in parks if p[2] >= 5][:1]
        out['umfeld'] = {'parks': [list(p) for p in (parks[:2] + [g for g in gross if g not in parks[:2]])],
                         'vs': _naechste(x, y, [s_ for s_ in d['schulen'] if s_['art'] == 'vs']),
                         'ahs': _naechste(x, y, [s_ for s_ in d['schulen'] if s_['art'] == 'ahs']),
                         'markt': [m_ for m_ in _naechste(x, y, d['maerkte']) if m_[0] <= 1500]}
        if laerm:
            out['laerm'] = laerm
        return out


def anhaengen(karte, nest, listings, root, log, eigennutzer_preis, max_laerm=40):
    """Hängt w["graetzl"] an alle Nest-/Brutkasten-Wohnungen mit Koordinaten und schreibt docs/graetzl.json."""
    pfad = root / 'geo' / 'graetzl.json'
    if not pfad.exists():
        log('Grätzl: geo/graetzl.json fehlt (tools/graetzl.py laufen lassen)')
        return
    g = Graetzl(pfad, log)
    gb = json.loads((root / 'geo' / 'gemeindebauten.geojson').read_text(encoding='utf-8'))['features']
    gb = [(f, _bbox(f['geometry']['coordinates'] if f['geometry']['type'] == 'MultiPolygon' else [f['geometry']['coordinates']])) for f in gb]
    eigene_w = [w for w in karte if w.get('lat') and set(w['ids']) & nest]
    eigene = {i for w in eigene_w for i in w['ids']}
    pool = preis_pool(listings, eigene, [(w['lon'], w['lat'], w.get('flaeche') or 0) for w in eigene_w], eigennutzer_preis)
    # Altbau-Angebote je Bezirk (alle Lagegenauigkeiten, über die PLZ), als Vergleich für den Umkreis
    bez_alt = {}
    for r in listings.values():
        if r['id'] in eigene or not r.get('plz'):
            continue
        qm = _qm(r, eigennutzer_preis)
        if qm and klasse(r) == 'alt':
            bez_alt.setdefault(r['plz'], []).append({'id': r['id'], 'genau': r.get('lage_genauigkeit'), 'lat': r.get('lat') or 0,
                                                     'lon': r.get('lon') or 0, 'qm': qm, 'k': 'alt'})
    bez_alt = {plz: round(st.median([h['qm'] for h in _haeuser(xs)])) for plz, xs in bez_alt.items() if len(xs) >= 8}

    cache_pfad = root / 'data' / 'laerm_cache.json'
    cache = json.loads(cache_pfad.read_text(encoding='utf-8')) if cache_pfad.exists() else {}
    neu, fehler = 0, 0
    for w in eigene_w:
        schl = f"{w['lat']:.5f},{w['lon']:.5f}"
        if schl not in cache and neu < max_laerm and fehler < 3 and not w.get('ungefaehr'):
            try:
                cache[schl] = {'tag': _laerm_abfrage(w['lon'], w['lat'], '2022_STRASSE_24H_ZONEN_OE'),
                               'nacht': _laerm_abfrage(w['lon'], w['lat'], '2022_STRASSE_NACHT_ZONEN_OE')}
                neu += 1
                time.sleep(0.5)
            except Exception as e:  # laerminfo weg: nächstes Mal
                fehler += 1
                log(f"Lärm {w['id']}: {e}")
        c = cache.get(schl)
        laerm = {'tag': _db(c['tag']), 'nacht': _db(c['nacht'])} if c and not w.get('ungefaehr') else None
        k = 'erst' if any(klasse(listings[i]) == 'erst' for i in w['ids'] if i in listings) else \
            next((kk for kk in ('alt', 'nachkrieg') if any(klasse(listings[i]) == kk for i in w['ids'] if i in listings)), '?')
        try:
            p = g.profil(w, gb, laerm)
            p['preis'] = preis_wohnung(w, k, pool, bez_alt.get(w.get('plz')))
            p['ungefaehr'] = bool(w.get('ungefaehr'))
            w['graetzl'] = p
        except Exception as e:
            log(f"Grätzl {w['id']}: {e}")
    if neu:
        cache_pfad.write_text(json.dumps(cache, ensure_ascii=False, indent=0), encoding='utf-8')

    # Kartenebene: Zonen mit Profil und Angebotspreisen
    d = g.d
    zonen = []
    for zid, z in d['zonen'].items():
        xs = innen = [x for x in pool if _nah(z['_bb'], x['lon'], x['lat'], 0) and _in(x['lon'], x['lat'], z['ringe'])]
        # Zu wenige Häuser in der Gegend (Saad 2026-12-03: "Quadratmeterpreise auf Grund von 6 Häusern, wtf"): Ring um die
        # Gegend in 200-m-Schritten bis 1000 m erweitern, bis mindestens 15 Häuser drin sind; Umkreis wird angezeigt
        um = 0
        if len(_haeuser(innen)) < 15:
            kand = [(x, _abstand_ringe(x['lon'], x['lat'], z['ringe'])) for x in pool if _nah(z['_bb'], x['lon'], x['lat'], 1000)]
            for um in (200, 400, 600, 800, 1000):
                xs = [x for x, m in kand if m <= um]
                if len(_haeuser(xs)) >= 15:
                    break
        preis = {**_median_klasse(xs), 'um': um, 'innen': len(_haeuser(innen))} if xs else None
        bez = d['bezirke'].get(z['bez'], {})
        zonen.append({'id': zid, **{k: v for k, v in z.items() if not k.startswith('_')},
                      'preis': preis, 'bezirk': bez,
                      # Grundlage des Zonen-Einkommens: je Zählsprengel Mittelwert und Haushalte (Saad: "auf was bezogen")
                      'sprengel_eink': [[c, d['sprengel'][c]['hh'], d['sprengel'][c]['haushalte']] for c in z['zg']
                                        if (d['sprengel'].get(c) or {}).get('hh')],
                      'wohnungen': [w['id'] for w in eigene_w if (w.get('graetzl') or {}).get('zone') == zid]})
    von = min((r['erstmals'] for r in listings.values()), default='0000-00-00')
    bis = max((r.get('zuletzt') or '' for r in listings.values()), default='0000-00-00')
    tag = lambda d: f"{int(d[8:10])}.{int(d[5:7])}."
    stand = {'preise': f"Angebote {tag(von)}{'' if von[:4] == bis[:4] else von[:4]}–{tag(bis)}{bis[:4]}",
             'vergleich': len(pool), **d['quellen']}
    (root / 'docs' / 'graetzl.json').write_text(json.dumps({'stand': stand, 'wien': d['wien'], 'bezirke': d['bezirke'], 'zonen': zonen}, ensure_ascii=False,
                                                           separators=(',', ':')), encoding='utf-8')
    log(f"Grätzl: {sum(1 for w in eigene_w if w.get('graetzl'))} Wohnungen mit Profil, {len(pool)} Vergleichsangebote, "
        f"{neu} neue Lärmabfragen")
