"""Grätzlprofile (Saad 2026-12-03): Bevölkerung, Einkommen, Wahl, Häuser und Umfeld rund um die Wohnungen.

Schreibt geo/graetzl.json. Daraus hängt `run.py build` jeder Nest- und Brutkasten-Wohnung ein Profil an (w["graetzl"],
Block unter "Lage") und schreibt docs/graetzl.json für die Kartenebene "Grätzl". Lokal laufen lassen (braucht shapely
und Netz): python tools/graetzl.py   (--neu lädt alle Quellen neu statt aus data/graetzl_quellen/)

Ebenen und Stand (immer mit anzeigen):
- Zonen: 13 Grätzl aus 1 bis 8 Zählsprengeln (ZONEN unten, mit Saad abgestimmt 2026-12-03). Getrennt nur, wo sich die
  Sprengel deutlich unterscheiden (Einkommen, Alter, Wahl, Häuser). Neue Wohnungen außerhalb bekommen das Sprengelprofil.
- Einkommen: Statistik Austria, STATatlas, Zählsprengel, Mittelwert netto 2023 (Neubauten danach fehlen noch).
- Alter: STATatlas Raster 250 m, 1.1.2026 (Zelle ums Haus, sonst Zone).
- Herkunft: Stadt Wien OGD, Geburtsland nach Zählbezirk (vie-zbz-pop-sex-agr3-stk-cob-geo2), letzter Stichtag.
- Bildung, Arbeitslosigkeit, Eigentum, Staatsangehörigkeiten: STATatlas, nur Bezirk (BEZIRKE unten, abgefragt 2026-12-03).
- Wahl: Gemeinderatswahl 2025 je Wahlsprengel (data.wien.gv.at WAHLERGEBNISGR251OGD).
- Häuser: Bauzeit aus GEBAEUDEINFOOGD (nur Wohnhäuser), Gemeindebauten aus geo/gemeindebauten.geojson.
- Umfeld: Parks ab 0,5 ha (OEFFGRUENFLOGD), öffentliche Volksschulen und AHS (SCHULEOGD), Märkte (MARKTOGD).
- Straßenlärm macht run.py selbst (laerminfo.at, Zwischenspeicher data/laerm_cache.json).
- Preise macht run.py live aus data/listings.json; Grundbuch-Kaufpreise je Bezirk stehen in BEZIRKE.
"""
import collections
import csv
import io
import json
import math
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from shapely.geometry import Point, Polygon, shape, mapping
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parent.parent
Q = ROOT / "data" / "graetzl_quellen"
NEU = "--neu" in sys.argv
BB = "48.180,16.310,48.255,16.410"  # lat/lon, deckt alle Suchzonen ab (geo/zones.geojson 16.334–16.400 / 48.187–48.253)
BEZ_NR = {1, 2, 3, 4, 5, 6, 9, 17, 18, 19}
PART = ["SPOE", "GRUENE", "NEOS", "OEVP", "FPOE", "KPOE"]

ZONEN = [
    dict(id='karmeliter', name='Karmeliterviertel', kurz='Karmeliterviertel',
         lage='2., Taborstraße bis Große Schiffgasse, Kleine Sperlgasse bis Große Pfarrgasse',
         zg=['02038', '02039', '02042', '02044', '02046']),
    dict(id='hoernesgasse', name='Landstraße um die Hörnesgasse', kurz='Hörnesgasse',
         lage='3., der Zählsprengel um die Hörnesgasse', zg=['03027']),
    dict(id='wieden_mitte', name='Wieden-Mitte (Schlüsselgasse bis Graf-Starhemberg-Gasse)', kurz='Wieden-Mitte',
         lage='4., zwischen Wiedner Hauptstraße und Favoritenstraße, um Schlüsselgasse und Graf-Starhemberg-Gasse',
         zg=['04037', '04038', '04041']),
    dict(id='wieden_sued', name='Wieden-Süd (Mittersteig bis Schaumburgergrund)', kurz='Wieden-Süd',
         lage='4., Mittersteig, Lambrechtgasse, Schönburgstraße bis Johann-Strauß-Gasse',
         zg=['04035', '04036', '04039', '04042', '04043']),
    dict(id='belvedere_west', name='Belvedereviertel westlich des Belvedere', kurz='Belvedere West',
         lage='4., zwischen Favoritenstraße und Prinz-Eugen-Straße, Theresianumgasse bis Weyringergasse',
         zg=['04021', '04024', '04025', '04026']),
    dict(id='berggasse', name='Alsergrund-Süd zwischen Währinger Straße und Liechtensteinstraße', kurz='Alsergrund-Süd',
         lage='9., Berggasse, Wasagasse, Bauernfeldplatz', zg=['09051', '09053', '09054']),
    dict(id='kutschker', name='Kutschkerviertel und Währinger Straße', kurz='Kutschkerviertel',
         lage='18., Währinger Straße, Kutschkermarkt, Riglergasse', zg=['18021', '18022', '18025']),
    dict(id='gentzgasse', name='Gentzgasse bis Staudgasse', kurz='Gentzgasse–Staudgasse',
         lage='18., Gentzgasse, Martinstraße, Staudgasse, Schopenhauerstraße', zg=['18023', '18024', '18031', '18033']),
    dict(id='kreuzgasse', name='Kreuzgassenviertel bis zum Gürtel', kurz='Kreuzgassenviertel',
         lage='18./17., Schulgasse, Kreuzgasse, Antonigasse, Schumanngasse bis Gürtel, Leopold-Ernst-Gasse',
         zg=['18032', '18034', '18035', '18036', '18037', '18038', '18039', '17013']),
    dict(id='sternwarte', name='Zwischen Gymnasiumstraße und Gürtel (Sternwartestraße unten)', kurz='Sternwarte unten',
         lage='18., Sternwartestraße, Weitlofgasse, Währinger Park', zg=['18026', '18027', '18028']),
    dict(id='gersthof_ost', name='Gersthof-Ost (Salierigasse)', kurz='Gersthof-Ost',
         lage='18., zwischen Gersthofer Straße und Wallrißstraße, bei Bahnhof Gersthof', zg=['18046', '18048']),
    dict(id='rudolfinerhaus', name='Oberdöbling um das Rudolfinerhaus', kurz='Rudolfinerhaus',
         lage='19., Billrothstraße bis Hofzeile, Ruthgasse bis Krottenbachstraße', zg=['19040', '19041']),
    dict(id='unterdoebling', name='Unterdöbling nördlich der Ruthgasse', kurz='Unterdöbling',
         lage='19., Saarplatz bis Hohe Warte', zg=['19053']),
]

# Nur pro Bezirk verfügbar (STATatlas, Gemeindebezirke, abgefragt 2026-12-03). hochschule: % der 25–64-Jährigen mit
# Hochschule/Akademie (31.10.2024); alq: Arbeitslosenquote % (31.10.2024); eigentum: % Wohnungseigentum (GWZ 2024);
# staaten: häufigste fremde Staatsangehörigkeiten in % der Bevölkerung (1.1.2026); grundbuch: Kaufpreis Wohnungen €/m²
# 2025 (Statistik Austria, Grundbuch, hedonisches Modell, geometrisches Mittel; für Wien gesamt gibt es keinen Wert).
BEZIRKE = {
    "2": dict(hochschule=42.1, alq=11.1, eigentum=10.8, staaten=[["Deutschland", 4.6], ["Serbien", 3.6], ["Ukraine", 3.5]], grundbuch=5878),
    "3": dict(hochschule=44.2, alq=10.0, eigentum=11.0, staaten=[["Deutschland", 5.2], ["Ukraine", 3.4], ["Serbien", 2.8]], grundbuch=6549),
    "4": dict(hochschule=51.2, alq=9.7, eigentum=12.4, staaten=[["Deutschland", 6.7], ["Ukraine", 2.9], ["Serbien", 2.3]], grundbuch=7243),
    "9": dict(hochschule=55.6, alq=7.5, eigentum=9.9, staaten=[["Deutschland", 8.1], ["Ukraine", 3.0], ["Serbien", 2.1]], grundbuch=6096),
    "17": dict(hochschule=37.0, alq=11.6, eigentum=12.7, staaten=[["Serbien", 5.1], ["Deutschland", 3.9], ["Syrien", 3.9]], grundbuch=5222),
    "18": dict(hochschule=52.8, alq=7.8, eigentum=16.3, staaten=[["Deutschland", 5.7], ["Ukraine", 3.0], ["Serbien", 2.0]], grundbuch=6180),
    "19": dict(hochschule=44.0, alq=9.5, eigentum=16.3, staaten=[["Deutschland", 3.5], ["Ukraine", 3.1], ["Syrien", 2.0]], grundbuch=5655),
}
WIEN_BEZIRKSWERTE = dict(hochschule=31.9, alq=12.2, eigentum=11.6)

VOR1919 = {'1848 -1918', '1884-1918', '1860-1883', '1781-1848', 'vor 1848', '1849-1859', '1683-1740', 'Vor 1683', '1741-1780'}
ZWISCHEN = {'1919 - 1945', '1919-1945'}
NACH = {'nach 1945', '1946-1976', 'Nach 1976'}


# ---------- Quellen (mit Zwischenspeicher) ----------
def holen(url, timeout=300):
    for k in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "wien-wohnungssuche (privat)"})
            return urllib.request.urlopen(req, timeout=timeout).read()
        except Exception:
            if k == 2:
                raise
            time.sleep(3)


def wfs(layer, bbox=None):
    p = Q / f"{layer}.json"
    if p.exists() and not NEU:
        return json.loads(p.read_text(encoding="utf-8"))
    u = (f"https://data.wien.gv.at/daten/geo?service=WFS&request=GetFeature&version=1.1.0&typeName=ogdwien:{layer}"
         f"&srsName=EPSG:4326&outputFormat=json")
    if bbox:
        u += f"&bbox={bbox},urn:ogc:def:crs:EPSG::4326"
    d = json.loads(holen(u))
    Q.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    print(layer, len(d["features"]), flush=True)
    return d


def merc(lon, lat):
    return lon * 20037508.34 / 180, math.log(math.tan((90 + lat) * math.pi / 360)) / (math.pi / 180) * 20037508.34 / 180


def unmerc(x, y):
    return x / 20037508.34 * 180, math.degrees(2 * math.atan(math.exp(y / 20037508.34 * math.pi)) - math.pi / 2)


def atlas(layer, params, lon, lat, d=15):
    """STATatlas WMS GetFeatureInfo an einem Punkt"""
    x, y = merc(lon, lat)
    vp = ';'.join(f'{k}:{v}' for k, v in params.items())
    q = {'SERVICE': 'WMS', 'VERSION': '1.3.0', 'REQUEST': 'GetFeatureInfo', 'LAYERS': layer, 'QUERY_LAYERS': layer, 'STYLES': '',
         'CRS': 'EPSG:3857', 'BBOX': f'{x - d},{y - d},{x + d},{y + d}', 'WIDTH': '3', 'HEIGHT': '3', 'I': '1', 'J': '1',
         'INFO_FORMAT': 'application/json', 'FEATURE_COUNT': '5', 'VIEWPARAMS': vp}
    r = holen('https://www.statistik.at/gs-atlas/ATLAS_IMAP/wms?' + urllib.parse.urlencode(q), timeout=120)
    return json.loads(r).get('features') or []


EINK_LAYER = 'ATLAS_IMAP:ZSP_POLY_LUE_DS_PG'
EINK = {'hh_netto': {"YEAR": "2023-10-31", "GT": "v_hh", "V1": "phh_netto_mean", "V2": "phh_netto_sum", "V1_ABS": "phh_netto_sum",
                     "GEN": "1000", "V2FILTER": "-1", "WIENFLAG": "23"},
        'p_netto': {"YEAR": "2023-10-31", "GT": "v_pers", "V1": "netto_mean", "V2": "netto_sum", "V1_ABS": "netto_sum",
                    "GEN": "1000", "V2FILTER": "-1", "WIENFLAG": "23"}}


def einkommen_sprengel(zg):
    """Mittleres Nettoeinkommen je Zählsprengel, ganz Wien (für den Vergleich P = Perzentil der Wiener Haushalte)"""
    p = Q / "einkommen_sprengel.json"
    if p.exists() and not NEU:
        return json.loads(p.read_text(encoding="utf-8"))

    def job(f):
        pt = shape(f['geometry']).buffer(0).representative_point()
        sid = '9' + f['properties']['ZGEB'][:2] + '01' + f['properties']['ZGEB'][2:]
        out = {'id': sid}
        for k, par in EINK.items():
            try:
                fs = atlas(EINK_LAYER, par, pt.x, pt.y, d=30)
                fs = [g for g in fs if g['properties']['ID'] == sid] or fs
                out[k] = fs[0]['properties']['V1'] if fs else None
                out[k + '_sum'] = fs[0]['properties'].get('V1_ABS') if fs else None
            except Exception:
                out[k] = None
        return out
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(job, zg['features']))
    p.write_text(json.dumps(res), encoding="utf-8")
    return res


def geburtsland():
    p = Q / "geburtsland_zaehlbezirk.csv"
    if not p.exists() or NEU:
        p.write_bytes(holen("https://www.wien.gv.at/data/ogd/ma23/vie-zbz-pop-sex-agr3-stk-cob-geo2-2008f.csv"))
    rows = list(csv.reader(io.StringIO(p.read_text(encoding="utf-8")), delimiter=';'))[2:]
    jahr = max(int(r[3]) for r in rows)
    d = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        if int(r[3]) == jahr:
            d[r[2]][0] += int(r[7])
            d[r[2]][1] += int(r[8])
    return jahr, d


# Altersraster 250 m: pro Zelle 31 Abfragen (Einwohner + m/w in 15 Altersgruppen), Ausdrücke lehnt der Server ab
RASTER_LAYER = 'ATLAS_IMAP:RASTER_STATATLAS_PG'
RASTER = {"gt_v": "daten_popreg", "GT": "v_agesex5clu", "YEAR": "2026-01-01", "GT_RASTER": "L000250", "V2": "hws",
          "GEOM": "T_L000250", "v2filter": "0"}
RASTER_SPALTEN = ['hws'] + [f'{s}_{i:02d}' for s in 'mw' for i in range(1, 16)]


def raster_zelle(lon, lat, zellen):
    """Zelle am Punkt holen (falls noch nicht im Zwischenspeicher)"""
    for z in zellen.values():
        if Polygon(z['ring']).contains(Point(lon, lat)):
            return
    neu = None
    for col in RASTER_SPALTEN:
        p = dict(RASTER, V1=col)
        try:
            fs = atlas(RASTER_LAYER, p, lon, lat, d=5)
        except Exception:
            continue
        if not fs:
            return
        f = fs[0]
        neu = neu or zellen.setdefault(f['properties']['ID'], {'ring': [unmerc(*q) for q in f['geometry']['coordinates'][0][:4]]})
        neu[col] = f['properties']['V1']


def altersgruppen(zs):
    tot = sum(z['hws'] for z in zs)
    if not tot:
        return None
    n = lambda rg: sum(z.get(f'{s}_{i:02d}', 0) or 0 for z in zs for s in 'mw' for i in rg)
    u15, a3044, bis74 = n(range(1, 4)), n(range(7, 10)), n(range(1, 16))
    return {'ew': tot, 'u15': round(100 * u15 / tot, 1), 'a3044': round(100 * a3044 / tot, 1), 'a75': round(100 * (tot - bis74) / tot, 1)}


def rund(geom, nk=5, vereinfachen=0.00002):
    """GeoJSON-Ringe gerundet, als Liste von Polygonen [[außen, loch, ...], ...]"""
    g = geom.simplify(vereinfachen) if vereinfachen else geom
    polys = [g] if g.geom_type == 'Polygon' else list(getattr(g, 'geoms', []))
    out = []
    for p in polys:
        if p.is_empty:
            continue
        out.append([[[round(x, nk), round(y, nk)] for x, y in r.coords] for r in [p.exterior, *p.interiors]])
    return out


def main():
    zg_fc = wfs("ZAEHLGEBIETOGD")
    zg = {f['properties']['ZGEB']: f for f in zg_fc['features']}
    wahl = wfs("WAHLERGEBNISGR251OGD")['features']
    gruen = wfs("OEFFGRUENFLOGD", BB)['features']
    schulen = wfs("SCHULEOGD", BB)['features']
    maerkte = wfs("MARKTOGD", BB)['features']
    geb = wfs("GEBAEUDEINFOOGD", BB)['features']
    gb = json.loads((ROOT / "geo" / "gemeindebauten.geojson").read_text(encoding="utf-8"))['features']
    ek = {e['id']: e for e in einkommen_sprengel(zg_fc)}
    jahr_herk, herk = geburtsland()

    zsp = lambda c: '9' + c[:2] + '01' + c[2:]
    hh_vert = sorted((e['hh_netto'], e['hh_netto_sum'] / e['hh_netto']) for e in ek.values() if e.get('hh_netto') and e.get('hh_netto_sum'))
    tot_hh = sum(w for _, w in hh_vert)
    pctl = lambda v: round(100 * sum(w for x, w in hh_vert if x < v) / tot_hh)
    wien_hh = round(sum(x * w for x, w in hh_vert) / tot_hh)

    def einkommen(codes):
        es = [ek[zsp(c)] for c in codes if ek.get(zsp(c), {}).get('hh_netto') and ek[zsp(c)].get('hh_netto_sum')]
        if not es:
            return None
        s = sum(e['hh_netto_sum'] for e in es)
        h = sum(e['hh_netto_sum'] / e['hh_netto'] for e in es)
        return {'hh': round(s / h), 'p': pctl(s / h), 'haushalte': round(h)}

    def wahl_summe(fs):
        sv = collections.Counter()
        ber = abg = 0
        for f in fs:
            q = f['properties']
            ber += q['ANZAHLWAHLBERECHTIGTE']
            abg += q['ABGEGEBENESTIMMEN']
            for k in PART:
                sv[k] += max(q[k + '_STIMMEN'], 0)
            sv['_g'] += q['GUELTIGESTIMMEN']
        return {'bet': round(100 * abg / ber, 1), **{k: round(100 * sv[k] / sv['_g'], 1) for k in PART}} if ber else None

    # Wien gesamt
    gl_w = [sum(v[0] for v in herk.values()), sum(v[1] for v in herk.values())]
    out = {'stand': time.strftime('%Y-%m-%d'),
           'quellen': {'einkommen': 'Zählsprengel, Mittelwert netto 2023 (Statistik Austria, STATatlas); Neubauten danach noch nicht drin',
                       'alter': 'Raster 250 m, 1.1.2026 (STATatlas)', 'herkunft': f'Zählbezirk, Geburtsland, 1.1.{jahr_herk} (Stadt Wien)',
                       'bezirk': 'nur Bezirk: Bildung und Arbeit 31.10.2024, Eigentum GWZ 2024, Staatsangehörigkeit 1.1.2026 (STATatlas)',
                       'wahl': 'Gemeinderatswahl 2025, Wahlsprengel', 'grundbuch': 'Grundbuch-Kaufpreise 2025 je Bezirk (Statistik Austria)'},
           'wien': {'hh': wien_hh, 'geb_ausland': round(100 * gl_w[1] / sum(gl_w), 1), 'wahl': wahl_summe(wahl), **WIEN_BEZIRKSWERTE,
                    'alter': {'u15': 14.3, 'a3044': 23.5, 'a75': 8.3},
                    # Gebäude vor 1919 in % aller Gebäude (GWZ 2024, STATatlas); Gemeindebau-Wohnungen je Haushalt (unten berechnet)
                    'altbau': 17.4},
           'bezirke': BEZIRKE}

    # Gemeindebau-Wohnungen in % der Wiener Haushalte (Wohnungen aus GEMBAUTENFLOGD, Haushalte aus der Einkommensstatistik)
    out['wien']['gemeindebau_anteil'] = round(100 * sum(f['properties'].get('WOHNUNGSANZAHL') or 0 for f in gb) / sum(w for _, w in hh_vert))
    # Herkunft je Zählbezirk und Bezirk
    bez_h = collections.defaultdict(lambda: [0, 0])
    out['zbez'] = {}
    for k, (a, f) in herk.items():
        bez_h[str(int(k[1:3]))][0] += a
        bez_h[str(int(k[1:3]))][1] += f
        if int(k[1:3]) in BEZ_NR and a + f:
            out['zbez'][k[1:]] = {'geb_ausland': round(100 * f / (a + f), 1), 'ew': a + f}
    for b, (a, f) in bez_h.items():
        if b in out['bezirke']:
            out['bezirke'][b]['geb_ausland'] = round(100 * f / (a + f), 1)

    # Zählsprengel in unseren Bezirken (Fallback-Profil und Einkommen ums Haus)
    out['sprengel'] = {}
    for c, f in zg.items():
        if int(c[:2]) not in BEZ_NR:
            continue
        e = einkommen([c])
        out['sprengel'][c] = {'zbez': f['properties']['ZBEZ'], 'ringe': rund(shape(f['geometry']).buffer(0)), **(e or {})}

    # Wahlsprengel in unseren Bezirken
    out['wahl'] = []
    for f in wahl:
        q = f['properties']
        if int(q['BEZ']) not in BEZ_NR:
            continue
        out['wahl'].append({'kurz': q['SPRENGEL_KURZ'], 'ringe': rund(shape(f['geometry']).buffer(0)), **(wahl_summe([f]) or {})})

    # Altersraster: Zellen der Zonen sind im Zwischenspeicher; dazu die Zellen um alle Nest-/Brutkasten-Wohnungen
    zellen = json.loads((Q / "raster_alter.json").read_text(encoding="utf-8")) if (Q / "raster_alter.json").exists() else {}
    try:
        karte = json.loads((ROOT / "docs" / "listings.json").read_text(encoding="utf-8"))['wohnungen']
        mark = json.loads((ROOT / "data" / "markierungen.json").read_text(encoding="utf-8"))
        nest = set(mark.get('gemerkt', {}))
        punkte = [(w['lon'], w['lat']) for w in karte if w.get('lat') and set(w['ids']) & nest]
    except Exception:
        punkte = []
    vorher = len(zellen)
    for lon, lat in punkte:
        raster_zelle(lon, lat, zellen)
    if len(zellen) > vorher:
        print('neue Rasterzellen', len(zellen) - vorher)
        (Q / "raster_alter.json").write_text(json.dumps(zellen), encoding="utf-8")
    out['raster'] = []
    for cid, z in zellen.items():
        if len(z) < 32:
            continue
        a = altersgruppen([z])
        if a:
            out['raster'].append({'ring': [[round(x, 5), round(y, 5)] for x, y in z['ring']], **a})
    poly_zellen = [(Polygon(z['ring']), z) for z in zellen.values() if len(z) >= 32]

    # Häuser (Wohnnutzung mit Bauzeit) als Punkte: v = vor 1919, z = 1919–1945, n = nach 1945
    out['haeuser'] = []
    for f in geb:
        q = f['properties']
        if q['L_NUTZUNG'] != 'Wohnnutzung':
            continue
        k = 'v' if q['L_BAUJ'] in VOR1919 else 'z' if q['L_BAUJ'] in ZWISCHEN else 'n' if q['L_BAUJ'] in NACH else None
        if k:
            x, y = f['geometry']['coordinates'][:2]
            out['haeuser'].append([round(x, 5), round(y, 5), k])

    # Umfeld
    out['parks'] = []
    for f in gruen:
        q = f['properties']
        if (q.get('FLAECHE') or 0) >= 5000:
            out['parks'].append({'n': q['T_LANG'] or q['T_TEXT'], 'ha': round(q['FLAECHE'] / 1e4, 1),
                                 'ringe': rund(shape(f['geometry']).buffer(0), vereinfachen=0.00005)})
    out['schulen'] = []
    for f in schulen:
        q = f['properties']
        art = {'Volksschule (öffentlich)': 'vs', 'Allgemeinbildende höhere Schule (öffentlich)': 'ahs'}.get(q['ART_TXT'])
        if art:
            x, y = f['geometry']['coordinates'][:2]
            out['schulen'].append({'art': art, 'n': q['NAME'], 'p': [round(x, 5), round(y, 5)]})
    out['maerkte'] = []
    for f in maerkte:
        x, y = f['geometry']['coordinates'][:2]
        out['maerkte'].append({'n': f['properties']['MARKT_TXT'], 'p': [round(x, 5), round(y, 5)]})

    # Zonen
    out['zonen'] = {}
    for z in ZONEN:
        poly = unary_union([shape(zg[c]['geometry']).buffer(0) for c in z['zg']]).buffer(0.00002).buffer(-0.00002)
        e = einkommen(z['zg'])
        zs = [c for p, c in poly_zellen if poly.contains(p.centroid)]
        if len(zs) < 3:
            zs = [c for p, c in poly_zellen if p.intersection(poly).area > 0.3 * p.area]
        ws = [f for f in wahl if poly.intersects(shape(f['geometry'])) and poly.intersection(shape(f['geometry'])).area >= 0.5 * shape(f['geometry']).area]
        hs = [q['L_BAUJ'] for f in geb for q in [f['properties']] if q['L_NUTZUNG'] == 'Wohnnutzung'
              and q['L_BAUJ'] in VOR1919 | ZWISCHEN | NACH and poly.contains(Point(f['geometry']['coordinates'][:2]))]
        gbw = sum(f['properties']['WOHNUNGSANZAHL'] or 0 for f in gb if poly.contains(shape(f['geometry']).representative_point()))
        zb = collections.Counter(zg[c]['properties']['ZBEZ'] for c in z['zg'])
        h = [(out['zbez'][b]['geb_ausland'], out['zbez'][b]['ew'] * n) for b, n in zb.items() if b in out['zbez']]
        out['zonen'][z['id']] = {
            **{k: z[k] for k in ('name', 'kurz', 'lage', 'zg')},
            'bez': str(int(z['zg'][0][:2])),
            'einkommen': e, 'alter': altersgruppen(zs), 'wahl': wahl_summe(ws), 'wahlsprengel': len(ws),
            'haeuser': {'n': len(hs), 'vor1919': round(100 * sum(x in VOR1919 for x in hs) / len(hs)),
                        'nach1945': round(100 * sum(x in NACH for x in hs) / len(hs))} if hs else None,
            'gemeindebau_whg': gbw, 'gemeindebau_anteil': round(100 * gbw / e['haushalte']) if e and e.get('haushalte') else None,
            'geb_ausland': round(sum(a * w for a, w in h) / sum(w for _, w in h), 1) if h else None,
            'zbez': sorted(zb), 'flaeche_ha': round(poly.area * 74400 * 111200 / 1e4),
            'ringe': rund(poly)}
        print(z['id'], {k: v for k, v in out['zonen'][z['id']].items() if k not in ('ringe', 'name', 'lage', 'zg')}, flush=True)

    p = ROOT / "geo" / "graetzl.json"
    p.write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')), encoding="utf-8")
    print(p, round(p.stat().st_size / 1e6, 2), 'MB;', len(out['sprengel']), 'Sprengel,', len(out['wahl']), 'Wahlsprengel,',
          len(out['raster']), 'Rasterzellen,', len(out['haeuser']), 'Häuser,', len(out['parks']), 'Parks')


if __name__ == "__main__":
    main()
