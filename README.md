# Rainprint

Turn a photo or illustration into a looping monochrome GIF. Bright areas become clusters of white dots. Rain falls across the scene while the dots shimmer and drift near the bottom of the frame.

Rainprint runs locally and can process an entire folder. Your images stay on your computer.

| Original | Default settings · 3-second loop |
| :---: | :---: |
| ![A figure with an umbrella beneath a full moon](examples/moon.png) | ![Rain falls over a stippled moonlit valley as the reflections drift to the right](examples/moon.png.gif) |

## Quick start

With Python 3.10 or later installed, open a terminal in the project folder and run these commands.

```sh
python -m pip install .
rainprint examples/moon.png
```

Open `rainprint-out/moon.png.gif` to see the result. If your shell cannot find `rainprint`, try `python -m rainprint examples/moon.png`.

### Windows executable

If you already have the standalone `rainprint.exe`, you can skip the Python installation. Open PowerShell in the folder containing the executable and replace the image path with your own.

```powershell
.\rainprint.exe "C:\Pictures\moon.png"
.\rainprint.exe --help
```

Use `.\rainprint.exe` in place of `rainprint` in the examples below.

## Convert a folder

```sh
rainprint "photos" -r -o "gifs"
```

- `-r` includes subfolders and preserves their structure. For example, `photos/trip/night.jpg` becomes `gifs/trip/night.jpg.gif`.
- `-o` sets the output folder. The default is `rainprint-out` in your current directory.
- Rainprint keeps the original extension so that `night.jpg` and `night.png` produce different files. It skips existing GIFs unless you pass `--overwrite`. Use a different output folder to compare settings.

Rainprint accepts JPEG, PNG, WebP, BMP and TIFF files. It applies EXIF orientation, preserves the aspect ratio and never enlarges small images. Transparent areas appear black. For images with multiple frames, Rainprint uses the first frame.

If a file fails, the batch continues. Exit code `0` means every file was converted or skipped, `1` means at least one conversion failed, and `2` indicates invalid arguments or no usable input path.

## Adjust the effect

Start with a bright subject against a dark background. For dark line art on white paper, use `--invert`. If shadows lose too much detail, try `--gamma 0.95`.

```sh
# Heavier rain and stronger drift
rainprint examples/moon.png --rain 1.6 --angle 32 --drift 1.4 -o storm

# Shimmer only
rainprint examples/moon.png --rain 0 --drift 0 --flicker 0.8 -o shimmer

# A smaller file for sharing
rainprint examples/moon.png --size 360 --fps 15 --seconds 2 -o small
```

| Option | Default | Range | Effect |
| --- | ---: | --- | --- |
| `--density` | 1 | 0–2.5 | Increase for more white dots. Set to 0 for rain alone. |
| `--gamma` | 1.35 | 0.2–4 | Higher values deepen shadows. |
| `--flicker` | 0.55 | 0–1 | Control how much each dot changes in brightness. |
| `--rain` | 1 | 0–4 | Set the amount of rain. Set to 0 to turn it off. |
| `--angle` | 26 | −65° to 65° | Rain falls straight down at 0°. Positive values tilt it to the right. |
| `--drift` | 0.85 | 0–3 | Increase to scatter more dots near the bottom. Set to 0 to keep them in place. |
| `--seconds` | 3 | 0.5–10 | Set the duration of one loop in seconds. |
| `--fps` | 20 | 4–30 | Set the number of frames per second. |
| `--size` | 512 | 32–1280 | Limit the longest edge in pixels. |
| `--seed` | 7 | 0–4294967295 | Choose a different integer to change the dot and rain patterns. |

Set `--flicker 0 --rain 0 --drift 0` for a still stippled image. Larger frames, longer loops and higher frame rates use more memory and usually produce larger files. Try one image before running a large batch.

## How it works

1. **Stippling.** Brighter pixels get more dots. Rainprint places dots in open spaces first, then adds a little randomness to break up repeating patterns.
2. **Shimmer.** Each dot brightens and dims at its own rate. Most dots stay in place to keep outlines steady.
3. **Drift.** Near the bottom, some dots follow curved paths to the right. As each moving dot fades, its original position brightens again. The effect follows image position and brightness, so it works without identifying objects or animating limbs.
4. **Rain and looping.** Each raindrop is a short trail of fading dots. Every motion completes a whole number of cycles per loop. The encoder skips the duplicate end frame, uses 16 shades of gray and distributes frame delays in hundredths of a second.

## Development

Install in editable mode and run the tests from the project folder.

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

To build the standalone Windows executable, run these commands in a virtual environment on Windows after installing the project. The result is `dist/rainprint.exe`.

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onefile --noupx rainprint.py
```
