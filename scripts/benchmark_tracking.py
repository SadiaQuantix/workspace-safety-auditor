"""Measure the anonymous tracker on synthetic, stationary bounding boxes."""

import argparse
import sys
from pathlib import Path
from statistics import median
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from monitoring.person_tracking import PersonTracker


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=200)
    parser.add_argument("--people", type=int, default=10)
    args = parser.parse_args()
    if args.frames < 1 or args.people < 1:
        parser.error("Frames and people must be positive.")
    tracker = PersonTracker()
    people = [(i * 110, 0, i * 110 + 100, 200) for i in range(args.people)]
    ppe = [("helmet", (i * 110 + 20, 5, i * 110 + 70, 35)) for i in range(args.people)]
    timings = []
    for _ in range(args.frames):
        start = perf_counter()
        tracker.update(people, ppe)
        timings.append((perf_counter() - start) * 1000)
    ordered = sorted(timings)
    p95 = ordered[min(len(ordered) - 1, int(len(ordered) * 0.95))]
    print(f"{args.frames} frames, {args.people} people: "
          f"median {median(timings):.3f} ms, p95 {p95:.3f} ms")
    print("This measures tracking only, excluding model inference and video decoding.")


if __name__ == "__main__":
    main()
