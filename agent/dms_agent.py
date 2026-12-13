"""Replay QNX perception on the host and exercise simulated driver interventions."""

import argparse
import json
from collections import deque
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path
from statistics import fmean
from typing import Iterator

from driver_profile import Context, fit_profile, generate_history, predicted_onset
from eye_presentation import present, quality


BLINK_WINDOW_S = 30.0
LEGACY_BLINK_WINDOW_S = 4.0
TREND_WINDOW_S = 1.2
MAX_SAMPLE_GAP_S = 0.5
SEVERE_CLOSED_S = 0.4
RECOVERY_OPEN_S = 0.8
CONTEXT_SCALE_MIN = 60
PREVENTIVE_THRESHOLD = 65.0
REPLY_AT_S = 6.0
REPLY_GRACE_S = 1.0
COOLING_DELAY_S = 2.0
EPS = 1e-9
DEPARTURE = datetime(2026, 12, 7, 21, 0)
INITIAL_CONTEXT = Context(DEPARTURE, "highway", 27.0, "night")
INITIAL_DRIVEN_MIN = 100.0


@dataclass(frozen=True)
class Frame:
    index: int
    ts: float
    eye: str
    ear: float | None
    blink_count: int
    head_move: float | None
    presentation: dict | None = None


def read_frames(path: Path) -> Iterator[Frame]:
    previous = None
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            row = json.loads(line)
            frame = Frame(row["frame"], row["timestamp_s"], row["eye_state"], row["ear"],
                          row["blink_count"], row["head_move"], present(row))
            if frame.eye not in ("open", "closed", "unknown"):
                raise ValueError(f"Unexpected eye state on frame {frame.index}: {frame.eye}")
            if previous and (frame.ts <= previous.ts or frame.index <= previous.index
                             or frame.blink_count < previous.blink_count):
                raise ValueError(f"Frame {frame.index} is out of sequence")
            yield frame
            previous = frame


def clip(value: float) -> float:
    return min(1.0, max(0.0, value))


def ratio_closed(rows: list[Frame]) -> float | None:
    known = [row.eye == "closed" for row in rows if row.eye != "unknown"]
    return fmean(known) if known else None


@dataclass(frozen=True)
class Risk:
    onset_min: float
    context: float
    blink_bpm: float | None
    blink_deviation: float
    closure_ratio: float
    closure_trend: float
    head_decline: float

    @property
    def precursor_score(self) -> float:
        return 100 * (0.55 * self.context + 0.25 * self.blink_deviation)

    @property
    def score(self) -> float:
        # Every feature is in [0, 1]. The precursor sum excludes eye
        # closures and head motion so it can independently trigger an alert.
        return self.precursor_score + 100 * (0.15 * self.closure_trend + 0.05 * self.head_decline)


class PerceptionWindow:
    def __init__(self, blink_window_s: float = BLINK_WINDOW_S) -> None:
        self.blink_window_s = blink_window_s
        self.frames: deque[tuple[Frame, float, int]] = deque()
        self.previous: Frame | None = None
        self.closed_s = 0.0
        self.open_s = 0.0

    def update(self, frame: Frame, profile: dict, context: Context, driven_min: float) -> Risk:
        step = frame.ts - self.previous.ts if self.previous else 0.0
        if step > MAX_SAMPLE_GAP_S:
            self.frames.clear()
            self.closed_s = self.open_s = 0.0
            step = 0.0
        self.closed_s = self.closed_s + step if frame.eye == "closed" else 0.0
        self.open_s = self.open_s + step if frame.eye == "open" else 0.0
        increment = frame.blink_count - self.previous.blink_count if self.previous and step else 0
        self.previous = frame
        self.frames.append((frame, step, increment))

        cutoff = frame.ts - self.blink_window_s
        while self.frames[0][0].ts <= cutoff + EPS:
            self.frames.popleft()
        valid_seconds = sum(min(dt, row.ts - cutoff) for row, dt, _ in self.frames if row.eye != "unknown")
        blink_bpm = None
        blink_deviation = 0.0
        if valid_seconds + EPS >= self.blink_window_s:
            blink_bpm = sum(inc for row, _, inc in self.frames if row.eye != "unknown") * 60 / valid_seconds
            baseline = profile["blink_baseline_bpm"]
            blink_deviation = clip(abs(blink_bpm - baseline) / baseline)

        boundary = frame.ts - TREND_WINDOW_S
        recent = [row for row, _, _ in self.frames if row.ts > boundary + EPS]
        prior = [row for row, _, _ in self.frames if boundary - TREND_WINDOW_S + EPS < row.ts <= boundary + EPS]
        recent_closure = ratio_closed(recent)
        prior_closure = ratio_closed(prior)
        closure_trend = (clip((recent_closure - prior_closure) / 0.5)
                         if recent_closure is not None and prior_closure is not None else 0.0)
        recent_move = [row.head_move for row in recent if row.head_move is not None]
        prior_move = [row.head_move for row in prior if row.head_move is not None]
        head_decline = 0.0
        if recent_move and prior_move and (previous_mean := fmean(prior_move)) > 0:
            head_decline = clip(1 - fmean(recent_move) / previous_mean)

        onset = predicted_onset(profile, context)
        # Learned advance in minutes shifts the time exposure. Dark hours and
        # low light share the same learned factor, avoiding double counting.
        context_score = clip(0.5 + (driven_min - onset) / CONTEXT_SCALE_MIN)
        return Risk(onset, context_score, blink_bpm, blink_deviation,
                    recent_closure or 0.0, closure_trend, head_decline)


def log(frame: Frame, message: str) -> None:
    print(f"[t={frame.ts:05.2f}s f={frame.index:02}] {message}")


class SimulatedTools:
    def __init__(self) -> None:
        self.calls = []

    def _record(self, frame: Frame, name: str, result: str) -> None:
        self.calls.append(name)
        log(frame, f"TOOL {name} [simulated] -> {result}")

    def voice_reminder(self, frame: Frame) -> None:
        self._record(frame, "voice_reminder", '"Consider taking a break. A rest area is ahead."')

    def rest_stop_lookup(self, frame: Frame) -> float:
        km = 8.4
        self._record(frame, "rest_stop_lookup", f"nearest_service_area_km={km:.1f}")
        return km

    def cabin_precool(self, frame: Frame) -> float:
        target_c = 25.0
        self._record(frame, "cabin_precool", f"target_c={target_c:.1f}, delay_s={COOLING_DELAY_S:.1f}")
        return target_c

    def strong_warning(self, frame: Frame) -> None:
        self._record(frame, "strong_warning", '"Sustained eye closure detected. Pull over safely when possible."')


def safety_report(profile: dict, tools: SimulatedTools, peak: tuple[float, Frame],
                  preventive: Frame | None, severe: Frame | None,
                  escalations: list[Frame], recoveries: list[Frame], frame_count: int,
                  initial_context: Context, initial_driven_min: float) -> str:
    def stamp(frame: Frame | None) -> str:
        return f"f{frame.index} at {frame.ts:.2f}s" if frame else "none"

    onset = predicted_onset(profile, initial_context)
    lead = f"{severe.ts - preventive.ts:.2f}s" if severe and preventive else "unavailable"
    return "\n".join((
        "Safety report [deterministic template; simulated trip and actuators]",
        f"Frames: {frame_count} | peak risk: {peak[0]:.2f}/100 ({stamp(peak[1])})",
        f"Preventive alert: {stamp(preventive)} | first sustained closure: {stamp(severe)} | lead: {lead}",
        f"Tool calls: {len(tools.calls)} ({', '.join(tools.calls) or 'none'})",
        f"Strong warnings: {', '.join(map(stamp, escalations)) or 'none'}",
        f"Observed recoveries after interventions: {', '.join(map(stamp, recoveries)) or 'none'}",
        f"Profile comparison: {initial_driven_min:.0f} min in {initial_context.light} light on a {initial_context.cabin_c:.0f} C {initial_context.road} trip "
        f"vs {onset:.2f} min predicted onset; exposure margin {initial_driven_min - onset:+.2f} min.",
        "Recovery records improved closure indicators after a simulated intervention in the replay.",
        "Presentation: eye state is an EAR trend with a quality flag; blink_count is experimental, not a validated blink-detection metric.",
    ))


def replay(frames: Iterator[Frame], profile: dict, *,
           initial_context: Context = INITIAL_CONTEXT, initial_driven_min: float = INITIAL_DRIVEN_MIN,
           blink_window_s: float = BLINK_WINDOW_S, scripted_reply_at_s: float = REPLY_AT_S) -> str:
    window = PerceptionWindow(blink_window_s)
    tools = SimulatedTools()
    context = initial_context
    cool_at = None
    target_c = None
    preventive = first_severe = None
    escalations, recoveries = [], []
    level = "monitoring"
    hold_until = None
    deferred_closed_s = None
    reply_sent = False
    peak = None
    episode_closure_peak = 0.0
    count = 0

    for frame in frames:
        count += 1
        if cool_at is not None and frame.ts + EPS >= cool_at:
            context = replace(context, cabin_c=target_c)
            cool_at = None
            log(frame, f"Simulation: cabin reaches {context.cabin_c:.1f} C.")
        driven = initial_driven_min + frame.ts / 60
        risk = window.update(frame, profile, context, driven)
        if peak is None or risk.score > peak[0]:
            peak = (risk.score, frame)
        bpm = "warming-up" if risk.blink_bpm is None else f"{risk.blink_bpm:.2f}"
        info = frame.presentation or {}
        trend = info.get("ear_trend", frame.ear)
        ear = "none" if trend is None else f"{trend:.4f}"
        q = info.get("quality") or quality(frame.ear, frame.eye)
        log(frame, f"OBS eye={frame.eye} ear={ear} qual={q} cabin={context.cabin_c:.1f}C driven={driven:.2f}min "
                   f"onset={risk.onset_min:.2f}min blink_bpm={bpm} "
                   f"C={risk.context:.3f} B={risk.blink_deviation:.3f} "
                   f"closed_share={risk.closure_ratio:.3f} E={risk.closure_trend:.3f} M={risk.head_decline:.3f} "
                   f"precursor={risk.precursor_score:.2f} risk={risk.score:.2f} level={level}")

        severe = window.closed_s + EPS >= SEVERE_CLOSED_S
        if severe and first_severe is None:
            first_severe = frame
            log(frame, f"First sustained closure ({window.closed_s:.2f}s).")
        if (level == "monitoring" and preventive is None
                and risk.precursor_score >= PREVENTIVE_THRESHOLD and not severe):
            preventive = frame
            level = "preventive"
            log(frame, f"MONITORING -> PREVENTIVE: context + blink deviation crossed {PREVENTIVE_THRESHOLD:.0f}.")
            tools.voice_reminder(frame)
            tools.rest_stop_lookup(frame)
            target_c = tools.cabin_precool(frame)
            cool_at = frame.ts + COOLING_DELAY_S

        if level == "preventive" and not reply_sent and frame.ts + EPS >= scripted_reply_at_s:
            reply_sent = True
            hold_until = frame.ts + REPLY_GRACE_S
            log(frame, "DRIVER [scripted]: \"I'm fine, just rubbed my eyes\"")
            log(frame, f"ACK: defer escalation until t={hold_until:.2f}s while monitoring; worsening overrides.")

        if level != "monitoring":
            episode_closure_peak = max(episode_closure_peak, risk.closure_ratio)
        if severe and level != "strong":
            if hold_until is not None and frame.ts < hold_until - EPS:
                if deferred_closed_s is None:
                    deferred_closed_s = window.closed_s
                    log(frame, f"ESCALATION DEFERRED at {window.closed_s:.2f}s closed; monitor continues.")
                    continue
                if window.closed_s <= deferred_closed_s + EPS:
                    continue
                log(frame, f"RESUME ESCALATION: closure grew from {deferred_closed_s:.2f}s to {window.closed_s:.2f}s.")
            log(frame, f"{level.upper()} -> STRONG: sustained eye closure.")
            tools.strong_warning(frame)
            escalations.append(frame)
            level = "strong"
            episode_closure_peak = max(episode_closure_peak, risk.closure_ratio)
            hold_until = deferred_closed_s = None
        elif not severe:
            deferred_closed_s = None
            if (level != "monitoring" and window.open_s + EPS >= RECOVERY_OPEN_S
                    and risk.closure_ratio < episode_closure_peak):
                log(frame, f"{level.upper()} -> MONITORING: {window.open_s:.2f}s open and closure share fell "
                           f"from {episode_closure_peak:.3f} to {risk.closure_ratio:.3f}; effect=observed_recovery.")
                recoveries.append(frame)
                level = "monitoring"
                episode_closure_peak = 0.0
                hold_until = None

    if peak is None:
        raise ValueError("Replay did not contain any frames")
    return safety_report(profile, tools, peak, preventive, first_severe, escalations, recoveries, count, initial_context, initial_driven_min)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--events", type=Path, default=Path(__file__).with_name("demo_events.jsonl"))
    parser.add_argument("--output-dir", type=Path, default=Path("out/agent"))
    parser.add_argument("--blink-window-s", type=float, default=BLINK_WINDOW_S,
                        help="Valid observation time before using blink rate (default 30; legacy demo used 4)")
    args = parser.parse_args()
    if not 0 < args.blink_window_s < float("inf"):
        parser.error("--blink-window-s must be finite and positive")
    events = args.events
    history = generate_history()
    open_ears = [frame.ear for frame in read_frames(events) if frame.eye == "open" and frame.ear is not None]
    profile = fit_profile(history, open_ears, events)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in (("trip_history.json", history), ("driver_profile.json", profile)):
        (args.output_dir / name).write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"DMS host replay | synthetic 14-day history, seed={history['seed']}, trips={profile['trip_count']}")
    print(f"Input {events.name}: QNX perception clip; scenario and driver reply are simulated.")
    print(f"Trip at night on highway, cabin={INITIAL_CONTEXT.cabin_c:.1f}C, driven={INITIAL_DRIVEN_MIN:.0f}min.")
    print(f"Personal baselines: blink={profile['blink_baseline_bpm']:.4f} bpm (synthetic), "
          f"open-eye EAR={profile['ear_baseline_mean']:.6f} (QNX clip).")
    print(f"Blink-rate window: {args.blink_window_s:g}s of valid observations; unavailable windows contribute zero.")
    summary = replay(read_frames(events), profile, blink_window_s=args.blink_window_s)
    print("\n" + summary)
    (args.output_dir / "safety_report.txt").write_text(summary + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
