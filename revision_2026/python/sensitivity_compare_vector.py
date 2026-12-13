"""Cross-tabulate the vector habitat-sensitivity map digitized from the 2011 Shadegan integrated management plan
(Appendix 2; georeferenced and digitized by the first author in QGIS, Dec 2026) with the revised priority screen,
the S1 strategy layer and the archived three-level buffer proxy (reviewer 3, comment 5).

Input : sensitivity_2011_clean.gpkg (EPSG:32639; field `level`: 1 low, 2 moderate, 3 high, 4 very high)
        domain_outputs.npz, strategy_maps.npz, layers_raster.npz (from prepare_inputs.py, domain_screen.py, strategy.py)
Output: results/sensitivity_grid_vector.npy (0 unmapped, 1 very high, 2 high, 3 medium, 4 low; coding of sensitivity_map.py)
        results/results_sensitivity_map_comparison_vector.json
Each 250-m cell is sampled at 5 x 5 points and takes the most frequent class (cells with no point inside a polygon
are unmapped), which mirrors the pixel-count rule of sensitivity_map.py.
"""
import json, os, sqlite3, struct, sys
import numpy as np
from matplotlib.path import Path
from scipy import ndimage
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shpread import utm_inverse

R = os.environ.get('SHADEGAN_WORKDIR', 'work/')
GPKG = sys.argv[1] if len(sys.argv) > 1 else R + 'sensitivity_2011_clean.gpkg'
ORIGIN_LON, ORIGIN_LAT, RES = 48.284446521424286, 31.573536448590882, 0.002245788210298804
SUB = 5


def read_gpkg_polygons(path):
    con = sqlite3.connect(path)
    table, = con.execute("select table_name from gpkg_contents where data_type='features'").fetchone()
    gcol, = con.execute("select column_name from gpkg_geometry_columns where table_name=?", (table,)).fetchone()
    out = []
    for blob, level in con.execute(f'select "{gcol}", level from "{table}"'):
        flags = blob[3]; env = (flags >> 1) & 7
        off = 8 + {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[env]
        out.append((int(level), parse_wkb(blob[off:])))
    return out


def parse_wkb(b):
    pos = 0
    def u(fmt, n):
        nonlocal pos; v = struct.unpack(fmt, b[pos:pos + n]); pos += n; return v
    def geom():
        nonlocal pos
        bo = b[pos]; pos += 1; e = '<' if bo == 1 else '>'
        t, = u(e + 'I', 4); base = t % 1000; dim = 3 if (t // 1000) in (1, 2) or t & 0x80000000 else 2
        if t & 0x80000000: base = t & 0xFF
        if base == 3:
            nr, = u(e + 'I', 4); rings = []
            for _ in range(nr):
                n, = u(e + 'I', 4); xy = np.array(u(e + 'd' * n * dim, 8 * n * dim)).reshape(n, dim)[:, :2]; rings.append(xy)
            return [rings]
        if base == 6:
            n, = u(e + 'I', 4); polys = []
            for _ in range(n): polys += geom()
            return polys
        raise ValueError('geometry type %d' % t)
    return geom()


o = np.load(R + 'domain_outputs.npz'); dom = o['dom'].astype(bool); base = o['base']; pH = o['prob'][0]
S1 = np.load(R + 'strategy_maps.npz')['S1']
L = np.load(R + 'layers_raster.npz'); prot = L['hefazatshode'].astype(bool)
nr, nc = dom.shape

# ---- rasterize: 5 x 5 sample points per cell, majority class ----
fr = (np.arange(SUB) + 0.5) / SUB
lon_s = ORIGIN_LON + (np.arange(nc)[:, None] + fr[None, :]).ravel() * RES
lat_s = ORIGIN_LAT - (np.arange(nr)[:, None] + fr[None, :]).ravel() * RES
LON, LAT = np.meshgrid(lon_s, lat_s); pts = np.column_stack([LON.ravel(), LAT.ravel()])
cls_s = np.zeros(len(pts), np.uint8)
feats = read_gpkg_polygons(GPKG)
for level, polys in feats:
    code = 5 - level                                   # 4 very high -> 1 ... 1 low -> 4
    for rings in polys:
        ll = [np.column_stack(utm_inverse(xy[:, 0], xy[:, 1], 39)) for xy in rings]
        x0, y0 = ll[0].min(0); x1, y1 = ll[0].max(0)            # outer-ring bounding box
        sel = np.where((pts[:, 0] >= x0) & (pts[:, 0] <= x1) & (pts[:, 1] >= y0) & (pts[:, 1] <= y1))[0]
        inside = np.zeros(len(sel), bool)
        for q in ll:                                           # even-odd rule handles holes
            inside ^= Path(q).contains_points(pts[sel])
        cls_s[sel[inside]] = code
cls_s = cls_s.reshape(nr, SUB, nc, SUB).transpose(0, 2, 1, 3).reshape(nr, nc, SUB * SUB)
cnt = np.stack([(cls_s == k).sum(-1) for k in range(5)])
S = np.argmax(cnt[1:], 0) + 1; S[cnt[1:].sum(0) == 0] = 0
os.makedirs(R + 'results', exist_ok=True); np.save(R + 'results/sensitivity_grid_vector.npy', S)

lat_c = ORIGIN_LAT - (np.arange(nr) + 0.5) * RES
a = (RES * 111.32) ** 2 * np.cos(np.deg2rad(lat_c))[:, None] * np.ones((1, nc))
area = lambda m: float(a[m].sum())
iou = lambda p, q: (p & q).sum() / (p | q).sum()
names = {1: 'Very high', 2: 'High', 3: 'Medium', 4: 'Low', 0: 'Outside map'}
lab = {1: 'WM', 2: 'RV', 3: 'PC', 4: 'CS', 5: 'MO'}
vhh = (S == 1) | (S == 2)
out = {'n_polygons': len(feats),
       'sens_area_km2_grid': {names[k]: round(area(S == k), 1) for k in [1, 2, 3, 4]},
       'sens_total_km2_grid': round(area(S > 0), 1),
       'domain_in_sens_pct': round(area(dom & (S > 0)) / area(dom) * 100, 1),
       'IoU_sens_protected': round(float(iou(S > 0, prot)), 2)}
out['priority_by_sensitivity'] = {}
for k in [1, 2, 3, 4, 0]:
    m = dom & (S == k); t = area(m)
    out['priority_by_sensitivity'][names[k]] = {'domain_km2': round(t, 1),
        **{p: round(area(m & (base == v)) / t * 100, 1) for v, p in [(1, 'High%'), (2, 'Medium%'), (3, 'Low%')]},
        'robustHigh_km2': round(area(m & (pH >= 0.8)), 1)}
out['S1_strategy_km2_by_sensitivity'] = {names[k]: {lab[v]: round(area(dom & (S == k) & (S1 == v)), 1) for v in lab} for k in [1, 2, 3, 4, 0]}
for v in [1, 3, 4, 5]:
    mm = dom & (S1 == v); out[f'{lab[v]}_in_VH_or_H_pct'] = round(area(mm & vhh) / area(mm) * 100, 1)
out['robustHigh_in_VH_or_H_pct'] = round(area(dom & (pH >= 0.8) & vhh) / area(dom & (pH >= 0.8)) * 100, 1)

# ---- archived three-level buffer proxy (reconstructed from the archived strategy script) vs official map ----
S0 = np.load(R + 'stack.npy'); aoi = ~np.isnan(S0[..., 0])
samp = (RES * 111.32, RES * 111.32 * np.cos(np.deg2rad(30.8)))
dist = lambda m: ndimage.distance_transform_edt(~m, sampling=samp)
fresh = L['abeshirin'] | L['karoonriver'] | L['otherrivers']
p_high = (dist(prot) <= 0.5) | (dist(fresh) <= 1.0)
p_med = (L['jazromad'] | (dist(L['labeabeshur2']) <= 0.5)) & ~p_high
proxy = np.where(p_high, 3, np.where(p_med, 2, 1))
off3 = np.where(vhh, 3, np.where(S == 3, 2, np.where(S == 4, 1, 0)))
m = aoi & (S > 0)
out['archived_proxy_vs_official_sensitivity'] = {
    'mapped_area_in_study_area_km2': round(area(m), 1),
    'agreement_pct_of_mapped_area': round(100 * area(m & (proxy == off3)) / area(m), 1),
    'official_VH_or_H_km2': round(area(m & (off3 == 3)), 1), 'of_which_proxy_high_km2': round(area(m & (off3 == 3) & (proxy == 3)), 1),
    'official_M_or_L_km2': round(area(m & (off3 < 3)), 1), 'of_which_proxy_high_km2_': round(area(m & (off3 < 3) & (proxy == 3)), 1),
    'proxy_high_outside_official_map_km2': round(area(aoi & (S == 0) & (proxy == 3)), 1),
    'crosstab_km2_rows_VH_H_M_L_cols_proxy_low_med_high': [[round(area(aoi & (S == k) & (proxy == j)), 1) for j in (1, 2, 3)] for k in (1, 2, 3, 4)]}
json.dump(out, open(R + 'results/results_sensitivity_map_comparison_vector.json', 'w'), indent=1)
print(json.dumps(out, indent=1))
