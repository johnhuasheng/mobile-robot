# -*- coding: utf-8 -*-
"""论文图11：由 Velxio 画布截图（velxio仿真/circuit_v2_full.png，只读）生成 figures/fig_velxio.png。
遮去主控板上的品牌字样并改标“主控板”，在空白处加注主要元件名称（截图中原有元件文字过小）。"""
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
P04 = os.path.dirname(HERE)
SRC = os.path.join(P04, "velxio仿真", "circuit_v2_full.png")
OUT = os.path.join(P04, "figures", "fig_velxio.png")
TOP = 64  # 顶部加一条底色带，用于标注电机

src = Image.open(SRC).convert("RGB")
W, H = src.size
bg = src.getpixel((700, 120))  # 画布底色
im = Image.new("RGB", (W, H + TOP), bg)
im.paste(src, (0, TOP))
d = ImageDraw.Draw(im)
zh = lambda s: ImageFont.truetype("C:/Windows/Fonts/simsun.ttc", s)


def label(xy, text, size=44, fill=(255, 255, 255), anchor="mm"):
    d.text(xy, text, font=zh(size), fill=fill, anchor=anchor, stroke_width=1, stroke_fill=fill)


# 主控板上的品牌字样：用板面颜色覆盖后标注“主控板”
blue = src.getpixel((322, 526))
d.rectangle([332, 505 + TOP, 500, 548 + TOP], fill=blue)
label((416, 527 + TOP), "主控板", 46)
# 其余元件
label((933, 205 + TOP), "电机驱动板1", 42)
label((933, 735 + TOP), "电机驱动板2", 42)
label((610, 800 + TOP), "超声波传感器", 42)
label((W - 10, TOP // 2 + 2), "减速电机+编码器×4", 38, anchor="rm")
im.save(OUT, dpi=(400, 400))
print("saved", OUT, im.size)
