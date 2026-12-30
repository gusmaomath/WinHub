"""Gera o .ico do programa: python icone.py saida.ico"""
import sys

from PIL import Image, ImageDraw

img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
for x, y in ((24, 24), (140, 24), (24, 140), (140, 140)):
    d.rounded_rectangle((x, y, x + 92, y + 92), radius=24, fill=(110, 139, 255, 255))
img.save(sys.argv[1])
