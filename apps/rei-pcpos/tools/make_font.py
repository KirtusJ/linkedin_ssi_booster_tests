#!/usr/bin/env python3
"""Regenerate the bundled printable-ASCII bitmap from DejaVu Sans Mono.

Optional developer helper; requires Pillow. The guest only reads compiled bytes.
Keep native/assets/FONT_LICENSE.txt with the bitmap.
"""
import argparse
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("font", type=Path, help="DejaVuSansMono.ttf")
parser.add_argument("output", type=Path)
args = parser.parse_args()
font = ImageFont.truetype(str(args.font), 18)
output = bytearray()
for code in range(32, 127):
    image = Image.new("L", (11, 22))
    ImageDraw.Draw(image).text((0, -1), chr(code), font=font, fill=255)
    output.extend(image.tobytes())
assert len(output) == 95 * 11 * 22
args.output.write_bytes(output)
