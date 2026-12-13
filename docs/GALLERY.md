# Publication gallery provenance

These figures visualize existing repository material only. They introduce no new inputs, model runs, thresholds or performance claims. All images are 1500×1000 PNGs.

| Figure | Source and boundary |
|---|---|
| [architecture.png](gallery/architecture.png) | `qnx_policy/README.md#execution-boundary; qnx_policy/REVIEW.md; agent/driver_profile.json` |
| [ear-trend.png](gallery/ear-trend.png) | `agent/demo_events.jsonl` |
| [synthetic-risk.png](gallery/synthetic-risk.png) | `qnx_policy/review-evidence/synthetic300.ipc.jsonl` |

The architecture separates QNX execution, host Python profile training/reference/reporting and simulated tools. EAR uses the retained 52-frame measured clip with its same-clip threshold. The risk curve uses actual QNX execution of fully synthetic inputs; source time is not wall-clock latency. No fatigue truth or intervention benefit is established. Original source/video attribution is retained in [VIDEO_V4.md](../demo/VIDEO_V4.md).

- `architecture.png` SHA256 `1ebc3994bd1a251632255b69e8ad6a075eae27b9c31bf78efc9874e22f52c583`
- `ear-trend.png` SHA256 `dc12d708cb2061e3ca4ea864e0a6513597cc60cd137fd1842d4da11caf9d0db1`
- `synthetic-risk.png` SHA256 `8748fde0fcface5532e53714db34fcaec933698b8d244fba3781aff43adfb45a`
