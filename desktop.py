"""Explicit shortcut installation for a private, already installed workspace."""
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile


def _powershell(script, values=None):
    command = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    result = subprocess.run([str(command), "-NoProfile", "-NonInteractive", "-Command",
                             "$ErrorActionPreference='Stop';[Console]::OutputEncoding="
                             "[Text.UTF8Encoding]::new($false);" + script],
                            env={**os.environ, **(values or {})}, capture_output=True,
                            encoding="utf8", errors="replace", timeout=20)
    if result.returncode:
        raise ValueError("Windows could not create or verify the shortcut.")
    return result.stdout.strip()


def create(home, desktop=None):
    from start import location, plain
    home = location(home)
    script = home / "dashboard.py"
    icon = home / "sezenu.ico"
    if plain(script) or plain(icon):
        raise ValueError("Install the dashboard first.")
    if desktop is None:
        desktop = (Path(_powershell("[Environment]::GetFolderPath('DesktopDirectory')"))
                   if os.name == "nt" else Path.home() / "Desktop")
    if not desktop.is_absolute():
        desktop = desktop.absolute()
    desktop = location(desktop)
    if not desktop.is_dir():
        raise ValueError("Choose an existing desktop folder.")
    suffix = ".lnk" if os.name == "nt" else ".command" if sys.platform == "darwin" else ".desktop"
    target = desktop / ("Sezenu Brain" + suffix)
    if os.path.lexists(target):
        raise ValueError("A shortcut already exists. Existing files were left alone.")
    interpreter = Path(sys.executable)
    if os.name == "nt":
        interpreter = interpreter.with_name("pythonw.exe")
        if not interpreter.is_file():
            raise ValueError("Use a Python installation with pythonw.exe.")
        with tempfile.TemporaryDirectory(dir=desktop) as folder:
            staged = Path(folder) / target.name
            values = dict(SB_LINK=str(staged), SB_EXE=str(interpreter), SB_HOME=str(home),
                          SB_ARGS=subprocess.list2cmdline(["-I", "-B", str(script)]), SB_ICON=str(icon))
            _powershell("""
                $shell=New-Object -ComObject WScript.Shell
                $link=$shell.CreateShortcut($env:SB_LINK)
                $link.TargetPath=$env:SB_EXE
                $link.WorkingDirectory=$env:SB_HOME
                $link.Arguments=$env:SB_ARGS
                $link.IconLocation=$env:SB_ICON+',0'
                $link.Description='Open the local Sezenu Brain dashboard'
                $link.Save()
                $check=$shell.CreateShortcut($env:SB_LINK)
                if($check.TargetPath -ne $env:SB_EXE -or $check.Arguments -ne $env:SB_ARGS -or
                   $check.WorkingDirectory -ne $env:SB_HOME){throw 'Shortcut mismatch'}
            """, values)
            staged.rename(target)
    else:
        argv = [str(interpreter), "-I", "-B", str(script)]
        if any(any(ord(ch) < 32 for ch in item) for item in argv):
            raise ValueError("Use a path without control characters.")
        if sys.platform == "darwin":
            data = "#!/bin/sh\nexec " + shlex.join(argv) + "\n"
        else:
            def quote(value):
                value = value.replace("%", "%%")
                return '"' + "".join(("\\" if c in '"$\\\x60' else "") + c for c in value).replace("\\", "\\\\") + '"'
            data = ("[Desktop Entry]\nType=Application\nName=Sezenu Brain\nTerminal=false\n"
                    "Icon=accessories-text-editor\nExec=" + " ".join(map(quote, argv)) + "\n")
        with target.open("x", encoding="utf8", newline="\n") as stream:
            stream.write(data)
        target.chmod(0o700)
    print("Desktop shortcut:", target)
