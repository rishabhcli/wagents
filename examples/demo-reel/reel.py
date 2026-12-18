# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow>=11", "imageio-ffmpeg>=0.5"]
# ///
"""uv run reel.py --title "My demo" --credits "Built by Sam" --slide screen.png "What changed" """

import argparse
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont, ImageOps

INK = "#091519"
WHITE = "#f0f6f3"
LIME = "#c2fa44"
GRAY = "#a9c3c4"


def font(size):
    for path in ("Arial Bold.ttf", "DejaVuSans-Bold.ttf", "arialbd.ttf"):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    return ImageFont.load_default(size=size)


def label(draw, text, box, size, color):
    x, y, width, height = box
    for scale in range(size, 13, -2):
        face = font(scale)
        lines = [""]
        for word in text.split():
            candidate = (lines[-1] + " " + word).strip()
            if face.getlength(candidate) > width:
                lines.append(word)
            else:
                lines[-1] = candidate
        content = "\n".join(lines)
        left, top, right, bottom = draw.multiline_textbbox((0, 0), content, font=face, spacing=8)
        if right - left <= width and bottom - top <= height:
            draw.multiline_text((x - left, y - top), content, font=face, fill=color, spacing=8)
            return
    raise ValueError("Shorten this label: " + text[:60])


def slide(args, index, path, caption):
    canvas = Image.new("RGB", (1920, 1080), INK)
    draw = ImageDraw.Draw(canvas)
    count = len(args.slide)
    draw.polygon([(76, 100), (100, 54), (124, 100)], fill=LIME)
    label(draw, args.title, (148, 58, 1370, 54), 46, WHITE)
    label(draw, f"STEP {index:02} / {count:02}", (1590, 66, 252, 40), 30, LIME)
    draw.line((76, 146, 1844, 146), fill="#32474c", width=2)
    with Image.open(path) as src:
        shot = ImageOps.exif_transpose(src).convert("RGBA")
    portrait = shot.width < shot.height * 1.25
    if portrait:
        frame = (880, 190, 964, 744)
        text_box = (76, 310, 730, 570)
    else:
        frame = (76, 172, 1768, 650)
        text_box = (76, 848, 1768, 105)
    x, y, w, h = frame
    draw.rounded_rectangle((x, y, x + w, y + h), radius=28, fill="#15272e")
    shot = ImageOps.contain(shot, (w - 32, h - 32), Image.Resampling.LANCZOS)
    canvas.paste(shot, (x + (w - shot.width) // 2, y + (h - shot.height) // 2), shot)
    label(draw, caption, text_box, 76 if portrait else 52, WHITE)
    label(draw, args.credits, (76, 980, 1768, 42), 28, GRAY)
    draw.rectangle((0, 1068, round(1920 * index / count) - 1, 1079), fill=LIME)
    return canvas


def main():
    parser = argparse.ArgumentParser(description="Make a captioned 1080p MP4 from local screenshots.")
    parser.add_argument("--slide", action="append", nargs=2, required=True, metavar=("IMAGE", "CAPTION"))
    parser.add_argument("--title", required=True)
    parser.add_argument("--credits", required=True)
    parser.add_argument("--seconds", type=int, choices=range(2, 61), default=5, metavar="2..60")
    parser.add_argument("--audio", type=Path, help="Optional local narration or soundtrack")
    parser.add_argument("--out", type=Path, default=Path("demo.mp4"))
    args = parser.parse_args()
    if args.out.suffix.lower() != ".mp4" or args.out.exists():
        parser.error("Choose a new .mp4 output path")
    total = len(args.slide) * args.seconds
    with tempfile.TemporaryDirectory() as tmp:
        for index, (path, caption) in enumerate(args.slide, 1):
            slide(args, index, path, caption).save(Path(tmp) / f"{index:04}.png")
        cmd = [
            imageio_ffmpeg.get_ffmpeg_exe(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-n",
            "-framerate",
            f"1/{args.seconds}",
            "-start_number",
            "1",
            "-i",
            str(Path(tmp) / "%04d.png"),
        ]
        if args.audio:
            cmd += [
                "-i",
                str(args.audio.resolve(strict=True)),
                "-map",
                "0:v",
                "-map",
                "1:a:0",
                "-af",
                "apad",
                "-c:a",
                "aac",
            ]
        cmd += [
            "-vf",
            f"fps=30,fade=in:d=0.25,fade=out:st={total - 0.35}:d=0.35",
            "-t",
            str(total),
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "17",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            str(args.out.resolve()),
        ]
        subprocess.run(cmd, check=True)  # noqa: S603 - bundled encoder, argument list without a shell
    print(f"Saved {args.out} ({total}s)")


if __name__ == "__main__":
    main()
