# Rainprint · 雨印

把照片、插画或透明 PNG 转成黑底白点的循环 GIF。雨丝沿斜线落下，主体微微闪动，下方的颗粒随风散开。支持批量处理，图片留在本机，无需 API 密钥。

| 静态原图 | 默认效果 · 3 秒循环 |
| :---: | :---: |
| ![月下撑伞人和群山](examples/moon.png) | ![点阵雨幕和风吹散的倒影](examples/moon.png.gif) |

## 试跑

准备 Python 3.10 或更新版本。在项目目录中安装，然后用自带的月夜示例试跑。

```sh
python -m pip install .
rainprint examples/moon.png
```

打开 `rainprint-out/moon.png.gif`。也可以用 `python -m rainprint` 代替 `rainprint`。Windows 用户若使用独立构建的可执行文件，可直接运行 `.\rainprint.exe`，跳过 Python 安装。

## 批量生成

```sh
rainprint "photos" -r -o "gifs"
```

加 `-r` 会保留子目录结构，例如 `photos/旅行/夜景.jpg` 输出到 `gifs/旅行/夜景.jpg.gif`。保留原扩展名，避免同名 JPG 和 PNG 互相覆盖。已有文件默认跳过，重新调参时可换输出目录，或加 `--overwrite` 覆盖成品。

支持 JPG、PNG、WebP、BMP、TIFF。自动校正 EXIF 方向，保留宽高比，小图不放大，透明区域按黑底处理。多帧输入仅使用第一帧。单张失败后继续处理下一张，退出码 0 表示全部完成或跳过，1 表示有文件失败，2 表示参数或输入路径有误。

## 调出你喜欢的质感

深色背景、亮色主体的图片最接近示例。白底线稿可用 `--invert` 反转明暗。照片暗部细节太少时，先试 `--gamma 0.95`。

```sh
# 更密的斜雨，更多颗粒沿风向飘散
rainprint examples/moon.png --rain 1.6 --angle 32 --drift 1.4 -o storm

# 只保留点阵闪动
rainprint examples/moon.png --rain 0 --drift 0 --flicker 0.8 -o shimmer

# 缩小文件，适合分享
rainprint examples/moon.png --size 360 --fps 15 --seconds 2 -o small
```

| 参数 | 默认值 | 范围与作用 |
| --- | ---: | --- |
| `--density` | 1 | 0–2.5，越高白点越密，0 只留雨 |
| `--gamma` | 1.35 | 0.2–4，越高暗部留黑越多 |
| `--flicker` | 0.55 | 0–1，控制点的亮度起伏 |
| `--rain` | 1 | 0–4，雨量，0 关闭 |
| `--angle` | 26 | −65° 至 65°，0 垂直，正值向右 |
| `--drift` | 0.85 | 0–3，画面下方的飘散强度，0 关闭 |
| `--seconds` | 3 | 0.5–10，单次循环时长 |
| `--fps` | 20 | 4–30，每秒帧数 |
| `--size` | 512 | 32–1280，限制最长边像素数 |
| `--seed` | 7 | 0–4294967295，换一个整数改变点和雨的分布 |

同时将闪动、雨量、飘散设为 0 可得到静态点阵。高分辨率、长时长和高帧率会一起增加内存及文件体积。处理整批图片前建议先试一张。

## 实现原理

1. **点阵**。把亮度映射成白点覆盖率。每次优先在周围较空的位置排点，再混入少量随机扰动，减少重复纹理。
2. **闪动**。白点各有初始相位和频率。亮度随时间改变，轮廓上的点保持原位。
3. **风散**。越靠近底部，越多点沿弯曲轨迹向右漂移。移动点淡出时，原位置逐渐恢复亮度。效果依赖画面位置和明暗，不做人物识别或肢体动画。
4. **雨幕与循环**。雨滴由一串渐暗的点构成。每层在一个周期内跑完整数次运动，采样时省去重复的末帧。GIF 使用 16 级灰度调色板，时间按百分之一秒分配。

## 本地开发

```sh
python -m pip install -e .
python -m unittest discover -s tests -v
```

Windows 下如需自行打包，可在独立 Python 环境中执行以下命令，成品位于 `dist/rainprint.exe`。

```powershell
python -m pip install pyinstaller
python -m PyInstaller --onefile --noupx rainprint.py
```
