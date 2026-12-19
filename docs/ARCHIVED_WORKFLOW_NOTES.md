# Notes on the archived workflow

These notes document how the archived 2025 workflow in [`archive_2025_submission/`](../archive_2025_submission) relates to the revised analysis in [`revision_2026/`](../revision_2026).

The revision recovered and reran the archived Earth Engine code ([`archive_2025_submission/Codes_project_Shadegan_archived_2025.ipynb`](../archive_2025_submission)). The audit established that:

- The land-cover classifier used the official ESA WorldCover codes (80 water, 90 herbaceous wetland, 40 cropland, 50 built-up). The wrong codes (10, 70 and 100) occur only in the **priority rules**. Correcting them changes 2.0% of cells.
- The NDVI/NDWI clause of the priority rules was written in the inverted direction. Writing it as intended raises the High class from 45% to 86% of the study area.
- The NDVI-trend transformation is recoverable: inverted min–max scaling over the study area (`revision_2026/results/normalization_minmax.csv`). The High clause corresponds to a raw slope below 3.4 × 10⁻⁴ yr⁻¹.
- **Only a Random Forest** was used for land cover. The statement in the earlier README and manuscript that RF and SVM were compared was an error.
- The strategy class "General Restoration" had no training samples. The reported 98.1% accuracy (Kappa 0.971) measures agreement with rule-derived labels and is not evidence of ecological accuracy. The revised analysis therefore maps the rules directly and does not use a classifier.
