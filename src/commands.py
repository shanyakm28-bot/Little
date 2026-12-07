"""
Turns a spoken sentence into an action on the laptop.

handle(text, confirm) returns a reply to speak, or None if the sentence
isn't a command (then it goes to the chat brain instead).
`confirm(question) -> bool` is called before anything risky.
"""
import datetime
import os
import re
import shutil
import subprocess
import urllib.parse
import webbrowser
from pathlib import Path

import config

FILLER_PREFIXES = [
    "hey little", "okay little", "ok little", "little", "please", "can you", "could you",
    "would you", "will you", "i want you to", "go ahead and", "just",
]
FILLER_SUFFIXES = ["please", "for me", "now", "little"]
INVALID_NAME_CHARS = r'[<>:"/\\|?*]'


# ---------- helpers ----------

def normalize(text: str) -> str:
    t = text.lower().strip()
    t = re.sub(r"[?!,]", "", t)
    t = t.rstrip(".").strip()
    changed = True
    while changed:
        changed = False
        for p in FILLER_PREFIXES:
            if t.startswith(p + " "):
                t = t[len(p) + 1:].strip()
                changed = True
        for s in FILLER_SUFFIXES:
            if t.endswith(" " + s):
                t = t[: -len(s) - 1].strip()
                changed = True
    return re.sub(r"\s+", " ", t)


def find_app(name: str):
    name = name.strip()
    for key, app in config.APPS.items():
        if name in app["names"]:
            return key, app
    return None, None


def find_folder(name: str):
    """Look for a folder by name under the usual places. Exact match beats partial."""
    name = name.lower().strip()
    partial = None
    for root in config.SEARCH_ROOTS:
        root = Path(root)
        if not root.exists():
            continue
        base_depth = len(root.parts)
        for dirpath, dirnames, _ in os.walk(root):
            depth = len(Path(dirpath).parts) - base_depth
            dirnames[:] = [d for d in dirnames
                           if not d.startswith(".") and d.lower() not in ("node_modules", "venv", "__pycache__")]
            for d in dirnames:
                if d.lower() == name:
                    return Path(dirpath) / d
                if partial is None and name in d.lower():
                    partial = Path(dirpath) / d
            if depth >= config.SEARCH_DEPTH - 1:
                dirnames[:] = []
    return partial


def location_folder(loc):
    return config.KNOWN_FOLDERS.get(loc or "desktop", config.KNOWN_FOLDERS["desktop"])


def original_case(name: str, original: str) -> str:
    """Recover the capitalisation the speech recogniser gave (e.g. 'Projects', 'IIT Notes')."""
    m = re.search(re.escape(name), original, re.IGNORECASE)
    return original[m.start():m.end()] if m else name


def clean_name(name: str) -> str:
    name = re.sub(r"\s+dot\s+", ".", name)          # "notes dot txt" -> "notes.txt"
    return re.sub(INVALID_NAME_CHARS, "", name).strip()


# ---------- actions (kept small so they're easy to test / swap) ----------

def launch(app) -> bool:
    for p in app["paths"]:
        if Path(p).exists():
            subprocess.Popen([str(p)])
            return True
    if app["start"]:
        subprocess.Popen(f'start "" {app["start"]}', shell=True)
        return True
    return False


def kill(process_name: str):
    subprocess.run(["taskkill", "/IM", process_name, "/F"],
                   capture_output=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


def open_path(path: Path):
    os.startfile(str(path))          # Windows only


def recycle(path: Path):
    """Send to the Recycle Bin (recoverable) instead of deleting for good."""
    from win32com.shell import shell, shellcon
    flags = shellcon.FOF_ALLOWUNDO | shellcon.FOF_NOCONFIRMATION | shellcon.FOF_SILENT | shellcon.FOF_NOERRORUI
    result, aborted = shell.SHFileOperation((0, shellcon.FO_DELETE, str(path), None, flags, None, None))
    if result != 0 or aborted:
        raise OSError(f"Recycle Bin error {result}")


def press_media_key(key: str, times: int = 1):
    import keyboard
    for _ in range(times):
        keyboard.send(key)


def system(cmd: list):
    subprocess.run(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))


# ---------- the command table ----------

def handle(text: str, confirm):
    t = normalize(text)
    if not t:
        return None

    # --- time / date ---
    if re.search(r"\bwhat(?:'s| is)? the time\b|\bwhat time is it\b|^time$", t):
        return "It's " + datetime.datetime.now().strftime("%I:%M %p").lstrip("0") + "."
    if re.search(r"\bwhat(?:'s| is)? (?:the )?date\b|\bwhat day is it\b|\btoday's date\b", t):
        return "It's " + datetime.datetime.now().strftime("%A, %d %B") + "."

    # --- search ---
    m = re.match(r"^(?:search|look up|find)(?: on)? youtube (?:for |about )?(.+)$", t) or \
        re.match(r"^play (.+?) on youtube$", t) or \
        re.match(r"^(?:search|look up) (.+?) on youtube$", t)
    if m:
        q = m.group(1)
        webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(q))
        return f"Searching YouTube for {q}."
    m = re.match(r"^(?:search|look up)(?: on)?(?: google| chrome| the web| online)? (?:for |about )?(.+?)(?: on (?:google|chrome))?$", t) or \
        re.match(r"^google (.+)$", t)
    if m and not t.startswith("search youtube"):
        q = m.group(1)
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(q))
        return f"Searching for {q}."

    # --- create folder ---
    m = re.match(r"^(?:create|make)(?: a)?(?: new)? folder (?:named |called )?(.+?)"
                 r"(?: (?:on|in) (?:the |my )?(desktop|documents|downloads))?$", t)
    if m:
        name = clean_name(original_case(m.group(1), text))
        if not name:
            return "What should I call the folder?"
        where = location_folder(m.group(2))
        (where / name).mkdir(parents=True, exist_ok=True)
        return f"Created folder {name} in {where.name}."

    # --- delete file / folder (Recycle Bin, with confirmation) ---
    m = re.match(r"^delete (?:the )?(file|folder) (?:named |called )?(.+?)"
                 r"(?: (?:from|on|in) (?:the |my )?(desktop|documents|downloads))?$", t)
    if m:
        kind, name, loc = m.group(1), clean_name(m.group(2)), m.group(3)
        path = location_folder(loc) / name
        if not path.exists() or (kind == "folder") != path.is_dir():
            return f"I couldn't find a {kind} called {name} in {path.parent.name}."
        if not confirm(f"Move the {kind} {name} to the Recycle Bin?"):
            return "Okay, cancelled."
        recycle(path)
        return f"Moved {name} to the Recycle Bin."

    # --- power ---
    if re.search(r"\b(?:shut ?down|turn off|power off) (?:the |my )?(?:laptop|computer|pc|system)\b", t):
        if confirm("Shut down the laptop?"):
            system(["shutdown", "/s", "/t", "5"])
            return "Shutting down in 5 seconds."
        return "Okay, cancelled."
    if re.search(r"\b(?:restart|reboot) (?:the |my )?(?:laptop|computer|pc|system)\b", t):
        if confirm("Restart the laptop?"):
            system(["shutdown", "/r", "/t", "5"])
            return "Restarting in 5 seconds."
        return "Okay, cancelled."
    if re.search(r"\b(?:put )?(?:the |my )?(?:laptop|computer|pc) to sleep\b|^sleep (?:the )?(?:laptop|computer|pc)$", t):
        if confirm("Put the laptop to sleep?"):
            system(["rundll32.exe", "powrprof.dll,SetSuspendState", "0,1,0"])
            return "Good night."
        return "Okay, cancelled."
    if re.search(r"^lock (?:the |my )?(?:laptop|computer|pc|screen)$", t):
        system(["rundll32.exe", "user32.dll,LockWorkStation"])
        return "Locked."

    # --- volume ---
    if re.search(r"^(?:volume up|turn (?:it|the volume) up|increase (?:the )?volume|louder)$", t):
        press_media_key("volume up", 5)
        return "Volume up."
    if re.search(r"^(?:volume down|turn (?:it|the volume) down|decrease (?:the )?volume|lower (?:the )?volume|quieter)$", t):
        press_media_key("volume down", 5)
        return "Volume down."
    if re.search(r"^(?:mute|unmute)(?: (?:the )?(?:volume|sound|laptop))?$", t):
        press_media_key("volume mute")
        return "Done."

    # --- close app ---
    m = re.match(r"^(?:close|quit|exit|kill) (?:the )?(.+?)(?: app)?$", t)
    if m:
        key, app = find_app(m.group(1))
        if app:
            if not app["process"]:
                return f"I won't close {key}, Windows needs it."
            kill(app["process"])
            return f"Closing {key}."
        # not an app we know: let it fall through to chat

    # --- open app / website / folder ---
    m = re.match(r"^(?:open|launch|start|run) (?:up )?(?:the |my )?(.+?)(?: app)?$", t)
    if m:
        target = m.group(1)
        key, app = find_app(target)
        if app:
            return f"Opening {key}." if launch(app) else f"I couldn't find {key} on this laptop."
        site = target.removesuffix(" website").removesuffix(" site")
        if site in config.WEBSITES or target in config.WEBSITES:
            webbrowser.open(config.WEBSITES.get(target) or config.WEBSITES[site])
            return f"Opening {site}."
        folder_name = re.sub(r"^folder (?:named |called )?|\s+folder$", "", target).strip()
        if folder_name in config.KNOWN_FOLDERS:
            open_path(config.KNOWN_FOLDERS[folder_name])
            return f"Opening {folder_name}."
        found = find_folder(clean_name(folder_name))
        if found:
            open_path(found)
            return f"Opening {found.name}."
        return f"I couldn't find an app or folder called {target}."

    return None


HELP_TEXT = ("I can open or close apps like Chrome or VS Code, open folders and websites, "
             "create or delete folders, search Google or YouTube, change the volume, and lock, sleep, "
             "restart or shut down the laptop. Say 'remember that' and I'll remember it. "
             "Say 'switch to typing' to chat in a window, talk over me to interrupt, "
             "and say 'stop' when you're done.")
