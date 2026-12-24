#!/usr/bin/env python3
"""Extracción reproducible Prados de Aragón, Nezahualcóyotl (058).
Fuentes: open-mexico/mexico-geojson (SEPOMEX), qgismexico/mexico_geo_data
(directorio), INEGI ArcGIS Marco Geoestadístico 2024/vialidades, OSM Overpass.
Sin GeoPandas: stdlib + requests. Geometrías GeoJSON en EPSG:4326;
mediciones proyectadas a EPSG:32614 (UTM 14N, WGS84) con fórmula transversal.
No inventa polígono de parque: solo capas fuente y bbox de estudio.
"""
from __future__ import annotations
import json, math, subprocess, sys, time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT, DOCS = ROOT/'data/raw', ROOT/'output', ROOT/'docs'
for d in (RAW, OUT, DOCS): d.mkdir(parents=True, exist_ok=True)
UA = {'User-Agent': 'prados-aragon-gis/1.0 (open-data reproducible extraction)'}
CP_PRINCIPAL, CP_CONTEXTO = 57179, 57170  # 57179 Prados; 57170 citado/Bosques contexto
MUN = '058'

# --- UTM 14N EPSG:32614 ---
def utm14(lon, lat):
    a, f, k0 = 6378137.0, 1/298.257223563, 0.9996
    e2 = f*(2-f); ep2 = e2/(1-e2); phi, lam = map(math.radians, (lat, lon))
    lam0 = math.radians(-99.0); s, c, t = math.sin(phi), math.cos(phi), math.tan(phi)
    N = a/math.sqrt(1-e2*s*s); T, C, A = t*t, ep2*c*c, (lam-lam0)*c
    M = a*((1-e2/4-3*e2**2/64-5*e2**3/256)*phi
           -(3*e2/8+3*e2**2/32+45*e2**3/1024)*math.sin(2*phi)
           +(15*e2**2/256+45*e2**3/1024)*math.sin(4*phi)
           -(35*e2**3/3072)*math.sin(6*phi))
    x = k0*N*(A+(1-T+C)*A**3/6+(5-18*T+T*T+72*C-58*ep2)*A**5/120)+500000
    y = k0*(M+N*t*(A*A/2+(5-T+9*C+4*C*C)*A**4/24
                   +(61-58*T+T*T+600*C-330*ep2)*A**6/720))
    return x, y

def coords(g):
    if not g: return
    t, c = g.get('type'), g.get('coordinates')
    if t == 'Point': yield c
    elif t in ('LineString','MultiPoint'): yield from c
    elif t in ('Polygon','MultiLineString'):
        for part in c: yield from part
    elif t == 'MultiPolygon':
        for poly in c:
            for part in poly: yield from part
    elif t == 'GeometryCollection':
        for x in g.get('geometries', []): yield from coords(x)

def bbox_of(features):
    pts = [p for f in features for p in coords(f.get('geometry'))]
    return [min(p[0] for p in pts), min(p[1] for p in pts),
            max(p[0] for p in pts), max(p[1] for p in pts)]

def line_len_m(line):
    pts = [utm14(x, y) for x, y in line]
    return sum(math.hypot(b[0]-a[0], b[1]-a[1]) for a, b in zip(pts, pts[1:]))

def ring_area_m2(ring):
    pts = [utm14(x, y) for x, y in ring]
    return abs(sum(a[0]*b[1]-b[0]*a[1] for a, b in zip(pts, pts[1:]+pts[:1])))/2

def measure(g):
    """(longitud_m, area_m2) en EPSG:32614."""
    if not g: return 0.0, 0.0
    t, c = g['type'], g.get('coordinates')
    if t == 'LineString': return line_len_m(c), 0.0
    if t == 'MultiLineString': return sum(line_len_m(x) for x in c), 0.0
    if t == 'Polygon':
        per = sum(line_len_m(r) for r in c)
        area = ring_area_m2(c[0]) - sum(ring_area_m2(r) for r in c[1:])
        return per, max(area, 0.0)
    if t == 'MultiPolygon':
        vals = [measure({'type':'Polygon','coordinates':p}) for p in c]
        return sum(v[0] for v in vals), sum(v[1] for v in vals)
    return 0.0, 0.0

def enrich(features, fuente):
    for f in features:
        L, A = measure(f.get('geometry'))
        p = f.setdefault('properties', {})
        p.update(fuente=fuente, crs_medicion='EPSG:32614',
                 longitud_m=round(L, 2), area_m2=round(A, 2))
    return features

def save(name, features, extra=None):
    fc = {'type':'FeatureCollection','name':name,
          'crs':{'type':'name','properties':{'name':'urn:ogc:def:crs:OGC:1.3:CRS84'}},
          'features':features}
    if extra: fc.update(extra)
    path = OUT/f'{name}.geojson'
    path.write_text(json.dumps(fc, ensure_ascii=False), encoding='utf-8')
    return path

def clone(repo, dirname):
    dest = RAW/dirname
    if (dest/'.git').exists():
        subprocess.run(['git','-C',str(dest),'pull','--ff-only','--depth','1'],
                       check=False, capture_output=True, text=True)
    else:
        subprocess.run(['git','clone','--depth','1','--filter=blob:none','--sparse',f'https://github.com/{repo}.git',str(dest)],
                       check=True, capture_output=True, text=True)
    rev = subprocess.run(['git','-C',str(dest),'rev-parse','HEAD'],
                         capture_output=True, text=True).stdout.strip()
    return dest, rev

def arcgis(service, bbox, where='1=1'):
    url = f'https://lcidsig.inegi.org.mx/server/rest/services/Hosted/{service}/FeatureServer/0/query'
    feats, offset = [], 0
    while True:
        q = {'where':where,'geometry':','.join(map(str,bbox)),
             'geometryType':'esriGeometryEnvelope','inSR':4326,
             'spatialRel':'esriSpatialRelIntersects','outFields':'*','outSR':4326,
             'f':'geojson','resultRecordCount':2000,'resultOffset':offset,
             'orderByFields':'objectid' if 'Vialidades' in service else 'fid'}
        r = requests.get(url, params=q, headers=UA, timeout=120); r.raise_for_status()
        page = r.json().get('features', []); feats += page
        if len(page) < 2000: return feats, url
        offset += len(page)

def osm_geometry(el):
    if el['type'] == 'node': return {'type':'Point','coordinates':[el['lon'],el['lat']]}
    if el['type'] == 'way':
        pts = [[p['lon'],p['lat']] for p in el.get('geometry',[])]
        if len(pts) < 2: return None
        tags = el.get('tags',{})
        closed = pts[0] == pts[-1] and len(pts) >= 4
        area_tags = any(k in tags for k in ('leisure','landuse','amenity','building','natural'))
        if closed and area_tags and 'highway' not in tags:
            return {'type':'Polygon','coordinates':[pts]}
        return {'type':'LineString','coordinates':pts}
    if el['type'] == 'relation':
        polys, lines = [], []
        for m in el.get('members',[]):
            pts = [[p['lon'],p['lat']] for p in m.get('geometry',[])]
            if len(pts) >= 4 and pts[0] == pts[-1]: polys.append([pts])
            elif len(pts) >= 2: lines.append(pts)
        if polys: return {'type':'MultiPolygon','coordinates':polys}
        if lines: return {'type':'MultiLineString','coordinates':lines}
    return None

def main():
    t0 = time.time(); log = {'ejecutado_utc':datetime.now(timezone.utc).isoformat(),
                              'crs_medicion':'EPSG:32614','fuentes':{},'capas':{},'limites':[]}
    # 1) Repos pedidos
    mx, rev1 = clone('open-mexico/mexico-geojson','mexico-geojson')
    qg, rev2 = clone('qgismexico/mexico_geo_data','mexico_geo_data')
    log['fuentes']['open-mexico/mexico-geojson'] = {'commit':rev1,'licencia':'MIT (repo); datos SEPOMEX/Correos de México según README'}
    log['fuentes']['qgismexico/mexico_geo_data'] = {'commit':rev2,'uso':'directorio de fuentes; enlaza INEGI Marco Geoestadístico'}
    data = json.loads((mx/'15-Mex.geojson').read_text(encoding='utf-8'))
    colonia = []
    for cp, rol in ((CP_PRINCIPAL,'principal_prados_aragon'),(CP_CONTEXTO,'contexto_cp_citado_57170')):
        for f in data['features']:
            if f['properties'].get('d_codigo') == cp:
                g = json.loads(json.dumps(f)); g['properties'].update(cp=cp, rol=rol,
                    nota='Polígono postal SEPOMEX vía repo; no es límite legal de colonia ni polígono de parque')
                colonia.append(g)
    enrich(colonia, 'open-mexico/mexico-geojson 15-Mex.geojson')
    save('colonia_cp', colonia)
    principal = [f for f in colonia if f['properties']['cp']==CP_PRINCIPAL]
    bb = bbox_of(principal)
    # bbox estudio: CP principal + ~350 m
    study = [bb[0]-0.0035, bb[1]-0.0032, bb[2]+0.0035, bb[3]+0.0032]
    log['bbox_cp_57179'] = bb; log['bbox_estudio'] = study
    log['capas']['colonia_cp'] = {'n':len(colonia),
        'area_cp57179_m2':principal[0]['properties']['area_m2'],
        'area_cp57170_m2':[f['properties']['area_m2'] for f in colonia if f['properties']['cp']==CP_CONTEXTO][0]}

    # 2) INEGI oficial vía ArcGIS (Marco Geoestadístico 2024 + vialidades)
    inegi = {}
    for name, service, where in [
        ('inegi_municipio_058','Áreas_geoestadísticas_municipales_2024',"cve_ent='15' AND cve_mun='058'"),
        ('inegi_ageb_2024','Áreas_geoestadísticas_básicas_2024',"cve_ent='15' AND cve_mun='058'"),
        ('inegi_ejes_viales',"Vialidades_INEGI","cve_ent='15' AND cve_mun='058'")]:
        try:
            feats, url = arcgis(service, study, where)
            enrich(feats, f'INEGI {service}')
            save(name, feats); inegi[name] = feats
            log['fuentes'][name] = {'servicio':url,'n':len(feats)}
            log['capas'][name] = {'n':len(feats),
                'longitud_total_m':round(sum(f['properties']['longitud_m'] for f in feats),2),
                'area_total_m2':round(sum(f['properties']['area_m2'] for f in feats),2)}
        except Exception as e:
            log['limites'].append(f'INEGI {service}: {e}')
    log['limites'].append('Manzanas INEGI: el servicio ArcGIS consultado no expone capa nacional de manzanas; se entregan AGEB 2024 oficiales y manzanas aproximadas OSM (landuse) sin equipararlas a manzana geoestadística.')

    # 3) OSM Overpass (consulta guardada)
    s,w,n,e = study[1],study[0],study[3],study[2]
    query = f"""[out:json][timeout:120];
(
  way["highway"]({s},{w},{n},{e});
  relation["highway"]({s},{w},{n},{e});
  nwr["leisure"~"park|garden|playground|pitch|recreation_ground"]({s},{w},{n},{e});
  nwr["landuse"~"recreation_ground|grass|village_green|residential|commercial|retail|education"]({s},{w},{n},{e});
  nwr["amenity"~"school|kindergarten|college|university|marketplace|hospital|clinic|place_of_worship|library|community_centre|police|fire_station"]({s},{w},{n},{e});
  nwr["building"~"school|university|hospital|public|civic|retail|commercial"]({s},{w},{n},{e});
  node["place"="neighbourhood"]({s},{w},{n},{e});
);
out geom;"""
    (ROOT/'scripts/overpass_prados_aragon.overpassql').write_text(query+'\n',encoding='utf-8')
    osm = None
    for intento in range(3):
        try:
            r = requests.post('https://overpass-api.de/api/interpreter', data={'data':query},
                              headers=UA, timeout=180); r.raise_for_status(); osm = r.json(); break
        except Exception as e:
            if intento == 2 and (RAW/'overpass_prados_aragon.json').exists():
                osm = json.loads((RAW/'overpass_prados_aragon.json').read_text(encoding='utf-8'))
                log['limites'].append(f'Overpass falló ({e}); se reutilizó caché raw de corrida anterior.')
            elif intento == 2: raise
            else: time.sleep(10*(intento+1))
    (RAW/'overpass_prados_aragon.json').write_text(
        json.dumps(osm,ensure_ascii=False),encoding='utf-8')
    log['fuentes']['OpenStreetMap Overpass'] = {
        'endpoint':'https://overpass-api.de/api/interpreter',
        'timestamp_osm_base':osm.get('osm3s',{}).get('timestamp_osm_base'),
        'licencia':'ODbL 1.0; © OpenStreetMap contributors','elementos':len(osm.get('elements',[]))}
    layers = {'osm_calles':[],'osm_parques_areas_verdes':[],'osm_equipamiento':[],
              'osm_manzanas_aproximadas':[],'osm_lugares':[]}
    for el in osm.get('elements',[]):
        g = osm_geometry(el)
        if not g: continue
        tags = el.get('tags',{})
        f = {'type':'Feature','geometry':g,
             'properties':{'osm_type':el['type'],'osm_id':el['id'],**tags}}
        if 'highway' in tags: layers['osm_calles'].append(f)
        elif tags.get('place') == 'neighbourhood': layers['osm_lugares'].append(f)
        elif tags.get('leisure') in ('park','garden','playground','pitch','recreation_ground') or \
             tags.get('landuse') in ('recreation_ground','grass','village_green'):
            layers['osm_parques_areas_verdes'].append(f)
        elif tags.get('landuse') in ('residential','commercial','retail','education'):
            layers['osm_manzanas_aproximadas'].append(f)
        else: layers['osm_equipamiento'].append(f)
    for name, feats in layers.items():
        enrich(feats,'OpenStreetMap/Overpass'); save(name,feats)
        log['capas'][name] = {'n':len(feats),
            'longitud_total_m':round(sum(f['properties']['longitud_m'] for f in feats),2),
            'area_total_m2':round(sum(f['properties']['area_m2'] for f in feats),2),
            'nombres':sorted({f['properties'].get('name') for f in feats if f['properties'].get('name')})[:80]}

    # 4) NextGIS + Neza: accesibilidad documentada, sin credenciales
    for label,url in [('NextGIS Data MX-CITY-010','https://data.nextgis.com/es/region/MX-CITY-010/base/'),
                      ('Nezahualcóyotl oficial','https://www.neza.gob.mx/'),
                      ('INEGI Marco Geoestadístico','https://www.inegi.org.mx/temas/mg/')]:
        try:
            rr = requests.get(url,headers=UA,timeout=45,allow_redirects=True)
            log['fuentes'][label] = {'url':url,'http':rr.status_code,'url_final':rr.url,
                                     'bytes':len(rr.content)}
            if label.startswith('NextGIS'):
                log['limites'].append('NextGIS Data: página accesible, descarga de extracto puede requerir cuenta/producto; se usa OSM Overpass como equivalente abierto ODbL.')
            if label.startswith('Nezahual'):
                log['limites'].append('Neza PMDU/Atlas: portal oficial accesible; no se localizó capa GIS descargable directa en esta corrida, no se digitalizó zonificación desde PDF.')
        except Exception as ex:
            log['fuentes'][label] = {'url':url,'error':str(ex)}
            log['limites'].append(f'{label}: {ex}')

    # Conteos con centroide de vértices dentro del polígono postal principal
    ring = principal[0]['geometry']['coordinates'][0]
    def dentro(pt):
        x,y=pt; c=False
        for a,b in zip(ring,ring[1:]+ring[:1]):
            if ((a[1]>y)!=(b[1]>y)) and x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]: c=not c
        return c
    log['dentro_cp_57179_centroide']={}
    for name,feats in [('inegi_ejes_viales',inegi.get('inegi_ejes_viales',[]))]+list(layers.items()):
        sel=[]
        for f in feats:
            ps=list(coords(f.get('geometry')))
            if ps and dentro([sum(q[0] for q in ps)/len(ps),sum(q[1] for q in ps)/len(ps)]): sel.append(f)
        log['dentro_cp_57179_centroide'][name]={'n':len(sel),
          'longitud_m':round(sum(f['properties']['longitud_m'] for f in sel),2),
          'area_m2':round(sum(f['properties']['area_m2'] for f in sel),2)}
    log['segundos'] = round(time.time()-t0,2)
    (OUT/'resumen.json').write_text(json.dumps(log,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(log,ensure_ascii=False,indent=2))

if __name__ == '__main__':
    try: main()
    except Exception as e:
        print(f'ERROR: {e}',file=sys.stderr); raise
