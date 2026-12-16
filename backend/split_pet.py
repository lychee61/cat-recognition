"""
把小呆角色图切分成可独立运动的部件（耳朵 / 头 / 身体 / 尾巴），供 CSS 动画使用
用法：python backend/split_pet.py
产出：cat-site/assets/pet/ 下的各部件 PNG
"""
import os
from PIL import Image

SRC = "cat-site/assets/pet/_src_clean.png"
OUT = "cat-site/assets/pet"

# 部件在原图中的相对区域 (x, y, w, h)
PARTS = {
    "ear_left":   (0.255, 0.075, 0.175, 0.150),
    "ear_right":  (0.545, 0.085, 0.180, 0.155),
    "head":       (0.215, 0.095, 0.530, 0.440),
    "body":       (0.235, 0.410, 0.530, 0.510),
    "tail_left":  (0.150, 0.570, 0.215, 0.330),
    "tail_right": (0.615, 0.590, 0.230, 0.330),
}


def main():
    if not os.path.exists(SRC):
        raise SystemExit(f"找不到源图 {SRC}")
    os.makedirs(OUT, exist_ok=True)

    im = Image.open(SRC).convert("RGBA")
    w, h = im.size
    px = im.load()

    # 背景色采样（右上角空白处）
    bg = px[w - 20, 20][:3]

    for name, (rx, ry, rw, rh) in PARTS.items():
        x0, y0 = int(rx * w), int(ry * h)
        x1, y1 = int((rx + rw) * w), int((ry + rh) * h)
        part = im.crop((x0, y0, x1, y1)).copy()
        p = part.load()
        pw, ph = part.size

        # 逐像素做背景抠图：与背景色接近的像素设为透明
        for y in range(ph):
            for x in range(pw):
                r, g, b, a = p[x, y]
                # 与背景色的差异
                d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
                # 边缘柔化：差异越小越透明
                if d < 30:
                    p[x, y] = (r, g, b, 0)
                elif d < 70:
                    alpha = int(255 * (d - 30) / 40)
                    p[x, y] = (r, g, b, min(a, alpha))

        # 裁掉四周全透明的边，减少空白
        bbox = part.getbbox()
        if bbox:
            part = part.crop(bbox)

        path = os.path.join(OUT, f"{name}.png")
        part.save(path)
        print(f"  {name}: {part.size[0]}x{part.size[1]} → {path}")

    # 同时导出一张完整的去背景版，作为兜底静态图
    full = im.copy()
    p = full.load()
    for y in range(h):
        for x in range(w):
            r, g, b, a = p[x, y]
            d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
            if d < 30:
                p[x, y] = (r, g, b, 0)
            elif d < 70:
                p[x, y] = (r, g, b, int(255 * (d - 30) / 40))
    bbox = full.getbbox()
    if bbox:
        full = full.crop(bbox)
    full.save(os.path.join(OUT, "pet_full.png"))
    print(f"  pet_full: {full.size[0]}x{full.size[1]}")


if __name__ == "__main__":
    main()
