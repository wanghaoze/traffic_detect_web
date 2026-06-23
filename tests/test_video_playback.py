import subprocess
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from detector import make_browser_playable_video


def video_codec(path):
    output = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "stream=codec_name,codec_tag_string,pix_fmt",
            "-of",
            "default=nokey=1:noprint_wrappers=1",
            str(path),
        ],
        text=True,
    ).splitlines()
    return tuple(output)


class VideoPlaybackTest(unittest.TestCase):
    def test_make_browser_playable_video_converts_to_h264_avc1(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            raw_path = tmp_path / "raw.mp4"
            playable_path = tmp_path / "playable.mp4"

            writer = cv2.VideoWriter(str(raw_path), cv2.VideoWriter_fourcc(*"mp4v"), 5.0, (64, 48))
            self.assertTrue(writer.isOpened())
            for index in range(5):
                frame = np.full((48, 64, 3), index * 40, dtype=np.uint8)
                writer.write(frame)
            writer.release()

            make_browser_playable_video(raw_path, playable_path)

            self.assertTrue(playable_path.exists())
            codec_name, codec_tag, pix_fmt = video_codec(playable_path)
            self.assertEqual(codec_name, "h264")
            self.assertEqual(codec_tag, "avc1")
            self.assertEqual(pix_fmt, "yuv420p")


if __name__ == "__main__":
    unittest.main()
