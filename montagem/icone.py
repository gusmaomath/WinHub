"""Gera o .ico do programa: python icone.py saida.ico"""
import sys

from PIL import Image, ImageDraw

img = Image.new("RGBA", (256, 256), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
for x, y in ((24, 24), (140, 24), (24, 140), (140, 140)):
    cor = (255, 91, 53, 255) if (x, y) == (140, 140) else (0, 167, 153, 255)  # verde-água e brasa
    d.rounded_rectangle((x, y, x + 92, y + 92), radius=24, fill=cor)
img.save(sys.argv[1])
