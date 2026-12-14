"""Fill empty interior gaps in the digitized habitat-sensitivity map.

The digitized 2011 sensitivity map (sensitivity_2011_clean.gpkg) contains interior
rings that are not covered by any other polygon. They come from text, symbols and
line work on the scanned map, not from map classes. All of them are smaller than
0.41 km2. An interior ring that encloses another polygon of the layer (a nested
zone) is kept; every other interior ring is removed, so the gap takes the class
of the polygon around it.

Usage: python fill_sensitivity_gaps.py [in.gpkg] [out.gpkg]
Needs only numpy, matplotlib and the Python standard library.
"""
import shutil
import sqlite3
import struct
import sys

import numpy as np
from matplotlib.path import Path

SRC = sys.argv[1] if len(sys.argv) > 1 else 'sensitivity_2011_clean.gpkg'
DST = sys.argv[2] if len(sys.argv) > 2 else 'sensitivity_2011_filled.gpkg'


def parse_polygon(wkb):
    e = '<' if wkb[0] == 1 else '>'
    t, = struct.unpack(e + 'I', wkb[1:5])
    if t != 3:
        raise ValueError('expected Polygon, got type %d' % t)
    pos = 5
    nr, = struct.unpack(e + 'I', wkb[pos:pos + 4]); pos += 4
    rings = []
    for _ in range(nr):
        n, = struct.unpack(e + 'I', wkb[pos:pos + 4]); pos += 4
        xy = np.array(struct.unpack(e + 'd' * 2 * n, wkb[pos:pos + 16 * n])).reshape(n, 2); pos += 16 * n
        rings.append(xy)
    return rings


def polygon_wkb(rings):
    out = [struct.pack('<BII', 1, 3, len(rings))]
    for xy in rings:
        out.append(struct.pack('<I', len(xy)))
        out.append(struct.pack('<%dd' % (2 * len(xy)), *xy.ravel()))
    return b''.join(out)


def ring_area(xy):
    x, y = xy[:, 0], xy[:, 1]
    return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def envelope_len(flags):
    return {0: 0, 1: 32, 2: 48, 3: 48, 4: 64}[(flags >> 1) & 7]


shutil.copyfile(SRC, DST)
con = sqlite3.connect(DST)
# Functions used by the GeoPackage R-tree triggers (normally provided by GDAL/SpatiaLite).
# The exterior rings are not changed, so the stored envelopes stay valid.
def _env(blob, i):
    flags = blob[3]
    if envelope_len(flags) == 0:
        return None
    return struct.unpack(('<' if flags & 1 else '>') + 'd', blob[8 + 8 * i:16 + 8 * i])[0]
con.create_function('ST_MinX', 1, lambda b: _env(b, 0))
con.create_function('ST_MaxX', 1, lambda b: _env(b, 1))
con.create_function('ST_MinY', 1, lambda b: _env(b, 2))
con.create_function('ST_MaxY', 1, lambda b: _env(b, 3))
con.create_function('ST_IsEmpty', 1, lambda b: 0)

table, = con.execute("select table_name from gpkg_contents where data_type='features'").fetchone()
gcol, = con.execute("select column_name from gpkg_geometry_columns where table_name=?", (table,)).fetchone()
rows = con.execute(f'select fid, "{gcol}" from "{table}"').fetchall()
old_area = dict(con.execute(f'select fid, area_km2 from "{table}"').fetchall())

feats = {}
for fid, blob in rows:
    off = 8 + envelope_len(blob[3])
    feats[fid] = (blob[:off], parse_polygon(blob[off:]))

paths = {fid: (Path(r[0]), [Path(h) for h in r[1:]]) for fid, (_, r) in feats.items()}


def covered_by_other(pt, fid):
    for f2, (outer, holes) in paths.items():
        if f2 != fid and outer.contains_point(pt) and not any(h.contains_point(pt) for h in holes):
            return True
    return False


n_removed, a_removed, n_kept = 0, 0.0, 0
for fid, (header, rings) in feats.items():
    keep = [rings[0]]
    for h in rings[1:]:
        # a point safely inside the hole: centroid of the ring, checked against the hole itself
        pt = h.mean(axis=0)
        if not Path(h).contains_point(pt):
            pt = h[0] + (h[len(h) // 2] - h[0]) * 0.5
        if covered_by_other(pt, fid):
            keep.append(h); n_kept += 1
        else:
            n_removed += 1; a_removed += ring_area(h)
    if len(keep) != len(rings):
        # keep the area convention of the original attribute (computed in QGIS) and add the filled gaps
        filled = sum(ring_area(h) for h in rings[1:]) - sum(ring_area(h) for h in keep[1:])
        area_km2 = old_area[fid] + filled / 1e6
        con.execute(f'update "{table}" set "{gcol}"=?, area_km2=? where fid=?',
                    (header + polygon_wkb(keep), area_km2, fid))
con.commit()
con.close()
print(f'removed {n_removed} empty gaps ({a_removed / 1e6:.2f} km2); kept {n_kept} rings that enclose other zones')
print('written', DST)
