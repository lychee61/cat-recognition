"""
清理宠物图右下角的 AI 生成水印残留

背景：水印是"AI生成 WORKBUDDX"这类半透明白字，抠图后残留为
      右下角淡淡的竖条纹（截图中放大可见）。
特点：笔画细长（宽度 2~8 像素）、成竖条状分布。
做法：
  1) 只在右下角区域（X>68%, Y>80%）操作，避免误伤猫身
  2) 用连通域分析找出"细长竖条"状的像素簇（宽 <= 12px 且高 >= 20px）
  3) 把这些簇的 alpha 归零；簇内用邻近像素做水平填充，避免留白边
"""
import os
import numpy as np
from PIL import Image

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "cat-site", "assets", "pet")


def find_components(mask):
    """4 邻域连通域标记，返回 (labels, count)"""
    h, w = mask.shape
    labels = np.zeros((h, w), dtype=np.int32)
    count = 0
    for y in range(h):
        for x in range(w):
            if not mask[y, x] or labels[y, x]:
                continue
            count += 1
            stack = [(y, x)]
            labels[y, x] = count
            while stack:
                cy, cx = stack.pop()
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = cy + dy, cx + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not labels[ny, nx]:
                        labels[ny, nx] = count
                        stack.append((ny, nx))
    return labels, count


def clean(path):
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    a = np.asarray(im).copy()
    alpha = a[:, :, 3]

    x0, y0 = int(w * 0.68), int(h * 0.80)
    region = alpha[y0:, x0:]
    if region.size == 0:
        return False

    # 只看有实质像素的部分
    mask = region > 25
    if not mask.any():
        return False

    labels, count = find_components(mask)
    removed = 0
    for cid in range(1, count + 1):
        comp = labels == cid
        ys, xs = np.nonzero(comp)
        if len(ys) < 30:
            continue
        cw = xs.max() - xs.min() + 1
        ch = ys.max() - ys.min() + 1
        # 竖条状：宽窄、够高
        if cw <= 14 and ch >= 18:
            alpha[y0:, x0:][comp] = 0
            removed += len(ys)

    a[:, :, 3] = alpha
    Image.fromarray(a).save(path)
    return removed


if __name__ == "__main__":
    for name in ["pet_idle.png", "pet_happy.png", "pet_nuzzle.png"]:
        p = os.path.join(ASSETS, name)
        if not os.path.exists(p):
            continue
        n = clean(p)
        im = Image.open(p).convert("RGBA")
        w, h = im.size
        a = np.asarray(im)
        reg = a[int(h * 0.85):, int(w * 0.72):, 3]
        print(f"  {name}: 清除 {n} 像素 | 右下角残留 {int((reg > 30).sum())}")
