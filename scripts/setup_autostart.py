"""Jarvis auto-start setup (Phase 5) — no admin rights needed.

Creates Jarvis.bat in the current user's Windows Startup folder so
Jarvis starts (hidden, via pythonw when available) at every login.
Nothing is installed system-wide; removing is deleting that one file.

Usage (from the jarvis folder):
    python scripts/setup_autostart.py            # চালু করো
    python scripts/setup_autostart.py --remove   # বন্ধ করো
    python scripts/setup_autostart.py --status   # আছে কিনা দেখো
"""
import os
import sys
from pathlib import Path

LAUNCHER_NAME = "Jarvis.bat"


def startup_dir():
    appdata = os.environ.get("APPDATA")
    if appdata:
        return (Path(appdata) / "Microsoft" / "Windows" / "Start Menu"
                / "Programs" / "Startup")
    return Path.home() / ".jarvis-startup"  # non-Windows fallback (tests)


def _pythonw():
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return pythonw if pythonw.exists() else exe


def launcher_content(jarvis_dir=None, python_exe=None):
    jarvis_dir = Path(jarvis_dir or Path(__file__).resolve().parent.parent)
    python_exe = Path(python_exe or _pythonw())
    # JARVIS_NO_BROWSER=1: login-এ browser নিজে থেকে খুলবে না।
    return (
        "@echo off\r\n"
        "rem Jarvis auto-start (scripts/setup_autostart.py দিয়ে বসানো)\r\n"
        f'cd /d "{jarvis_dir}"\r\n'
        "set JARVIS_NO_BROWSER=1\r\n"
        f'start "" "{python_exe}" "{jarvis_dir / "jarvis.py"}"\r\n'
    )


def create_autostart(target_dir=None, jarvis_dir=None, python_exe=None):
    folder = Path(target_dir) if target_dir else startup_dir()
    folder.mkdir(parents=True, exist_ok=True)
    launcher = folder / LAUNCHER_NAME
    launcher.write_text(
        launcher_content(jarvis_dir, python_exe), encoding="utf-8")
    return launcher


def remove_autostart(target_dir=None):
    launcher = (Path(target_dir) if target_dir else startup_dir()) / LAUNCHER_NAME
    if launcher.exists():
        launcher.unlink()
        return True
    return False


def autostart_status(target_dir=None):
    launcher = (Path(target_dir) if target_dir else startup_dir()) / LAUNCHER_NAME
    return launcher if launcher.exists() else None


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if "--remove" in argv:
        if remove_autostart():
            print("Auto-start বন্ধ হলো। PC চালু হলে Jarvis আর নিজে চালু হবে না।")
        else:
            print("Auto-start বসানোই ছিল না।")
    elif "--status" in argv:
        launcher = autostart_status()
        if launcher:
            print(f"Auto-start চালু আছে: {launcher}")
        else:
            print("Auto-start বন্ধ আছে। চালু করতে: "
                  "python scripts/setup_autostart.py")
    else:
        launcher = create_autostart()
        print(f"Auto-start চালু হলো: {launcher}")
        print("এখন থেকে PC-তে login করলেই Jarvis নিজে চালু হবে "
              "(browser খুলবে না, পেছনে চলবে)।")
        print("বন্ধ করতে: python scripts/setup_autostart.py --remove")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
