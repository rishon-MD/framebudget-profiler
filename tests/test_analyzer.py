import sys
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from analyze_trace import analyze_events, generate_demo_trace, percentile


class TestAnalyzer(unittest.TestCase):
    def test_percentile_interpolation(self):
        vals = [10.0, 20.0, 30.0, 40.0]
        self.assertAlmostEqual(percentile(vals, 50.0), 25.0)
        self.assertAlmostEqual(percentile(vals, 0.0), 10.0)
        self.assertAlmostEqual(percentile(vals, 100.0), 40.0)

    def test_demo_trace_catches_hitches(self):
        events = generate_demo_trace()
        summary = analyze_events(events, budget_ms=16.67)
        self.assertEqual(summary["frame_count"], 120)
        self.assertEqual(summary["hitch_count"], 2)
        hitch_frames = [h["frame_index"] for h in summary["hitches"]]
        self.assertEqual(hitch_frames, [47, 91])
        self.assertEqual(summary["hitches"][0]["top_scopes"][0][0], "PhysicsStep")
        self.assertEqual(summary["hitches"][1]["top_scopes"][0][0], "AssetStreaming")


if __name__ == "__main__":
    unittest.main()
