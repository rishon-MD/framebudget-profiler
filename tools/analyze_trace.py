#!/usr/bin/env python3
"""
FrameBudget Trace Analyzer
Parses Chrome/Perfetto trace JSON exported by framebudget.hpp and summarizes
frame pacing, 1%/0.1% lows, hitches, and the heaviest scopes inside spiked frames.
Made by Rishon — free to use with credit.
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
import math
from pathlib import Path
import sys
from typing import Any


def percentile(sorted_values: list[float], pct: float) -> float:
    if not sorted_values:
        return 0.0
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (pct / 100.0) * (len(sorted_values) - 1)
    lo = int(math.floor(rank))
    hi = min(lo + 1, len(sorted_values) - 1)
    frac = rank - lo
    return sorted_values[lo] * (1.0 - frac) + sorted_values[hi] * frac


def analyze_events(events: list[dict[str, Any]], budget_ms: float) -> dict[str, Any]:
    frame_marks = sorted(
        ev["ts"] for ev in events
        if ev.get("ph") == "i" and ev.get("cat") == "FrameMark"
    )

    complete_events = [ev for ev in events if ev.get("ph") == "X"]

    frame_durations_ms: list[float] = []
    hitches: list[dict[str, Any]] = []

    for idx in range(len(frame_marks) - 1):
        t0 = frame_marks[idx]
        t1 = frame_marks[idx + 1]
        dur_ms = (t1 - t0) / 1000.0
        frame_durations_ms.append(dur_ms)

        if dur_ms > budget_ms:
            culprits: dict[str, float] = defaultdict(float)
            for ev in complete_events:
                ts = ev.get("ts", 0)
                if t0 <= ts < t1:
                    culprits[str(ev.get("name", "unknown"))] += ev.get("dur", 0) / 1000.0
            top_culprits = sorted(culprits.items(), key=lambda x: x[1], reverse=True)[:3]
            hitches.append({
                "frame_index": idx,
                "duration_ms": round(dur_ms, 3),
                "over_budget_ms": round(dur_ms - budget_ms, 3),
                "top_scopes": [(name, round(ms, 3)) for name, ms in top_culprits],
            })

    scope_totals_ms: dict[str, float] = defaultdict(float)
    scope_counts: dict[str, int] = defaultdict(int)
    for ev in complete_events:
        name = str(ev.get("name", "unknown"))
        scope_totals_ms[name] += ev.get("dur", 0) / 1000.0
        scope_counts[name] += 1

    sorted_frames = sorted(frame_durations_ms)
    avg_ms = sum(sorted_frames) / len(sorted_frames) if sorted_frames else 0.0

    return {
        "frame_count": len(sorted_frames),
        "budget_ms": budget_ms,
        "avg_ms": round(avg_ms, 3),
        "avg_fps": round(1000.0 / avg_ms, 1) if avg_ms > 0 else 0.0,
        "p95_ms": round(percentile(sorted_frames, 95.0), 3),
        "p99_ms": round(percentile(sorted_frames, 99.0), 3),
        "p999_ms": round(percentile(sorted_frames, 99.9), 3),
        "max_ms": round(sorted_frames[-1], 3) if sorted_frames else 0.0,
        "hitch_count": len(hitches),
        "hitches": hitches,
        "top_scopes_avg_ms": sorted(
            (
                (name, round(total / max(1, scope_counts[name]), 3), scope_counts[name])
                for name, total in scope_totals_ms.items()
            ),
            key=lambda x: x[1],
            reverse=True,
        ),
    }


def generate_demo_trace() -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    ts = 0
    for frame in range(120):
        events.append({"name": "Frame", "cat": "FrameMark", "ph": "i", "ts": ts})
        physics = 16500 if frame == 47 else 2400
        streaming = 22000 if frame == 91 else 500
        render = 5800
        events.append({"name": "PhysicsStep", "cat": "Sim", "ph": "X", "ts": ts + 100, "dur": physics})
        events.append({"name": "AssetStreaming", "cat": "IO", "ph": "X", "ts": ts + 100 + physics, "dur": streaming})
        events.append({"name": "RenderScene", "cat": "Render", "ph": "X", "ts": ts + 100 + physics + streaming, "dur": render})
        ts += physics + streaming + render + 600
    events.append({"name": "Frame", "cat": "FrameMark", "ph": "i", "ts": ts})
    return events


def print_report(summary: dict[str, Any]) -> None:
    print("=== FrameBudget Report ===")
    print(f"Frames analyzed : {summary['frame_count']}")
    print(f"Target budget   : {summary['budget_ms']} ms")
    print(f"Mean frame time : {summary['avg_ms']} ms ({summary['avg_fps']} FPS)")
    print(f"p95 / p99 / 0.1%: {summary['p95_ms']} ms / {summary['p99_ms']} ms / {summary['p999_ms']} ms")
    print(f"Worst frame     : {summary['max_ms']} ms")
    print(f"Hitches > budget: {summary['hitch_count']}")

    if summary["top_scopes_avg_ms"]:
        print("\nTop scopes (avg ms per call):")
        for name, avg_ms, count in summary["top_scopes_avg_ms"][:8]:
            print(f"  - {name:<22} {avg_ms:>7.3f} ms  ({count} calls)")

    if summary["hitches"]:
        print("\nDetected hitches:")
        for h in summary["hitches"][:10]:
            scopes = ", ".join(f"{n}={ms}ms" for n, ms in h["top_scopes"])
            print(f"  * Frame {h['frame_index']:>4}: {h['duration_ms']} ms (+{h['over_budget_ms']} ms) -> {scopes}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Analyze FrameBudget Chrome/Perfetto trace JSON.")
    parser.add_argument("trace", nargs="?", help="Path to capture.json")
    parser.add_argument("--budget-ms", type=float, default=16.67, help="Target frame budget in ms (default: 16.67)")
    parser.add_argument("--demo", action="store_true", help="Run with synthetic demo trace data")
    parser.add_argument("--json", action="store_true", help="Output summary as JSON")
    args = parser.parse_args()

    if args.demo:
        events = generate_demo_trace()
    elif args.trace:
        data = json.loads(Path(args.trace).read_text(encoding="utf-8"))
        events = data.get("traceEvents", [])
    else:
        parser.error("Provide a trace JSON file or pass --demo.")
        return 2

    summary = analyze_events(events, args.budget_ms)
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print_report(summary)
    return 0


if __name__ == "__main__":
    sys.exit(main())
