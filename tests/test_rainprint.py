import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image, ImageSequence

import rainprint as rp


class AnimationTests(unittest.TestCase):
    tone = np.tile(np.linspace(0, 1, 128), (128, 1))

    def test_loop_phase_and_repeatability(self):
        a = rp.Print(self.tone, rp.Style())
        b = rp.Print(self.tone, rp.Style())
        self.assertEqual(a.frame(0).tobytes(), a.frame(1).tobytes())
        self.assertEqual(a.frame(0.75).tobytes(), b.frame(0.75).tobytes())
        self.assertNotEqual(a.frame(0).tobytes(), a.frame(0.75).tobytes())

    def test_still_and_density(self):
        style = rp.Style(drift=0, flicker=0, rain=0)
        scene = rp.Print(self.tone, style)
        frame = np.asarray(scene.frame(0))
        self.assertTrue(np.array_equal(frame, np.asarray(scene.frame(0.35))))
        self.assertGreater(frame[:, 64:].sum(), frame[:, :64].sum())
        self.assertFalse(frame[:, 0].any())

    def test_drift_only_keeps_top(self):
        scene = rp.Print(self.tone, rp.Style(drift=1, rain=0, flicker=0))
        diff = np.asarray(scene.frame(0)) != np.asarray(scene.frame(0.2))
        self.assertFalse(diff[:30].any())
        self.assertTrue(diff[70:].any())

    def test_rain_only_and_flicker_only(self):
        rain = rp.Print(self.tone, rp.Style(density=0))
        self.assertNotEqual(rain.frame(0).tobytes(), rain.frame(0.1).tobytes())
        flicker = rp.Print(self.tone, rp.Style(rain=0, drift=0))
        a, b = (np.asarray(flicker.frame(t)) for t in (0.1, 0.2))
        self.assertTrue(np.array_equal(a > 0, b > 0))
        self.assertFalse(np.array_equal(a, b))


class FileTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.src = Path(temp.name) / "原 图"
        self.src.mkdir()
        self.dest = Path(temp.name) / "成品"
        self.args = [str(self.src), "-o", str(self.dest), "--seconds", "1",
                     "--fps", "24", "--size", "96"]

    def run_cli(self, *extra):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            return rp.main(self.args + list(extra))

    def test_batch_paths_timing_and_skip(self):
        nested = self.src / "山"
        nested.mkdir()
        for ext in ("png", "jpg"):
            Image.new("RGB", (160, 80), "white").save(nested / f"月.{ext}")
        self.assertEqual(self.run_cli("-r"), 0)
        self.assertEqual(len(list(self.dest.rglob("*.gif"))), 2)
        path = self.dest / "山/月.png.gif"
        with Image.open(path) as gif:
            self.assertEqual(gif.size, (96, 48))
            self.assertEqual(gif.info["loop"], 0)
            self.assertEqual(gif.n_frames, 24)
            self.assertEqual(sum(f.info["duration"] for f in ImageSequence.Iterator(gif)), 1000)
        path.write_bytes(b"keep")
        self.assertEqual(self.run_cli("-r"), 0)
        self.assertEqual(path.read_bytes(), b"keep")
        self.assertEqual(self.run_cli("-r", "--overwrite"), 0)
        self.assertTrue(path.read_bytes().startswith(b"GIF"))

    def test_corrupt_image_does_not_stop_batch(self):
        (self.src / "bad.jpg").write_bytes(b"bad")
        Image.new("RGB", (48, 48), "white").save(self.src / "ok.png")
        self.assertEqual(self.run_cli(), 1)
        self.assertTrue((self.dest / "ok.png.gif").exists())
        self.assertFalse((self.dest / "bad.jpg.gif").exists())

    def test_transparency_and_inversion(self):
        path = self.src / "mask.png"
        img = Image.new("RGBA", (2, 1), (255, 255, 255, 0))
        img.putpixel((0, 0), (0, 0, 0, 255))
        img.save(path)
        np.testing.assert_array_equal(rp.read_tone(path, 32, True), [[1, 0]])

    def test_invalid_options(self):
        with self.assertRaises(SystemExit) as error:
            self.run_cli("--rain", "-2")
        self.assertEqual(error.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
