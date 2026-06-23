import os
import tempfile
import unittest
from pathlib import Path

import app
import config
from detector import video_detect_interval


class MediaSupportTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.candidates = Path(self.tmp.name) / "candidates"
        self.outputs = Path(self.tmp.name) / "outputs"
        self.candidates.mkdir()
        self.outputs.mkdir()

        self.original_candidates = config.CANDIDATES_DIR
        self.original_outputs = config.OUTPUTS_DIR
        config.CANDIDATES_DIR = str(self.candidates)
        config.OUTPUTS_DIR = str(self.outputs)
        app._detector = None
        self.addCleanup(self.restore_config)

    def restore_config(self):
        config.CANDIDATES_DIR = self.original_candidates
        config.OUTPUTS_DIR = self.original_outputs
        app._detector = None

    def touch_candidate(self, name):
        path = self.candidates / name
        path.write_bytes(b"sample")
        return path

    def test_candidates_include_images_and_videos_with_media_type(self):
        self.touch_candidate("frame.jpg")
        self.touch_candidate("traffic.mp4")
        self.touch_candidate("notes.txt")

        items = app.list_candidates()

        self.assertEqual(
            items,
            [
                {"name": "frame.jpg", "media_type": "image"},
                {"name": "traffic.mp4", "media_type": "video"},
            ],
        )

    def test_safe_candidate_path_accepts_video_and_rejects_path_traversal(self):
        video = self.touch_candidate("traffic.mp4")

        self.assertEqual(app.safe_candidate_path("traffic.mp4"), str(video))
        self.assertIsNone(app.safe_candidate_path("../traffic.mp4"))
        self.assertIsNone(app.safe_candidate_path("notes.txt"))

    def test_detect_api_passes_video_detect_fps_to_detector(self):
        self.touch_candidate("traffic.mp4")
        calls = []

        class FakeDetector:
            def detect(self, paths, video_detect_fps=None):
                calls.append((paths, video_detect_fps))
                return [
                    {
                        "input": "traffic.mp4",
                        "media_type": "video",
                        "output": "traffic_result.mp4",
                        "detections": [],
                        "count": 0,
                        "speed_ms": 0,
                        "video_detect_fps": video_detect_fps,
                        "error": None,
                    }
                ]

        app._detector = FakeDetector()

        with app.app.test_client() as client:
            response = client.post("/api/detect", json={"items": ["traffic.mp4"], "video_detect_fps": 3})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(calls, [([str(self.candidates / "traffic.mp4")], 3.0)])
        self.assertEqual(response.get_json()["results"][0]["media_type"], "video")

    def test_video_detect_interval_uses_source_fps_and_requested_detection_fps(self):
        self.assertEqual(video_detect_interval(source_fps=30, detect_fps=5), 6)
        self.assertEqual(video_detect_interval(source_fps=25, detect_fps=30), 1)
        self.assertEqual(video_detect_interval(source_fps=0, detect_fps=2), 1)

    def test_candidates_api_defaults_video_detect_fps_to_24(self):
        with app.app.test_client() as client:
            response = client.get("/api/candidates")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["video_detect_fps"], 24.0)


if __name__ == "__main__":
    unittest.main()
