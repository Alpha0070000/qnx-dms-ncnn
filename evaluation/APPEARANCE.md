# Eye appearance study — 2026-12-13

This preregistered follow-up evaluates **supplied eye-patch classification**, not end-to-end blink-event accuracy. It responds to the failed glasses session in the prior [EAR study](RECALL.md) by evaluating image appearance instead of scanning more EAR thresholds. The previous QNX detector, landmark model and Agent are unchanged.

## Data and scope

- [MRL Eye Dataset](https://mrl.cs.vsb.cz/eyedataset.html): infrared eye patches, 37 subjects, official glasses, reflection, lighting-quality and sensor tags. The page supplies data for classifier training/testing; no standalone redistribution license was found. Original data and learned weights stay local. Repository MIT applies to our code, not these assets.
- [RT-BENE](https://zenodo.org/records/3685316): CC BY-NC-SA 4.0, noncommercial benchmark use with attribution to Cortacero, Fischer and Demiris, *RT-BENE: A Dataset and Baselines for Real-Time Blink Estimation in Natural Environments*. The published no-glasses eye crops have natural pose variation without per-image yaw/pitch labels. We cannot claim quantified pose robustness or RGB eyewear validation.
- [Intel Open Model Zoo open-closed-eye-0001](https://github.com/openvinotoolkit/open_model_zoo/tree/master/models/public/open-closed-eye-0001): Apache-2.0, official ONNX artifact; BGR 32x32, (pixel-127)/255, class 0=closed and 1=open per the official gaze demo implementation. Its MRL pretraining means MRL results are **not** independent generalization evidence. It is an external reference, excluded from model selection; clean holdout evaluation uses RT-BENE only.

These new corpora were not used in the earlier Eyeblink8 threshold studies. MRL subjects 1–14 train, 15–20 select; RT-BENE 0–5 train, 6–7 select. New holdout is MRL 21–37 and RT-BENE 8–16. Sampling is deterministic filename-SHA256 order, at most 100 per class per subject; RT-BENE left eye only, uncertain 0.5 labels excluded. Positive class is closed (MRL filename state 0, RT-BENE CSV 1.0). All metrics are on a class-capped patch sample, not a natural driving prevalence.

Preregistration commit: **48c191c**. MRL ships as a single archive including held-out members; only calibration IDs were decoded before freeze. RT-BENE test files were not acquired before freeze. Calibration-only coverage audit retained the original split: validation includes both open and closed glasses samples, good and bad lighting-quality tags. Freeze records code, protocol, model and calibration-cache hashes. New holdout is decoded and evaluated after the freeze commit is pushed; no parameter changes follow test results.

## Calibration-only choices

Compare 12 L2 logistic models: grayscale pixels or HOG (9 orientations, 8x8 cells, 2x2 blocks, L2-Hys), plain/equalized grayscale, C in 0.1/1/10. Resize to 32x32. Fit StandardScaler and classifier only on training subjects; fold scaler into exported linear weights. Class-weight balanced, liblinear, seed 487, max_iter 1000. Probability cutoff 0.5 is fixed. No EAR is used and no final refit on validation occurs.

Select maximum mean validation balanced accuracy across the two datasets; tie by worst supported official group balanced accuracy (both classes >=10), then mean domain closed-eye F2, then enumeration order. Balanced accuracy = (closed recall + open specificity)/2; closed F2=5TP/(5TP+FP+4FN). The best pixel and best HOG candidates are both frozen ablation references. A calibration-only amendment added the HOG reference after the primary selector chose pixels, making the original pixel-only reference redundant. No holdout was accessed for this amendment. CNN is not a candidate because its pretraining includes MRL.

## Reproduce (host Python 3.11, Windows CPU)

```powershell
python -m venv .venv-eye
.venv-eye/Scripts/python -m pip install -r evaluation/requirements-appearance.txt
# Choose a LOCAL directory outside the repository; do not commit source crops or trained weights.
$eyeWork = 'C:/local-eye-study'
# Download the MRL archive from the official link above to $eyeWork/mrl-complete.zip.
# SHA256: 17ff89928005cb6e63a53fe020e419060279ff59e57555cfa49693fc1865fdfc
# Download the official Intel artifact to $eyeWork/open_closed_eye.onnx (protocol records SHA384).
.venv-eye/Scripts/python evaluation/download_appearance.py --work-dir $eyeWork --split calibration
.venv-eye/Scripts/python evaluation/prepare_appearance.py --work-dir $eyeWork --split calibration
.venv-eye/Scripts/python -m unittest discover -s evaluation -p 'test_*.py'
.venv-eye/Scripts/python evaluation/evaluate_appearance.py --work-dir $eyeWork --stage calibration
# Record/commit/push the freeze before acquiring or reading new holdout data.
.venv-eye/Scripts/python evaluation/download_appearance.py --work-dir $eyeWork --split test
.venv-eye/Scripts/python evaluation/prepare_appearance.py --work-dir $eyeWork --split test
.venv-eye/Scripts/python evaluation/evaluate_appearance.py --work-dir $eyeWork --stage test
# Classify one supplied eye crop with LOCAL selected weights:
.venv-eye/Scripts/python agent/eye_appearance.py --image eye.png --model $eyeWork/models/selected.json
```

Published source MD5 values are in appearance_sources.json; the downloader checks each complete RT-BENE file. TLS validation remains enabled. Raw images, raw annotations and trained weights are not redistributed; local retraining is required. Test summaries refuse overwrite. Use a separate checkout/output experiment for a new study, not the already-seen holdout.

## Limits and next gate

Supplied crops bypass the face detector and PFLD localization that failed in the video pipeline. Static closed-eye classification cannot measure short-blink recall, continuous closure duration, real-time warnings, driver fatigue or intervention causality. No new QNX runtime result or speed claim is made. MRL IR eyewear success would still leave RGB eyewear unvalidated. Existing YouTube demo and Devpost materials describe the earlier dated evaluation; this experiment does not silently upgrade those claims.

Researcher’s Night requires on-demand access; the ZJU source requires a signed release; Silesian converted videos require license approval. These were not used and no contact/application was submitted. Only public or synthetic assets were used, with no employer material.


## Reference integration correction before holdout decoding

Initial freeze **fbf5f18** was pushed before RT-BENE holdout acquisition. Calibration-only CNN results were almost inverted: MRL BA 3.21%, RT-BENE BA 37.00%. The model README lists `[open, closed]`, which we initially read as index order; the [official estimator code](https://github.com/openvinotoolkit/open_model_zoo/blob/master/demos/gaze_estimation_demo/cpp/src/eye_state_estimator.cpp) actually treats index 1 larger as open, with true/open confirmed by [results_marker.cpp](https://github.com/openvinotoolkit/open_model_zoo/blob/master/demos/gaze_estimation_demo/cpp/src/results_marker.cpp). Correct closed probability is index 0. This correction follows upstream code, not held-out labels. At correction time held-out downloads had begun, but **no held-out image had been decoded or inferred**. The learned primary model and selection are unchanged. Initial frozen artifacts and the failed calibration reference remain in results for audit. An amended freeze is pushed before any holdout decoding. Test acquisition preceding this amended reference freeze is explicitly disclosed.
