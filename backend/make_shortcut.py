"""
在桌面创建「内大猫协 · 在线撸猫」快捷方式

指向 start.py 的静默模式：双击 → 起服务 → 开浏览器 → 授权摄像头，
不经过 .bat（避免 cmd 编码问题），也不弹控制台窗口。

用法：python backend/make_shortcut.py
"""
import os
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = "C:\\Users\\86158\\.workbuddy\\binaries\\python\\versions\\3.13.12\\python.exe"
SCRIPT = os.path.join(ROOT, "backend", "start.py")
LOG = os.path.join(ROOT, "start.log")
DESKTOP = os.path.join(os.path.expanduser("~"), "Desktop")
LNK = os.path.join(DESKTOP, "内大猫协 · 在线撸猫.lnk")

if not os.path.exists(PY):
    raise SystemExit("找不到 Python：" + PY)

# 用 pythonw.exe（无窗口版）执行，避免弹黑框
PYW = PY.replace("python.exe", "pythonw.exe")
target = PYW if os.path.exists(PYW) else PY

ps = r'''
$ws = New-Object -ComObject WScript.Shell
$sc = $ws.CreateShortcut("%s")
$sc.TargetPath = "%s"
$sc.Arguments = '-u "%s" --silent --log "%s"'
$sc.WorkingDirectory = "%s"
$sc.Description = "启动内大猫协在线撸猫网站"
$sc.IconLocation = "shell32.dll,21"
$sc.WindowStyle = 7
$sc.Save()
''' % (LNK.replace("\\", "\\\\"),
       target.replace("\\", "\\\\"),
       SCRIPT.replace("\\", "\\\\"),
       LOG.replace("\\", "\\\\"),
       ROOT.replace("\\", "\\\\"))

r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)
err = (r.stderr or b"").decode("gbk", errors="replace")
if r.returncode != 0:
    print("创建失败：", err.strip()[:300])
else:
    print("已创建桌面快捷方式：", LNK)
    print("  目标：", target)
    print("  参数：-u \"%s\" --silent --log ..." % SCRIPT)
    print("  存在：", os.path.exists(LNK))
