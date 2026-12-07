"""Generate synthetic trips and recover the driver's context effects."""

import hashlib
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from itertools import product
from pathlib import Path
from random import Random
from statistics import fmean


SEED = 487
HISTORY_START = date(2026, 11, 23)
HISTORY_DAYS = 14
HOT_ABOVE_C = 26.0
NIGHT_START_HOUR = 20
NIGHT_END_HOUR = 6
RESTED_BLINK_BPM = 14.0
FATIGUED_BLINK_INCREASE_BPM = 7.0
BASE_ONSET_MIN = 150.0
NIGHT_ADVANCE_MIN = 60.0
HOT_ADVANCE_MIN = 12.0
CITY_DELAY_MIN = 55.0
ONSET_NOISE_MAX_MIN = 3.0
FACTORS = ("night_or_dark", "hot_cabin", "city")


@dataclass(frozen=True)
class Context:
    departure: datetime
    road: str
    cabin_c: float
    light: str

    def factors(self) -> tuple[bool, bool, bool]:
        dark_hours = self.departure.hour >= NIGHT_START_HOUR or self.departure.hour < NIGHT_END_HOUR
        return (dark_hours or self.light == "night", self.cabin_c > HOT_ABOVE_C, self.road == "city")


def generate_history() -> dict:
    rng = Random(SEED)
    # Two trips per day. Rotating the road and temperature covers all eight
    # context combinations even though time of day and lighting agree.
    road_temp = list(product(("highway", "city"), (False, True)))
    trips = []
    for day in range(HISTORY_DAYS):
        for night in (False, True):
            road, hot = road_temp[(day + int(night)) % len(road_temp)]
            hour = rng.choice((20, 21, 22)) if night else rng.choice((8, 11, 14))
            departure = datetime.combine(HISTORY_START + timedelta(days=day), time(hour, rng.randrange(60)))
            onset = BASE_ONSET_MIN - NIGHT_ADVANCE_MIN * night - HOT_ADVANCE_MIN * hot
            onset += CITY_DELAY_MIN * (road == "city") + rng.uniform(-ONSET_NOISE_MAX_MIN, ONSET_NOISE_MAX_MIN)
            onset = round(onset, 2)
            cabin = round(rng.uniform(27, 30) if hot else rng.uniform(21, 26), 1)
            rested_bpm = round(RESTED_BLINK_BPM + rng.uniform(-1, 1), 2)
            trips.append({
                "departure": departure.isoformat(timespec="minutes"),
                "duration_min": round(onset + rng.uniform(12, 40), 2),
                "road": road,
                "cabin_c": cabin,
                "light": "night" if night else "day",
                "rested_blink_bpm": rested_bpm,
                "fatigue_event": {
                    "onset_min": onset,
                    "blink_bpm": round(rested_bpm + FATIGUED_BLINK_INCREASE_BPM + rng.uniform(-1, 1), 2),
                },
            })
    return {"synthetic": True, "driver_id": "demo-driver", "seed": SEED, "days": HISTORY_DAYS, "trips": trips}


def fit_profile(history: dict, open_ears: list[float], events_path: Path) -> dict:
    trips = history["trips"]
    cells = {factors: [] for factors in product((False, True), repeat=len(FACTORS))}
    for trip in trips:
        context = Context(datetime.fromisoformat(trip["departure"]), trip["road"], trip["cabin_c"], trip["light"])
        cells[context.factors()].append(trip["fatigue_event"]["onset_min"])

    if not all(cells.values()) or not open_ears:
        raise ValueError("Profile calibration requires all eight history contexts and at least one open-eye EAR sample")
    means = {key: fmean(onsets) for key, onsets in cells.items()}
    # Average comparisons within matched context cells. Each cell gets equal
    # weight, so the slight imbalance in trip counts does not bias a contrast.
    advances = {}
    for i, factor in enumerate(FACTORS):
        advances[factor] = fmean(
            mean - means[key[:i] + (True,) + key[i + 1:]]
            for key, mean in means.items()
            if not key[i]
        )
    # Recover the all-factors-off intercept from the balanced grand mean.
    baseline = fmean(means.values()) + sum(advances.values()) / 2
    return {
        "synthetic": True,
        "driver_id": history["driver_id"],
        "history_seed": history["seed"],
        "history_days": history["days"],
        "trip_count": len(trips),
        "blink_baseline_bpm": round(fmean(trip["rested_blink_bpm"] for trip in trips), 4),
        "blink_baseline_source": "synthetic rested samples",
        "ear_baseline_mean": round(fmean(open_ears), 6),
        "ear_baseline_source": {
            "kind": "measured open-eye rows in the QNX replay clip",
            "file": events_path.name,
            "sha256": hashlib.sha256(events_path.read_text(encoding="utf-8").encode("utf-8")).hexdigest(),
            "open_samples": len(open_ears),
        },
        "baseline_fatigue_onset_min": round(baseline, 4),
        "context_advance_min": {factor: round(value, 4) for factor, value in advances.items()},
        "hot_above_c": HOT_ABOVE_C,
        "night_hours": [NIGHT_START_HOUR, NIGHT_END_HOUR],
        "vulnerable_scenarios": [
            {
                "night_or_dark": key[0], "hot_cabin": key[1],
                "road": "city" if key[2] else "highway",
                "mean_observed_onset_min": round(means[key], 2),
                "trips": len(cells[key]),
            }
            for key in sorted(means, key=means.get)[:3]
        ],
    }


def predicted_onset(profile: dict, context: Context) -> float:
    advances = profile["context_advance_min"]
    return profile["baseline_fatigue_onset_min"] - sum(
        advances[factor] for factor, active in zip(FACTORS, context.factors()) if active
    )
