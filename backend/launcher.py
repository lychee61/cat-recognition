"""
内大猫协 · 在线撸猫 —— 打包版启动器

用途：作为 PyInstaller 的入口，把「模型服务 + 网页服务 + 浏览器」打包进单个 exe。

打包后与开发环境的关键区别：
  1. __file__ 指向 exe 内部（临时解压目录），资源要用 sys._MEIPASS 定位
  2. 用户的 exe 可能放在任意目录，不能假设工作目录
  3. 没有 Python 解释器，不能再 subprocess 启动 python 脚本
     → 改为在同一个进程里用线程跑 Flask 和 HTTP 服务
  4. 没有 Node.js，摄像头自动授权不可用 → 提示用户手动点「允许」

用法：
  python backend/launcher.py          # 开发环境也能跑（等价于 start.py）
  打包后双击 exe 即可
"""
import os
import sys
import threading
import time
import webbrowser

# ---------- 定位资源目录 ----------
# PyInstaller 打包后，资源被解压到 sys._MEIPASS 指向的临时目录
if getattr(sys, "frozen", False):
    BUNDLE = sys._MEIPASS                  # exe 内部资源
    EXE_DIR = os.path.dirname(sys.executable)   # exe 所在目录
else:
    BUNDLE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "cat-site")
    EXE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

WEB_PORT = 8765
API_PORT = 5000


def log(msg):
    """打包后没有控制台，输出到文件方便排查"""
    line = time.strftime("%H:%M:%S ") + str(msg)
    try:
        print(line)
    except Exception:
        pass
    try:
        with open(os.path.join(EXE_DIR, "cat-site.log"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def _load_module_from_file(mod_name, file_path):
    """按文件路径显式加载模块

    为什么不用普通 import：
      打包后 PyInstaller 的导入器（pyimod02_importers）处理
      sys.path 里「非标准位置」的模块时可能卡死，
      表现为 exe 启动后服务起不来、也没有异常日志。
      用 importlib 显式指定文件路径可以绕开这个问题。
    """
    import importlib.util
    spec = importlib.util.spec_from_file_location(mod_name, file_path)
    if spec is None or spec.loader is None:
        raise ImportError("无法加载 %s" % file_path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def start_api():
    """在子线程里跑 Flask 模型服务

    异常必须捕获并写日志 —— 打包后线程里的异常默认静默消失，
    会表现为「exe 启动了但服务没起来」，极难排查。
    """
    try:
        # 把资源路径注入给 app.py
        os.environ["CAT_SITE_BUNDLE"] = BUNDLE
        os.environ["CAT_SITE_ROOT"] = os.path.join(BUNDLE, "cat-site", "backend")
        os.environ["CAT_SITE_DATASET"] = os.path.join(BUNDLE, "cat-site", "dataset")

        app_py = os.path.join(BUNDLE, "cat-site", "backend", "app.py")
        log("加载模型服务: " + app_py)
        flask_app = _load_module_from_file("cat_app", app_py)

        log("模型加载完成，类别: %s" % getattr(flask_app, "classes", "?"))
        # 关掉 debug（打包后开 debug 会出乱码且拖慢速度）
        flask_app.app.run(host="127.0.0.1", port=API_PORT, debug=False,
                          use_reloader=False, threaded=True)
    except Exception as e:
        import traceback
        log("模型服务异常: %s: %s" % (type(e).__name__, e))
        for line in traceback.format_exc().splitlines():
            log("  " + line)


def start_web():
    """在子线程里跑静态网页服务"""
    try:
        os.environ["CAT_SITE_WEB_ROOT"] = os.path.join(BUNDLE, "cat-site")
        serve_py = os.path.join(BUNDLE, "cat-site", "backend", "serve.py")
        log("加载网页服务: " + serve_py)
        serve = _load_module_from_file("cat_serve", serve_py)

        from http.server import ThreadingHTTPServer
        srv = ThreadingHTTPServer(("127.0.0.1", WEB_PORT), serve.Handler)
        log("网页服务监听 %d，根目录 %s" % (WEB_PORT, serve.ROOT))
        srv.serve_forever()
    except Exception as e:
        import traceback
        log("网页服务异常: %s: %s" % (type(e).__name__, e))
        for line in traceback.format_exc().splitlines():
            log("  " + line)


def wait_http(url, timeout=90):
    import urllib.request
    end = time.time() + timeout
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(1)
    return False


def main():
    log("=" * 50)
    log("内大猫协 · 在线撸猫（打包版）")
    log("=" * 50)
    log("资源目录: " + BUNDLE)
    log("exe 目录: " + EXE_DIR)

    # 模型服务
    t1 = threading.Thread(target=start_api, daemon=True)
    t1.start()
    if not wait_http("http://127.0.0.1:%d/health" % API_PORT, 120):
        log("模型服务启动失败")
        return
    log("模型服务就绪  http://127.0.0.1:%d" % API_PORT)

    # 网页服务
    t2 = threading.Thread(target=start_web, daemon=True)
    t2.start()
    if not wait_http("http://127.0.0.1:%d/index.html" % WEB_PORT, 60):
        log("网页服务启动失败")
        return
    log("网页服务就绪  http://127.0.0.1:%d" % WEB_PORT)

    url = "http://localhost:%d" % WEB_PORT
    log("打开浏览器: " + url)
    try:
        webbrowser.open(url)
    except Exception as e:
        log("自动打开浏览器失败: %s" % e)

    log("")
    log("服务运行中，关闭本窗口即可停止。")
    log("摄像头首次使用需点地址栏左侧图标 → 选「允许」")

    # 保持主线程存活
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log("用户中断，退出")


if __name__ == "__main__":
    main()
