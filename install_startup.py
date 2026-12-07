"""
Makes Little start automatically (and silently, no black window) when you log in to Windows.

    venv\\Scripts\\python install_startup.py            -> add to startup
    venv\\Scripts\\python install_startup.py --remove   -> remove from startup
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STARTUP = Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs/Startup"
SHORTCUT = STARTUP / "Little.lnk"


def main():
    if "--remove" in sys.argv:
        if SHORTCUT.exists():
            SHORTCUT.unlink()
            print("Removed Little from startup.")
        else:
            print("Little wasn't in startup.")
        return

    pythonw = ROOT / "venv" / "Scripts" / "pythonw.exe"
    if not pythonw.exists():
        pythonw = Path(sys.executable).with_name("pythonw.exe")
    import win32com.client
    shell = win32com.client.Dispatch("WScript.Shell")
    sc = shell.CreateShortCut(str(SHORTCUT))
    sc.TargetPath = str(pythonw)
    sc.Arguments = f'"{ROOT / "src" / "main.py"}"'
    sc.WorkingDirectory = str(ROOT)
    sc.Description = "Little voice assistant"
    sc.save()
    print(f"Done. Little will start when you log in.\nShortcut: {SHORTCUT}")
    print("To start it right now without logging out, double-click that shortcut.")


if __name__ == "__main__":
    main()
