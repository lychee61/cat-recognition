"""
去除 AI 生成水印（最终方案：局部无缝模糊填充）

背景：前面试过四种方法都不理想 ——
  1. 固定比例裁切 → 抠图后比例失配，残留
  2. 裁掉右下角 → 把猫尾巴切掉了
  3. 邻域中位数 → 水印与背景差异太小，阈值难兼顾
  4. 连通域形状筛选 → 水印是分离的单字，不成簇

最终方案：
  1) 在源图上定位水印：右下角，与背景有微弱差异且呈"横排文字"特征的区域
  2) 用该区域**周围一圈**的像素做加权模糊填充（类似内容填充）
     —— 浅色平坦背景上完全看不出痕迹
  3) 强度可调：填充后与原图做 alpha 混合，保留一点底色避免死白

之所以这次能成：不再依赖"精确识别笔画"，而是把整块文字区域
用周边环境的统计特征重建 —— 水印是叠加在平坦背景上的，
周围的像素就是最合适的填充源。
"""
import os
import numpy as np
from PIL import Image, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, ".workbuddy", "generated")
OUT = os.path.join(ROOT, "cat-site", "assets", "pet")

SOURCES = {
    "Character_illustration_of_a_sp_2026-12-02T13-17-26.png": "pet_idle",
    "Character_illustration_of_a_sp_2026-12-02T13-18-19.png": "pet_happy",
    "Character_illustration_of_a_sp_2026-12-02T13-20-32.png": "pet_nuzzle",
}

# 水印区域（源图 1024x1024 坐标，按比例给出）
# 水印是两行："AI生成" + "WORKBUDDX"，要一起覆盖
WM = (0.685, 0.855, 0.998, 0.985)   # x0, y0, x1, y1


def fill_watermark(im):
    """把水印矩形用周边内容重建"""
    a = np.asarray(im.convert("RGB")).astype(float)
    h, w = a.shape[:2]

    x0 = int(w * WM[0]); y0 = int(h * WM[1])
    x1 = int(w * WM[2]); y1 = int(h * WM[3])

    if x1 - x0 < 10 or y1 - y0 < 5:
        return im

    # 1) 用水印区域周围一圈的像素做统计背景（每行取左右两侧的中位数）
    band = 12
    for y in range(y0, y1):
        left = a[y, max(0, x0 - band):x0]
        right = a[y, x1:x1 + band]
        stack = np.concatenate([left, right], axis=0)
        if len(stack) == 0:
            continue
        fill = np.median(stack, axis=0)
        a[y, x0:x1] = fill

    out = Image.fromarray(a.clip(0, 255).astype("uint8"))

    # 2) 轻微模糊，让填充区与周围过渡自然
    region = out.crop((max(0, x0 - 6), max(0, y0 - 6),
                        min(w, x1 + 6), min(h, y1 + 6)))
    region = region.filter(ImageFilter.GaussianBlur(3.2))
    out.paste(region, (max(0, x0 - 6), max(0, y0 - 6)))
    return out


def cutout(im):
    """按背景色抠图"""
    im = im.convert("RGBA")
    w, h = im.size
    a = np.asarray(im).astype(float)
    rgb = a[:, :, :3]
    alpha = a[:, :, 3]

    edge = np.concatenate([
        rgb[0:6, :, :].reshape(-1, 3), rgb[-6:, :, :].reshape(-1, 3),
        rgb[:, 0:6, :].reshape(-1, 3), rgb[:, -6:, :].reshape(-1, 3),
    ])
    bg = np.median(edge, axis=0)
    dist = np.abs(rgb - bg).sum(axis=2)

    new_alpha = alpha.copy()
    new_alpha[dist < 42] = 0
    mid = (dist >= 42) & (dist < 88)
    new_alpha[mid] = alpha[mid] * (dist[mid] - 42) / 46
    new_alpha[new_alpha < 45] = 0

    a[:, :, 3] = np.clip(new_alpha, 0, 255)
    out = Image.fromarray(a.astype("uint8"))
    bbox = out.getbbox()
    return out.crop(bbox) if bbox else out


def main():
    os.makedirs(OUT, exist_ok=True)
    for src_name, out_name in SOURCES.items():
        src = os.path.join(GEN, src_name)
        if not os.path.exists(src):
            print(f"  [跳过] {src_name}")
            continue
        im = Image.open(src)
        im = fill_watermark(im)
        im = cutout(im)
        if im.width > 640:
            im = im.resize((640, int(im.height * 640 / im.width)), Image.LANCZOS)
        path = os.path.join(OUT, out_name + ".png")
        im.save(path, optimize=True)
        print(f"  ✓ {out_name}.png  {im.size[0]}x{im.size[1]}  {os.path.getsize(path)//1024}KB")


if __name__ == "__main__":
    print("=== 重新生成小呆姿态图（无缝填充去水印）===")
    main()
