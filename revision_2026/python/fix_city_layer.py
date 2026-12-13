"""Correct the misplaced Shadegan town polygon in the rasterized city layer (manuscript Sect. 3.2).

In the digitized city layer (shapefile `shahrha`), record 1 is meant to be Shadegan town, but its polygon lies
about 7.8 km north-east of the town (around 48.720 E, 30.701 N) and contains no built-up land in ESA WorldCover.
The polygons of Bandar Mahshahr and Sarbandar coincide with built-up land and are kept.

This script replaces the cells of record 1 with the contiguous (4-connected) cluster of cells whose WorldCover
built-up fraction (class 50) is at least 0.5 and which contains the town centre (48.664 E, 30.651 N; 8.3 km2).
The uncorrected raster is kept as `shahrha_original`.

Run after prepare_inputs.py and before strategy.py.
Input : layers_raster.npz, layers.pkl, and the WorldCover built-up fraction either as band `frac_wc50` of
        domain.npy (export of gee/02_wetland_domain_inputs.js) or as wc50.npy (same band saved separately).
Output: layers_raster.npz with `shahrha` corrected and `shahrha_original` added.
"""
import os, pickle
import numpy as np
from matplotlib.path import Path
from scipy import ndimage

WD = os.environ.get('SHADEGAN_WORKDIR', 'work/')
ORIGIN_LON, ORIGIN_LAT, RES = 48.284446521424286, 31.573536448590882, 0.002245788210298804
TOWN_LON, TOWN_LAT = 48.664, 30.651
RECORD = 1

rast = dict(np.load(WD + 'layers_raster.npz'))
if 'shahrha_original' in rast:
    raise SystemExit('layers_raster.npz already corrected (shahrha_original present); nothing done.')
city = rast['shahrha']; NR, NC = city.shape

bands = open(WD + 'domain_bands.txt').read().split('\n') if os.path.exists(WD + 'domain_bands.txt') else []
if 'frac_wc50' in bands:
    wc50 = np.load(WD + 'domain.npy')[..., bands.index('frac_wc50')]
else:
    wc50 = np.load(WD + 'wc50.npy')

# cells of the misplaced polygon (cell centres inside the polygon; even-odd rule as in prepare_inputs.py)
parts = pickle.load(open(WD + 'layers.pkl', 'rb'))['shahrha'][0][RECORD]
lon = ORIGIN_LON + (np.arange(NC) + 0.5) * RES; lat = ORIGIN_LAT - (np.arange(NR) + 0.5) * RES
LON, LAT = np.meshgrid(lon, lat); centres = np.column_stack([LON.ravel(), LAT.ravel()])
wrong = np.zeros(NR * NC, bool)
for p in parts:
    wrong ^= Path(p).contains_points(centres)
wrong = wrong.reshape(NR, NC)

# built-up cluster that contains the town centre
lab, _ = ndimage.label(np.nan_to_num(wc50) >= 0.5)          # 4-connected
r, c = int((ORIGIN_LAT - TOWN_LAT) / RES), int((TOWN_LON - ORIGIN_LON) / RES)
if lab[r, c] == 0:
    raise SystemExit('town centre is not on a built-up cell; check the WorldCover input')
town = lab == lab[r, c]

pa = (RES * 111.32) ** 2 * np.cos(np.deg2rad(lat))[:, None] * np.ones(NC)
print(f'removed {wrong.sum()} cells ({pa[wrong].sum():.1f} km2); added {town.sum()} cells ({pa[town].sum():.1f} km2)')
rast['shahrha_original'] = city
rast['shahrha'] = (city & ~wrong) | town
np.savez_compressed(WD + 'layers_raster.npz', **rast)
