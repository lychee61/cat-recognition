"""
内大猫协 · 在线撸猫 —— 一键启动器

做四件事：
  1. 启动后端模型服务（5000）
  2. 启动网页服务器（8765）
  3. 打开浏览器，并自动授予摄像头权限
  4. 打印所有可访问地址

用法：
  python backend/start.py            # 正常启动（前台显示日志）
  python backend/start.py --silent   # 静默启动（无控制台窗口，用 VBS 包装时用）
  python backend/start.py 8765 5000 # 指定端口
  python backend/start.py --stop     # 停止所有服务
  python backend/start.py --status   # 查看服务状态
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "cat-site")

# 子进程必须用「带控制台」的 python.exe，不能用 sys.executable。
# 原因：桌面快捷方式通过 pythonw.exe 启动本脚本（无窗口），
# 此时 sys.executable == pythonw.exe，若拿它去启动 serve.py，
# serve.py 里的 print() 会因无 stdout 而抛 OSError，进程直接退出（码 1）。
def _console_python():
    """找到带控制台的 python.exe（优先与当前解释器同目录的 python.exe）"""
    import shutil
    exe = sys.executable or ""
    cand = os.path.join(os.path.dirname(exe), "python.exe")
    if os.path.exists(cand):
        return cand
    found = shutil.which("python") or shutil.which("python3")
    if found:
        return found
    return exe


PY = _console_python()


def _find_node():
    """找 Node.js（可选依赖）

    摄像头自动授权需要用 Node 跑 grant_camera.js。
    别人的机器上可能没有 Node，也可能装在别处 —— 所以动态查找，
    找不到就返回 None，授权步骤降级为提示用户手动点「允许」。
    （早期版本硬编码了本机路径，换机器就失效。）
    """
    import shutil
    found = shutil.which("node") or shutil.which("node.exe")
    if found:
        return found
    # 常见安装位置兜底
    for p in (r"C:\Program Files\nodejs\node.exe",
              r"C:\Program Files (x86)\nodejs\node.exe"):
        if os.path.exists(p):
            return p
    return None


NODE = _find_node()
CDP_PORT = 9222

EDGE_CANDIDATES = [
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
]


def safe_print(msg):
    """兼容 pythonw.exe（无 stdout）的打印

    桌面快捷方式用的是 pythonw.exe，它没有有效的 stdout，
    直接 print 会抛 OSError 导致整个脚本崩溃。
    """
    try:
        print(msg)
    except Exception:
        pass


def safe_input(prompt=""):
    """兼容 pythonw.exe 的 input（无控制台时直接返回空）"""
    try:
        return input(prompt)
    except Exception:
        return ""


def wait_http(url, timeout=30):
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


def find_browser():
    for p in EDGE_CANDIDATES:
        if os.path.exists(p):
            return p
    return None


def start_bg(args, name, cwd=None, silent=False, gui=False):
    """后台启动一个进程

    gui=True 时不能用 CREATE_NO_WINDOW（0x08000000）——
    那是给控制台程序用的，套在 GUI 程序（如 Edge）上会导致启动失败。
    """
    flags = 0
    if os.name == "nt" and not gui:
        flags = 0x08000000   # CREATE_NO_WINDOW
    kwargs = dict(cwd=cwd or ROOT,
                  stdout=subprocess.DEVNULL,
                  stderr=subprocess.DEVNULL)
    if flags:
        kwargs["creationflags"] = flags
    return subprocess.Popen(args, **kwargs)


def grant_camera(node_exe, origin):
    """通过 CDP 预授权摄像头权限"""
    if not node_exe or not os.path.exists(node_exe):
        return False, "未找到 Node，跳过自动授权"
    script = os.path.join(ROOT, "backend", "grant_camera.js")
    try:
        r = subprocess.run([node_exe, script, origin, str(CDP_PORT)],
                           capture_output=True, text=True, timeout=30)
        out = (r.stdout or "").strip()
        if r.returncode == 0:
            return True, out
        return False, out or (r.stderr or "").strip()[:120]
    except Exception as e:
        return False, str(e)[:120]


def stop_services():
    """结束占用 8765 / 5000 的进程

    注意：Windows 下 netstat/taskkill 输出是 GBK 编码，
    用 text=True（默认 utf-8）解码会抛 UnicodeDecodeError。
    这里统一用 errors='replace' 兜住。
    """
    stopped = 0
    for port in ("8765", "5000"):
        try:
            out = subprocess.run(
                ["netstat", "-ano"], capture_output=True, timeout=15)
            text = out.stdout.decode("gbk", errors="replace")
            for line in text.splitlines():
                if ":" + port in line and "LISTENING" in line:
                    pid = line.split()[-1]
                    if pid.isdigit():
                        subprocess.run(["taskkill", "/F", "/PID", pid],
                                       capture_output=True, timeout=15)
                        stopped += 1
        except Exception:
            pass
    return stopped


def show_status(web_port, api_port):
    web = wait_http("http://localhost:%d/index.html" % web_port, 2)
    api = wait_http("http://localhost:%d/health" % api_port, 2)
    safe_print("  网页服务 (8765): " + ("运行中" if web else "未运行"))
    safe_print("  后端服务 (5000): " + ("运行中" if api else "未运行"))
    return web and api


def main():
    args = sys.argv[1:]

    if "--stop" in args:
        n = stop_services()
        safe_print("已停止 %d 个服务进程" % n)
        return

    if "--status" in args:
        show_status(8765, 5000)
        return

    silent = "--silent" in args
    # --log <path>：把启动过程写进日志文件，方便排障
    log_path = None
    if "--log" in args:
        i = args.index("--log")
        if i + 1 < len(args):
            log_path = args[i + 1]

    def say(msg):
        """输出到 stdout；--log 时同时追加到文件

        注意：桌面快捷方式用的是 pythonw.exe（无窗口版），
        它没有有效的 stdout —— 直接 print() 会抛
        "OSError: [Errno 22] Invalid argument" 导致脚本崩溃。
        所以这里必须容错：stdout 不可用就只写文件。
        """
        try:
            print(msg)
        except Exception:
            pass                      # pythonw 环境下没有 stdout，忽略
        if log_path:
            try:
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(time.strftime("%H:%M:%S ") + msg + "\n")
            except Exception:
                pass

    ports = [a for a in args if a.isdigit()]
    web_port = int(ports[0]) if len(ports) > 0 else 8765
    api_port = int(ports[1]) if len(ports) > 1 else 5000
    origin = "http://localhost:%d" % web_port

    if not silent:
        say("=" * 58)
        say("   内大猫协 · 在线撸猫")
        say("=" * 58)
        say("")

    # --- 后端 ---
    if wait_http("http://localhost:%d/health" % api_port, 3):
        if not silent:
            say("  [1/3] 模型服务已在运行")
    else:
        if not silent:
            say("  [1/3] 启动模型服务...")
        # 工作目录必须是 cat-site/，因为 app.py 用相对路径找 model.pth 和 dataset/
        start_bg([PY, "-u", "backend/app.py"], "api", cwd=SITE, silent=silent)
        if not wait_http("http://localhost:%d/health" % api_port, 120):
            say("        x 模型服务启动失败。检查 backend/model.pth 是否存在。")
            if not silent:
                safe_input("\n按回车退出...")
            return
        if not silent:
            say("        v 模型服务就绪")

    # --- 网页 ---
    if wait_http("http://localhost:%d/index.html" % web_port, 3):
        if not silent:
            say("  [2/3] 网页服务已在运行")
    else:
        if not silent:
            say("  [2/3] 启动网页服务...")
        say("  [2/3] 启动网页服务... cwd=%s" % ROOT)
        proc = start_bg([PY, "-u", "backend/serve.py", str(web_port)], "web",
                        cwd=ROOT, silent=silent)
        say("  [2/3] serve.py 进程 pid=%s" % proc.pid)
        ok_web = wait_http("http://localhost:%d/index.html" % web_port, 30)
        if not ok_web:
            # 诊断：进程是否已退出、端口是否被占用
            poll = proc.poll()
            say("        x 网页服务启动失败（进程退出码=%s）" % poll)
            if poll is not None:
                say("        ! serve.py 启动即退出，可能是端口被占用或路径问题")
                # 端口占用检测
                try:
                    net = subprocess.run(["netstat", "-ano"], capture_output=True)
                    for line in net.stdout.decode("gbk", errors="replace").splitlines():
                        if ":%d" % web_port in line and "LISTENING" in line:
                            say("        ! 端口被占用: " + line.strip())
                except Exception:
                    pass
            say("        ! 尝试用绝对路径重试...")
            start_bg([PY, "-u", os.path.join(ROOT, "backend", "serve.py"), str(web_port)],
                     "web2", cwd=SITE, silent=silent)
            ok_web = wait_http("http://localhost:%d/index.html" % web_port, 20)
            if ok_web:
                say("        v 网页服务就绪（重试成功）")
            else:
                say("        x 重试后仍失败，请查看 start.log")
                if not silent:
                    safe_input("\n按回车退出...")
                return
        else:
            if not silent:
                say("        v 网页服务就绪")

    # --- 浏览器 ---
    browser = find_browser()
    if not browser:
        if not silent:
            say("  [3/3] 未找到 Edge/Chrome，请手动打开下面的地址")
    else:
        if not silent:
            say("  [3/3] 打开浏览器并授权摄像头...")
        profile = os.path.join(ROOT, ".workbuddy", "edge-profile")
        os.makedirs(profile, exist_ok=True)
        start_bg([
            browser,
            "--remote-debugging-port=%d" % CDP_PORT,
            "--user-data-dir=%s" % profile,
            origin,
        ], "browser", silent=silent, gui=True)
        time.sleep(5)
        ok, msg = grant_camera(NODE, origin)
        if not silent:
            if ok:
                say("        v " + msg)
            else:
                say("        ! 自动授权未成功：" + msg)
                say("          首次使用请点地址栏左侧摄像头图标 -> 选「允许」")

    if silent:
        if log_path:
            try:
                with open(log_path, "a", encoding="utf-8") as f:
                    f.write(time.strftime("%H:%M:%S ") + "启动完成 -> " + origin + "\n")
            except Exception:
                pass
        return

    safe_print("")
    safe_print("=" * 58)
    safe_print("   网站首页    " + origin)
    safe_print("   猫咪图鉴    %s/cats.html" % origin)
    safe_print("   摄像头诊断  %s/camera-test.html" % origin)
    safe_print("   后端状态    http://localhost:%d" % api_port)
    safe_print("=" * 58)
    safe_print("")
    safe_print("   两个服务会在后台保持运行。关掉这个窗口不会停止它们。")
    safe_print("   需要停止时：python backend/start.py --stop")
    safe_print("")

    try:
        safe_input("   按回车键关闭此窗口（服务仍在后台运行）...")
    except EOFError:
        pass


if __name__ == "__main__":
    main()
