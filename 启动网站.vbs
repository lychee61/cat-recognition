' ==========================================================
'  内大猫协 · 在线撸猫 —— 桌面启动器（静默运行）
'  双击本文件即可：自动起服务 + 开浏览器 + 授权摄像头
'  不会弹出黑色命令行窗口
' ==========================================================
Option Explicit
Dim shell, fso, root, py, cmd, logFile, f
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

root = fso.GetParentFolderName(WScript.ScriptFullName)
logFile = root & "\start.log"

Sub Log(msg)
    On Error Resume Next
    Set f = fso.OpenTextFile(logFile, 8, True)
    f.WriteLine Now & "  " & msg
    f.Close
End Sub

Log "=== 启动器运行 ==="
Log "root = " & root

' ---- 定位 Python ----
py = "C:\Users\86158\.workbuddy\binaries\python\versions\3.13.12\python.exe"
If Not fso.FileExists(py) Then
    Log "托管 Python 不存在，尝试系统 Python"
    py = ""
    Dim exec
    Set exec = shell.Exec("cmd /c where python 2^>nul")
    Do Until exec.AtEndOfStream
        Dim line
        line = Trim(exec.ReadLine)
        If Len(line) > 0 And Left(line,2) <> "In" Then
            py = line
            Exit Do
        End If
    Loop
End If

If py = "" Then
    Log "错误：找不到 Python"
    MsgBox "找不到 Python 环境。" & vbCrLf & vbCrLf & _
           "请确认路径存在：" & vbCrLf & _
           "C:\Users\86158\.workbuddy\binaries\python\versions\3.13.12\python.exe", _
           vbExclamation, "内大猫协 · 在线撸猫"
    WScript.Quit 1
End If
Log "python = " & py

' ---- 启动服务（静默，日志写文件）----
cmd = """" & py & """ -u """ & root & "\backend\start.py" --silent --log """
Log "执行: " & cmd
shell.Run cmd, 0, False

' ---- 轮询等待网页服务 ----
Dim waited, ok, http
waited = 0
ok = False
Do While waited < 90
    WScript.Sleep 1000
    waited = waited + 1
    On Error Resume Next
    Set http = CreateObject("MSXML2.XMLHTTP")
    http.Open "GET", "http://localhost:8765/index.html", False
    http.setRequestHeader "Cache-Control", "no-cache"
    http.send
    If Err.Number = 0 Then
        If http.Status = 200 Then
            ok = True
            Log "网页服务就绪，耗时 " & waited & " 秒"
            Exit Do
        End If
    Else
        Log "第 " & waited & " 秒探测异常: " & Err.Description
    End If
    Err.Clear
    On Error GoTo 0
Loop

If Not ok Then
    Log "超时：网页服务未就绪"
    MsgBox "网站服务启动失败。" & vbCrLf & vbCrLf & _
           "请双击项目目录下的 start-site.bat 查看详细日志，" & vbCrLf & _
           "或查看：" & logFile, _
           vbExclamation, "内大猫协 · 在线撸猫"
    WScript.Quit 1
End If

' ---- 兜底开浏览器（start.py 通常已经开了）----
If Not IsBrowserRunning() Then
    Log "浏览器未运行，兜底打开"
    shell.Run "http://localhost:8765", 1, False
End If
Log "=== 完成 ==="


Function IsBrowserRunning()
    Dim svc, coll
    On Error Resume Next
    Set svc = CreateObject("WbemScripting.SWbemLocator")
    Set coll = svc.ExecQuery("Select * from Win32_Process where Name='msedge.exe' or Name='chrome.exe'")
    IsBrowserRunning = (coll.Count > 0)
    If Err.Number <> 0 Then
        IsBrowserRunning = False
        Err.Clear
    End If
End Function
