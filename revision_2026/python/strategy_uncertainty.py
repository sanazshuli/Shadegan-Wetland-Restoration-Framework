"""Propagate the threshold uncertainty of the revised screen into the S1 strategy layer (reviewer 1, sixth point).

The same 500 threshold draws as domain_screen.py (seed 42, same ranges) are used. For each draw the screen is
recomputed and the S1 decision tree of strategy.py is applied with its stressor distances unchanged. Reported:
95% intervals of the area of each strategy class, the share of domain cells that keep one class in at least
80% / 95% of draws, and the agreement of the modal strategy class with S1.
Run after strategy.py. Output: results/results_strategy_uncertainty.json, strategy_uncertainty.npz
"""
import os, json
import numpy as np
from scipy import ndimage

WD = os.environ.get('SHADEGAN_WORKDIR', 'work/')
D = np.load(WD + 'domain.npy'); dn = open(WD + 'domain_bands.txt').read().split('\n'); b = {k: D[..., i] for i, k in enumerate(dn)}
O = np.load(WD + 'domain_outputs.npz'); dom = O['dom']; occ, fw, ts, nmed = O['occ'], O['f_water'], O['ts'], O['ndvi_med']
L = np.load(WD + 'layers_raster.npz'); sugar = np.load(WD + 'sugarcane_candidate.npy')
H, W = dom.shape; y0, dx = 31.573536448590882, 0.002245788210298804
lat = y0 - (np.arange(H) + .5) * dx; pa = (dx * 111.32) ** 2 * np.cos(np.deg2rad(lat))[:, None] * np.ones(W)
samp = (dx * 111.32, dx * 111.32 * np.cos(np.deg2rad(30.8)))
dist = lambda m: ndimage.distance_transform_edt(~m, sampling=samp)
d_stress = np.minimum(dist(L['shahrha'] | L['railways']), dist(sugar))
prot = L['hefazatshode']
NAMES = {1: 'Water management', 2: 'Re-vegetation', 3: 'Pollution control', 4: 'Conservation', 5: 'Monitoring'}

def s1(p):
    veg = nmed >= p['veg']
    lost = dom & (occ >= p['occ']) & (fw <= p['f_dry'])
    vdec = dom & veg & (ts <= p['slope']) & ~lost
    low = dom & ~(lost | (veg & (ts <= p['slope']))) & ((fw >= p['f_wet']) | (veg & (ts >= 0)))
    s = np.zeros((H, W), np.int8); s[dom] = 5
    s[low & prot] = 4; s[lost] = 1; s[vdec] = 2
    s[dom & ~low & (d_stress <= 3.0)] = 3
    return s

BASE = dict(occ=25, f_dry=0.2, slope=-0.005, veg=0.2, f_wet=0.8)
ref = s1(BASE)
# check against strategy.py
S1_file = np.load(WD + 'strategy_maps.npz')['S1']
assert np.array_equal(ref[dom], S1_file[dom].astype(np.int8)), 'S1 reconstruction differs from strategy.py'

rng = np.random.default_rng(42); N = 500
R = dict(occ=(15, 35), f_dry=(0.1, 0.3), slope=(-0.010, -0.002), veg=(0.15, 0.25), f_wet=(0.7, 0.9))
cnt = np.zeros((5, H, W), np.int16); areas = []
for k in range(N):
    p = {key: rng.uniform(*R[key]) for key in R}
    s = s1(p)
    for c in range(1, 6): cnt[c - 1] += (s == c)
    areas.append([float(pa[s == c].sum()) for c in range(1, 6)])
areas = np.array(areas); prob = cnt / N; pmax = prob.max(0); modal = prob.argmax(0) + 1
area_dom = float(pa[dom].sum())
res = {'draws': N, 'ranges': R,
       'S1_base_km2': {NAMES[c]: round(float(pa[ref == c].sum()), 1) for c in NAMES},
       'area_km2_mean_and_95CI': {NAMES[c]: [round(float(areas[:, c - 1].mean()), 1), round(float(np.percentile(areas[:, c - 1], 2.5)), 1),
                                             round(float(np.percentile(areas[:, c - 1], 97.5)), 1)] for c in NAMES},
       'cells_same_class_ge80pct': round(100 * float((pmax[dom] >= 0.8).mean()), 1),
       'cells_same_class_ge95pct': round(100 * float((pmax[dom] >= 0.95).mean()), 1),
       'modal_equals_S1_pct': round(100 * float((modal[dom] == ref[dom]).mean()), 1),
       'S1_cells_keeping_class_ge80pct_by_class': {NAMES[c]: round(100 * float((prob[c - 1][ref == c] >= 0.8).mean()), 1) for c in NAMES},
       'domain_km2': round(area_dom, 1)}
os.makedirs(WD + 'results', exist_ok=True)
json.dump(res, open(WD + 'results/results_strategy_uncertainty.json', 'w'), indent=1)
np.savez_compressed(WD + 'strategy_uncertainty.npz', prob=prob.astype(np.float32), modal=modal.astype(np.int8))
print(json.dumps(res, indent=1))
