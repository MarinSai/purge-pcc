# Prépare src/data.json pour la carte de la prison de Qincheng.
# Fond : OpenStreetMap (bâtiments, murs, routes, bois, eau), relevé le 2 décembre 2026.
# Phases de travaux : emprises tracées à la main sur les images Esri World Imagery Wayback
# (Maxar 7 mai 2016, 3 août 2020, 28 janvier 2022 ; Maxar 14 septembre 2023 ; Vantor 26 janvier 2026),
# chantier de 2026 situé d'après The Economist (19 novembre 2026) et vérifié sur Sentinel-2 (octobre 2026).
# Usage : python3 donnees/build_data.py ../data/osm.json src/data.json
import json, math, sys

LON0, LAT0 = 116.3840, 40.2420
# Web Mercator en pixels au niveau de zoom 20 (pour se caler sur les tuiles d'imagerie), origine au centre
Z = 20
def M(lon, lat):
    n = 256 * 2 ** Z
    return ((lon + 180) / 360 * n, (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n)
X0, Y0 = M(LON0, LAT0)
KX = KY = 0  # inutilisés
MPU = 156543.03392 * math.cos(math.radians(LAT0)) / 2 ** Z  # mètres par unité

def P(lon, lat):
    x, y = M(lon, lat)
    return (x - X0, y - Y0)

def chemin(pts, ferme=True):
    q = [P(*p) for p in pts]
    s = 'M' + 'L'.join(f'{x:.1f},{y:.1f}' for x, y in q)
    return s + ('Z' if ferme else '')

def rect(lo0, lo1, la0, la1):
    return [[lo0, la0], [lo1, la0], [lo1, la1], [lo0, la1], [lo0, la0]]

def aire(pts):
    q = [P(*p) for p in pts]
    return abs(sum(q[i][0] * q[i + 1][1] - q[i + 1][0] * q[i][1] for i in range(len(q) - 1))) / 2 * MPU * MPU

def stade(lo0, lo1, la0, la1, n=14):
    # piste d'athlétisme : rectangle à bouts arrondis, en mètres puis reconvertie
    x0, y1 = P(lo0, la0); x1, y0 = P(lo1, la1)
    r = (y1 - y0) / 2; cy = (y0 + y1) / 2
    pts = []
    for i in range(n + 1):
        a = -math.pi / 2 + math.pi * i / n
        pts.append((x1 - r + r * math.cos(a), cy + r * math.sin(a)))
    for i in range(n + 1):
        a = math.pi / 2 + math.pi * i / n
        pts.append((x0 + r + r * math.cos(a), cy + r * math.sin(a)))
    return 'M' + 'L'.join(f'{x:.1f},{y:.1f}' for x, y in pts) + 'Z'

osm = json.load(open(sys.argv[1]))
BB = (116.3765, 116.3915, 40.2360, 40.2480)

def dedans(g):
    return any(BB[0] <= x <= BB[1] and BB[2] <= y <= BB[3] for x, y in g)

# bâtiments rasés en 2026 (The Economist : deux blocs démolis pour un complexe plus grand)
RASES = {992373611, 992373629}
# bloc nord-est rénové en 2021-2022 (absent de la base « inchangée »)
RENOVE = 992373630

bat, rases, renove, murs, routes, grandes, bois, eau, prison = [], [], [], [], [], [], [], [], []
for e in osm:
    t = e.get('tags') or {}
    g = e.get('g')
    if not g or not dedans(g):
        continue
    if 'building' in t:
        if t.get('man_made') == 'tower':
            continue
        if e['id'] in RASES:
            rases.append(chemin(g))
        elif e['id'] == RENOVE:
            renove.append(chemin(g))
        else:
            bat.append(chemin(g))
    elif t.get('barrier') == 'wall':
        murs.append(chemin(g, False))
    elif t.get('amenity') == 'prison':
        prison.append(chemin(g))
    elif t.get('natural') in ('wood',) or t.get('landuse') in ('forest', 'orchard'):
        bois.append(chemin(g))
    elif t.get('natural') == 'water':
        eau.append(chemin(g))
    elif 'highway' in t and t['highway'] not in ('footway', 'path', 'steps'):
        (grandes if t['highway'] in ('primary', 'secondary', 'tertiary') else routes).append(chemin(g, False))

# ---- phases de travaux (lon, lat) ----
# 1. Caserne à l'ouest, sur des terres agricoles : en chantier sur l'image du 28 janvier 2022,
#    achevée sur celle du 14 septembre 2023 (absente le 3 août 2020).
CASERNE_ENCEINTE = rect(116.37935, 116.38183, 40.23941, 40.24190)
CASERNE_BAT = [
    rect(116.37958, 116.38031, 40.24007, 40.24076),
    rect(116.38043, 116.38113, 40.23988, 40.24081),
    rect(116.38122, 116.38180, 40.24015, 40.24084),
    rect(116.37967, 116.38002, 40.23947, 40.23984),
    rect(116.38011, 116.38039, 40.23947, 40.23975),
]
CASERNE_PISTE = (116.37962, 116.38160, 40.24088, 40.24172)
# bâtiments neufs le long du mur ouest (absents le 3 août 2020, présents le 28 janvier 2022)
BANDE_BAT = [
    rect(116.38125, 116.38165, 40.24338, 40.24361),
    rect(116.38127, 116.38169, 40.24263, 40.24336),
    rect(116.38095, 116.38171, 40.24221, 40.24254),
]
BANDE_ENCEINTE = rect(116.38095, 116.38171, 40.24207, 40.24374)
# 2. Enclos d'exercice accolés au bloc rénové (visibles le 28 janvier 2022)
ENCLOS = rect(116.38463, 116.38481, 40.24294, 40.24336)
# 3. Chantiers de 2026 (The Economist, images de 2026 ; nord confirmé par Sentinel-2, octobre 2026)
CELLULES = rect(116.38180, 116.38390, 40.24270, 40.24340)
CHANTIER_EST = rect(116.38610, 116.38750, 40.24162, 40.24328)
ADMIN = rect(116.38250, 116.38500, 40.24090, 40.24160)


# Emprises retracées sur l'image Vantor du 26 janvier 2026 (pixels de la mosaïque z18 réduite à 72 %,
# origine z18 x=55248733, y=25345728) : voir donnees/emprises_px.py
EMP_S, EMP_X0, EMP_Y0 = 0.72, 55248733, 25345728
def depx(pts):
    n = 256 * 2 ** 18; out = []
    for x, y in list(pts) + [pts[0]]:
        X = x / EMP_S + EMP_X0; Y = y / EMP_S + EMP_Y0
        lon = X / n * 360 - 180
        lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * Y / n))))
        out.append([lon, lat])
    return out
sys.path.insert(0, __file__.rsplit('/', 1)[0])
from emprises_px import POLYS as EMP

def c(pts):
    xs = [P(*p)[0] for p in pts]; ys = [P(*p)[1] for p in pts]
    return [round(sum(xs) / len(xs), 1), round(sum(ys) / len(ys), 1)]

CASERNE_ENCEINTE = depx(EMP['caserne']); BANDE_ENCEINTE = depx(EMP['bande'])
RENOVE_P = depx(EMP['renove']); ENCLOS = depx(EMP['enclos'])
CELL_A = depx(EMP['cellA']); CELL_B = depx(EMP['cellB']); CHANTIER_EST = depx(EMP['est'])

zones = {
    'caserne': aire(CASERNE_ENCEINTE) + aire(BANDE_ENCEINTE),
    'renove': aire(RENOVE_P) + aire(ENCLOS),
    'cellules': aire(CELL_A) + aire(CELL_B), 'est': aire(CHANTIER_EST), 'admin': aire(ADMIN)
}
ha = [0,
      (zones['caserne'] + zones['renove']) / 1e4,
      (zones['caserne'] + zones['renove']) / 1e4,
      (zones['caserne'] + zones['renove'] + zones['cellules'] + zones['est'] + zones['admin']) / 1e4]

out = {
    'lon0': LON0, 'lat0': LAT0, 'x0': X0, 'y0': Y0, 'z': Z, 'mpu': MPU,
    'bat': ''.join(bat), 'rases': ''.join(rases), 'renove': chemin(RENOVE_P),
    'murs': ''.join(murs), 'routes': ''.join(routes), 'grandes': ''.join(grandes),
    'bois': ''.join(bois), 'eau': ''.join(eau), 'prison': ''.join(prison),
    'caserneEnceinte': chemin(CASERNE_ENCEINTE), 'caserneBat': ''.join(chemin(r) for r in CASERNE_BAT),
    'casernePiste': stade(*CASERNE_PISTE), 'bandeBat': ''.join(chemin(r) for r in BANDE_BAT),
    'bandeEnceinte': chemin(BANDE_ENCEINTE),
    'enclos': chemin(ENCLOS), 'cellules': chemin(CELL_A) + chemin(CELL_B), 'est': chemin(CHANTIER_EST), 'admin': chemin(ADMIN),
    'c': {'caserne': c(CASERNE_ENCEINTE), 'renove': c(RENOVE_P),
          'cellules': c(CELL_A + CELL_B), 'est': c(CHANTIER_EST), 'admin': c(ADMIN), 'bande': c(BANDE_ENCEINTE)},
    'ha': [round(v, 2) for v in ha],
    'aires': {k: round(v) for k, v in zones.items()},
}
print({k: round(v / 1e4, 2) for k, v in zones.items()})
KEEP = ['lon0', 'lat0', 'x0', 'y0', 'z', 'mpu', 'renove', 'enclos', 'caserneEnceinte', 'bandeEnceinte', 'cellules', 'est', 'admin', 'c']
json.dump({k: out[k] for k in KEEP}, open(sys.argv[2], 'w'))
print({k: (len(v) if isinstance(v, str) else v) for k, v in out.items()})
