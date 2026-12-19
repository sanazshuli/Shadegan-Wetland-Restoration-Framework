# Shadegan Wetland Restoration Framework

**Audit, rebuild and test of a satellite-based restoration screen for Shadegan Wetland, Iran**

This repository accompanies the manuscript *"Auditing and rebuilding a satellite-based restoration screen for Shadegan Wetland, Iran: reproducibility, uncertainty and conditional management scenarios"* (Shuli & Sharghi, under review at *Wetlands* after revision, manuscript WELA-D-26-00390).

It contains two parts:

| Folder | Content |
|---|---|
| [`revision_2026/`](revision_2026) | **Current analysis.** Earth Engine scripts, Python code, result tables and figures of the revised manuscript (November–December 2026). |
| [`archive_2025_submission/`](archive_2025_submission) and the files in the repository root (`scripts/`, `notebooks/`, `data/`, `*.png`) | **Archived workflow** of the original submission (2025). Kept unchanged so that the audit can be checked. See the corrections listed below before using any of it. |

## Corrections to the archived workflow

The revision recovered and reran the archived Earth Engine code ([`archive_2025_submission/Codes_project_Shadegan_archived_2025.ipynb`](archive_2025_submission)). The audit established that:

- The land-cover classifier used the official ESA WorldCover codes (80 water, 90 herbaceous wetland, 40 cropland, 50 built-up). The wrong codes (10, 70 and 100) occur only in the **priority rules**. Correcting them changes 2.0% of cells.
- The NDVI/NDWI clause of the priority rules was written in the inverted direction. Writing it as intended raises the High class from 45% to 86% of the study area.
- The NDVI-trend transformation is recoverable: inverted min–max scaling over the study area (`revision_2026/results/normalization_minmax.csv`). The High clause corresponds to a raw slope below 3.4 × 10⁻⁴ yr⁻¹.
- **Only a Random Forest** was used for land cover. The statement in the earlier README and manuscript that RF and SVM were compared was an error.
- The strategy class "General Restoration" had no training samples. The reported 98.1% accuracy (Kappa 0.971) measures agreement with rule-derived labels and is not evidence of ecological accuracy. The revised analysis therefore maps the rules directly and does not use a classifier.

## Revised workflow (`revision_2026/`)

```text
revision_2026/
├── gee/                                   Google Earth Engine Code Editor scripts (JavaScript)
│   ├── 01_rerun_archived_versions_V0_V2.js     rerun of the archived screen: V0 archived, V1 WorldCover fixed, V2 direction fixed
│   ├── 02_wetland_domain_inputs.js             WorldCover/JRC fractions and annual July NDVI, NDWI, SR_B2 (2015–2024)
│   └── 03_holdout_2025_2026_and_ERA5.js         hold-out years 2025–2026, scene counts, ERA5-Land precipitation
├── python/
│   ├── prepare_inputs.py      exports and shapefiles -> arrays on the 250-m grid; sugarcane drainage-source proxy
│   ├── analyse_versions.py    reproduction test against the archived exports; effect of each correction
│   ├── trends.py              Theil–Sen slopes, bootstrap and leave-one-year-out ranges (no p-values)
│   ├── domain_screen.py       wetland domain, revised screen, Monte Carlo threshold analysis (500 draws), scale
│   ├── holdout.py             persistence of the screen in 2025 and 2026
│   ├── fix_city_layer.py      replaces the misplaced Shadegan town polygon by the town's WorldCover built-up cluster
│   ├── strategy.py            decision-tree strategy layer and scenarios S1–S4
│   ├── strategy_uncertainty.py  the 500 threshold draws of domain_screen.py carried through the S1 decision tree
│   ├── sensitivity_compare_vector.py   cross-tabulation of the habitat-sensitivity map (vector, digitized in QGIS)
│   │                          with the screen, the strategy layer and the archived buffer proxy
│   ├── sensitivity_map.py     earlier colour-threshold digitization of the same map (superseded; kept for the record)
│   ├── figures.py             journal figures (PDF, 600-dpi TIFF, PNG)
│   └── shpread.py, tiffread.py, tiffread2.py   readers and projections (no GDAL needed)
├── results/                   all numbers reported in the manuscript (CSV / JSON)
├── figures/                   manuscript figures (PDF and PNG)
└── data/Shadegan_AOI_from_export.geojson   study-area polygon (250-m grid footprint)
```

### Run order

1. In the [Earth Engine Code Editor](https://code.earthengine.google.com), run the three scripts in `gee/` and start the export tasks. Exports go to the Google Drive folder `Shadegan_revision_2026`.
2. Put the exported GeoTIFFs in a working folder, for example `work/`. Put the management-plan shapefiles in `work/shapefiles/` and the five archived exports in `work/archived_exports/`.
3. Run:

```bash
pip install -r requirements.txt
export SHADEGAN_WORKDIR=work/
python revision_2026/python/prepare_inputs.py
python revision_2026/python/analyse_versions.py
python revision_2026/python/trends.py
python revision_2026/python/domain_screen.py
python revision_2026/python/holdout.py
python revision_2026/python/fix_city_layer.py
python revision_2026/python/strategy.py
python revision_2026/python/strategy_uncertainty.py
python revision_2026/python/fill_sensitivity_gaps.py work/sensitivity_2011_clean.gpkg work/sensitivity_2011_filled.gpkg
python revision_2026/python/sensitivity_compare_vector.py work/sensitivity_2011_filled.gpkg
python revision_2026/python/figures.py
```

`results/` is written into the working folder. Running the scripts on the exports used for the manuscript reproduces the files in `revision_2026/results/`. The strategy and sensitivity-map results (`results_strategy_scenarios.json`, `results_sensitivity_map_comparison_vector.json`) and `figures/Fig_strategy_scenarios.*` come from a complete rerun of `prepare_inputs.py`, `fix_city_layer.py`, `strategy.py` and `sensitivity_compare_vector.py` on 13 December 2026, and all strategy numbers in the manuscript are taken from that run. On 14 December 2026 the 138 interior gaps left by text and symbols in the digitized sensitivity map (each < 0.41 km², 6.7 km² in total) were filled with `fill_sensitivity_gaps.py`; `sensitivity_compare_vector.py` and Fig. A1 were rerun on the filled layer, which changed 2 cells of the wetland domain and none of the reported percentages.

The habitat-sensitivity map (Appendix 2 of the plan) was georeferenced and digitized by the first author in QGIS 3.44: first-order polynomial on four intersections of the map's 50-km UTM grid; classes extracted from the legend colours; line and label pixels assigned to the nearest class; legend swatches removed and slivers < 0.2 km² merged (29 polygons, 4,996 km²). An independent check at five sharp features gave a root mean square error of 211 m (range 110–309 m). `sensitivity_map.py` and `results_sensitivity_map_comparison.json` document an earlier colour-threshold digitization that is no longer used in the manuscript.

### Software

Python ≥ 3.10 with `numpy`, `scipy`, `pandas`, `matplotlib`, `tifffile` (with `imagecodecs`), `scikit-image` and `pillow` (see `requirements.txt`). The analysis was run with Python 3.13, numpy 2, scipy 1.18 and matplotlib 3.10. No GIS library is required. A Google Earth Engine account is needed only for step 1.

## Data availability

| Data | Availability |
|---|---|
| Landsat 8/9 C2 L2, JRC Global Surface Water v1.4, ESA WorldCover v100, ERA5-Land monthly aggregates, SRTM | Public, through Google Earth Engine; accessed by the scripts in `gee/` |
| Result tables and figures | This repository (`revision_2026/results`, `revision_2026/figures`) |
| Study-area polygon | This repository (`revision_2026/data`) |
| Planning layers digitized from the 2011 Shadegan Wetland integrated management plan (sub-basin, protected area, hydrological zones, rivers, railways, cities, counties) and the digitized habitat-sensitivity map | Not redistributed (source restrictions). Available from the corresponding author on reasonable request, with permission of the Khuzestan Department of Environment. The scripts document exactly how they were used. |
| Archived priority exports (five GeoTIFFs, 2025) | Available from the corresponding author |

### Metadata of the non-public planning layers

Shapefiles supplied with the 2011 integrated management plan project (Department of Environment, Conservation of Iranian Wetlands Project, UNDP/GEF) and used in `prepare_inputs.py`. Coordinate systems were read from the `.prj` files; layers without a `.prj` have geographic WGS 84 coordinates.

| File | Content | Geometry | Features | Coordinate system |
|---|---|---|---|---|
| `hozejarahi` | Shadegan hydrological sub-basin (study area) | polygon | 1 | Lambert Conformal Conic (Iran) |
| `hefazatshode` | Protected area | polygon | 2 | UTM zone 39N |
| `abeshirin` | Freshwater zone of the plan | polygon | 1 | WGS 84 (no .prj) |
| `labeabeshur` | Brackish zone of the plan | polygon | 1 | WGS 84 (no .prj) |
| `mahshrbound` | Labelled "Mahshahr boundary"; geometrically identical to `labeabeshur` | polygon | 1 | WGS 84 (no .prj) |
| `jazromad` | Intertidal zone of the plan | polygon | 1 | WGS 84 (no .prj) |
| `labeabeshur2` | National layer of brackish wetlands (34 sites; only Shadegan intersects the study area) | polygon | 34 | WGS 84 |
| `darya` | Sea | polygon | 1 | WGS 84 (no .prj) |
| `karoonriver` | Karun River | line | 5 | WGS 84 |
| `otherrivers` | Other rivers and channels, including the Jarrahi | line | 110 | WGS 84 |
| `railways` | Railways | line | 56 | WGS 84 |
| `shahrha` | City outlines (record 1, Shadegan town, is misplaced; see `fix_city_layer.py`) | polygon | 8 | WGS 84 (no .prj) |
| `shahrestanbnd` | Counties (Bandar Mahshahr, Shadegan, Abadan) | polygon | 3 | Lambert Conformal Conic (Iran) |
| `abadanbnd`, `shadegnbnd` | County boundaries of Abadan and Shadegan | polygon | 1 each | Lambert Conformal Conic (Iran) |
| `sensitivity_2011_clean.gpkg` | Habitat-sensitivity map (plan Appendix 2), digitized by the first author; field `level` 1 low – 4 very high | polygon | 29 | UTM zone 39N |
| `sensitivity_2011_filled.gpkg` | The same map after `fill_sensitivity_gaps.py` (text and symbol gaps filled) | polygon | 29 | UTM zone 39N |
| `shapefiles/iran/Iran.shp`, `shapefiles/iran/Sotan_iran.shp` | National and provincial boundaries of Iran (WGS 84), supplied by the first author; used only for the location inset of Fig. 1 | polygon | 1 / 56 | WGS 84 |

Contact: Sanaz Shuli — sanazshuli@gmail.com

## License

The code (Earth Engine and Python scripts) is released under the [MIT License](LICENSE), so it can be rerun, checked and reused freely. The license covers the code, result tables and figures in this repository only. The planning layers of the 2011 Shadegan Wetland integrated management plan and the digitized habitat-sensitivity map belong to the Department of Environment and are not part of this repository (see *Data availability* above); public satellite data remain under the terms of their providers.

## Citation

See [`CITATION.cff`](CITATION.cff). Please cite the article once it is published.
