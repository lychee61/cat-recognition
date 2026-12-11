"""
处理小呆的各姿态插画：去水印 → 抠背景 → 输出到 assets/pet/
用法：python backend/prepare_pet.py
"""
import os
import numpy as np
from PIL import Image, ImageFilter

GEN = ".workbuddy/generated"
OUT = "cat-site/assets/pet"
os.makedirs(OUT, exist_ok=True)

# 生成的文件 → 输出名
SOURCES = {
    "A_single_orange_tabby_cat_char_2026-12-02T12-55-50.png": "pet_idle",
    "A_single_orange_tabby_cat_with_2026-12-02T12-57-33.png": "pet_happy",
    "A_single_orange_tabby_cat_nuzz_2026-12-02T12-57-58.png": "pet_nuzzle",
}


def remove_watermark(im):
    """去掉右下角的 AI 生成水印"""
    a = np.asarray(im.convert("RGB")).astype(float)
    h, w = a.shape[:2]
    x0, y0 = int(w * 0.76), int(h * 0.925)
    if y0 - 14 < 0 or x0 >= w:
        return im
    rows = a[max(0, y0 - 14):y0 - 2, x0:]
    if len(rows) == 0:
        return im
    for i in range(y0, h):
        a[i, x0:] = rows[-1]
    out = Image.fromarray(a.clip(0, 255).astype('uint8'))
    return out.filter(ImageFilter.GaussianBlur(1.0))


def cutout(im):
    """按背景色抠图，返回带 alpha 的图"""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()
    # 背景色取左上角一小块的众数
    samples = [px[x, y][:3] for x in range(0, 40, 8) for y in range(0, 40, 8)]
    bg = tuple(int(sum(c[i] for c in samples) / len(samples)) for i in range(3))

    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            d = abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2])
            if d < 26:
                px[x, y] = (r, g, b, 0)
            elif d < 62:
                px[x, y] = (r, g, b, int(255 * (d - 26) / 36))
    bbox = im.getbbox()
    return im.crop(bbox) if bbox else im


def main():
    for src_name, out_name in SOURCES.items():
        src = os.path.join(GEN, src_name)
        if not os.path.exists(src):
            print(f"  [跳过] 找不到 {src}")
            continue
        im = Image.open(src)
        im = remove_watermark(im)
        im = cutout(im)
        path = os.path.join(OUT, f"{out_name}.png")
        im.save(path)
        print(f"  {out_name}: {im.size[0]}x{im.size[1]} → {path}")


if __name__ == "__main__":
    main()
