"""
MediaPipe wasm 资源本地化下载器
背景：curl 下载大文件常被截断，导致 WebAssembly.instantiate 报
      "section extends past end of the module"。
做法：urllib 单次完整下载 + 字节数校验 + wasm magic 头校验 + 断点重试。
"""
import os
import time
import urllib.request

BASE = "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
DST = "cat-site/assets/mediapipe"

# 官方包内各文件的正确字节数（来自 CDN 的 Content-Length，用于完整性校验）
EXPECTED = {
    "vision_wasm_internal.js": 209826,
    "vision_wasm_internal.wasm": 9423986,
    "vision_wasm_nosimd_internal.js": 209735,
    "vision_wasm_nosimd_internal.wasm": 9294247,
}

os.makedirs(DST, exist_ok=True)


def valid(path, name):
    """校验：大小接近预期 + wasm 文件头为 \\0asm"""
    if not os.path.exists(path):
        return False, "文件不存在"
    size = os.path.getsize(path)
    exp = EXPECTED.get(name)
    if exp and abs(size - exp) > 1024:
        return False, "大小不符 (实际 %d / 预期 %d)" % (size, exp)
    if name.endswith(".wasm"):
        with open(path, "rb") as f:
            if f.read(4) != b"\x00asm":
                return False, "wasm 头损坏"
    return True, "%d bytes" % size


def download(name, tries=8, save_as=None):
    path = os.path.join(DST, save_as or name)
    ok, msg = valid(path, name)
    if ok:
        print("  [跳过] %-32s %s" % (name, msg))
        return True

    url = "%s/%s" % (BASE, name)
    best = 0
    for attempt in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if len(data) > best:
                with open(path, "wb") as f:
                    f.write(data)
                best = len(data)
            ok, msg = valid(path, name)
            print("  第%d次: %d bytes -> %s" % (attempt, len(data), msg))
            if ok:
                return True
        except Exception as e:
            print("  第%d次失败: %s" % (attempt, e))
        time.sleep(2)
    return False


if __name__ == "__main__":
    print("=== MediaPipe wasm 本地化下载 ===")
    all_ok = True
    for name in EXPECTED:
        print("\n[%s]" % name)
        if not download(name):
            all_ok = False

    # vision_bundle.mjs 在浏览器里用 .js 扩展名加载：
    # Python http.server 不认识 .mjs，会返回 text/plain，浏览器拒绝加载 ES 模块
    print("\n[vision_bundle.mjs → .js]")
    if not download("vision_bundle.mjs", save_as="vision_bundle.js"):
        all_ok = False

    print("\n" + "=" * 50)
    print("全部完整" if all_ok else "仍有文件不完整")
    for name in EXPECTED:
        ok, msg = valid(os.path.join(DST, name), name)
        print("  %-32s %s  %s" % (name, "OK " if ok else "BAD", msg))
    ok, msg = valid(os.path.join(DST, "vision_bundle.js"), "vision_bundle.mjs")
    print("  %-32s %s  %s" % ("vision_bundle.js", "OK " if ok else "BAD", msg))
