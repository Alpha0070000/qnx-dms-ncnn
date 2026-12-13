# Frozen eye-patch results

Positive = closed. Image-level metrics on class-capped subject-disjoint samples; not blink-event metrics.

| Dataset | Model | N | TP / FP / FN / TN | Precision | Recall | Balanced accuracy | F1 |
|---|---|---:|---|---:|---:|---:|---:|
| MRL | selected | 3181 | 1055 / 351 / 426 / 1349 | 75.04% | 71.24% | 75.29% | 73.09% |
| MRL | hog_reference | 3181 | 1043 / 458 / 438 / 1242 | 69.49% | 70.43% | 71.74% | 69.95% |
| RTBENE | selected | 1539 | 390 / 145 / 249 / 755 | 72.90% | 61.03% | 72.46% | 66.44% |
| RTBENE | hog_reference | 1539 | 500 / 294 / 139 / 606 | 62.97% | 78.25% | 72.79% | 69.78% |
| RTBENE | intel_reference | 1539 | 302 / 46 / 337 / 854 | 86.78% | 47.26% | 71.08% | 61.20% |

Intel MRL holdout is excluded because of MRL pretraining. Pixel reference equals selected; it is not a distinct improvement.

| Official MRL subgroup | Model | Open / closed | Precision | Recall | Specificity | Balanced accuracy |
|---|---|---:|---:|---:|---:|---:|
| MRL/glasses=0 | selected | 1204 / 1094 | 80.32% | 73.13% | 83.72% | 78.42% |
| MRL/glasses=0 | hog_reference | 1204 / 1094 | 70.72% | 70.20% | 73.59% | 71.89% |
| MRL/glasses=1 | selected | 496 / 387 | 62.20% | 65.89% | 68.75% | 67.32% |
| MRL/glasses=1 | hog_reference | 496 / 387 | 66.27% | 71.06% | 71.77% | 71.42% |
| MRL/light=0 | selected | 890 / 785 | 72.53% | 71.97% | 75.96% | 73.96% |
| MRL/light=0 | hog_reference | 890 / 785 | 72.49% | 79.24% | 73.48% | 76.36% |
| MRL/light=1 | selected | 810 / 696 | 78.15% | 70.40% | 83.09% | 76.74% |
| MRL/light=1 | hog_reference | 810 / 696 | 65.47% | 60.49% | 72.59% | 66.54% |

MRL light tags combine lighting conditions and image quality; they are not calibrated illuminance or daytime labels.

| RT-BENE held-out subject | Selected BA / recall | HOG BA / recall | Intel BA / recall |
|---|---:|---:|---:|
| RTBENE/subject=8 | 54.00% / 18.00% | 64.50% / 57.00% | 58.50% / 17.00% |
| RTBENE/subject=9 | 84.17% / 93.33% | 64.11% / 62.22% | 55.67% / 13.33% |
| RTBENE/subject=10 | 83.00% / 73.00% | 75.50% / 88.00% | 78.00% / 57.00% |
| RTBENE/subject=11 | 74.50% / 57.00% | 85.00% / 88.00% | 76.50% / 53.00% |
| RTBENE/subject=12 | 76.46% / 73.91% | 86.48% / 86.96% | 71.41% / 47.83% |
| RTBENE/subject=13 | 75.00% / 51.00% | 67.00% / 64.00% | 71.00% / 45.00% |
| RTBENE/subject=14 | 79.50% / 82.00% | 81.00% / 92.00% | 92.00% / 85.00% |
| RTBENE/subject=15 | 73.60% / 86.21% | 62.28% / 96.55% | 81.78% / 96.55% |
| RTBENE/subject=16 | 74.26% / 59.52% | 76.17% / 83.33% | 49.50% / 0.00% |

All configurations were selected on calibration subjects only. No test-time cutoff, feature, preprocessing or weight changes.
