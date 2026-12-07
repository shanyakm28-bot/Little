"""
All of Little's settings in one place. Change things here, not in the other files.
"""
import os
from pathlib import Path

# ---------- Paths ----------
ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOG_FILE = DATA_DIR / "little.log"
MEMORY_FILE = DATA_DIR / "memory.json"          # the important facts Little keeps about you
# Optional offline wake-word model (see README). If missing, only the hotkey wakes Little.
VOSK_MODEL_DIR = ROOT / "models" / "vosk-model-small-en-us-0.15"

HOME = Path.home()
LOCALAPPDATA = Path(os.environ.get("LOCALAPPDATA", HOME / "AppData" / "Local"))
PROGRAMFILES = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
PROGRAMFILES_X86 = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"))

# ---------- Waking up / going to sleep ----------
WAKE_HOTKEY = "ctrl+alt+l"          # talk: wake Little (press again to send it back to sleep)
TEXT_HOTKEY = "ctrl+alt+k"          # type: open / hide the chat window
WAKE_WORDS = ["hey little", "okay little", "ok little"]
IDLE_SLEEP_SECONDS = 40             # go back to sleep after this long with no speech
STARTUP_GREETING = "Little is ready."   # set to "" for silent startup (a beep still plays)

# Phrases that send Little back to sleep (it keeps running in the background)
SLEEP_PHRASES = [
    "stop", "stop listening", "go to sleep", "sleep little", "that's all", "that is all",
    "that's it", "never mind", "nevermind", "nothing", "bye", "goodbye", "thanks little",
    "thank you little", "you can go", "dismiss",
]
# Phrases that switch between talking and typing
TYPING_PHRASES = ["switch to typing", "switch to text", "typing mode", "text mode", "let me type",
                  "i'll type", "open chat window", "open the chat window", "open chat", "chat window"]
VOICE_PHRASES = ["switch to voice", "voice mode", "talk mode", "let's talk", "listen", "listen to me"]

# Phrases that shut Little down completely (until next login, or until you start it again)
QUIT_PHRASES = [
    "quit little", "exit little", "close little", "shut down little", "turn off little",
    "quit yourself", "exit yourself",
]

# ---------- Voice out ----------
VOICE_INDEX = 1      # 0 = David, 1 = Zira on most Windows installs
VOICE_RATE = 1       # -10 (slow) .. 10 (fast)
SPEAK_IN_TYPING_MODE = False   # True = also read replies aloud when you type

# ---------- Listening ----------
SPEECH_LANGUAGE = "en-IN"      # Indian English; try "en-US" or "hi-IN" if recognition is off
MIC_SENSITIVITY = 1.0          # higher = picks up quieter speech (try 1.5); lower = ignores more noise (0.7)
MIN_SPEECH_ENERGY = 120        # floor so silence never counts as speech
SPEECH_OVER_NOISE = 2.5        # speech must be this many times louder than the room
SPEECH_START_SECONDS = 0.09    # this much continuous sound starts a sentence
PAUSE_SECONDS = 0.9            # this much silence ends your sentence
END_OF_SPEECH_RATIO = 0.8      # how close to the noise level counts as "silence" (higher = ends sooner in noisy rooms)
MAX_PHRASE_SECONDS = 10        # never record longer than this in one go

# ---------- Interrupting Little while it talks ----------
# "stop_word": Little stops talking only when you say one of STOP_WORDS (noise and chatter are ignored)
# "any_voice": Little stops as soon as you start talking (needs a quiet room or earphones)
# "off":       only the hotkey stops it
INTERRUPT_MODE = "stop_word"
STOP_WORDS = ["stop", "little stop", "stop little", "ok stop", "okay stop", "wait", "wait little",
              "shut up", "be quiet", "quiet", "enough", "stop talking", "that's enough", "hold on", "stop it", "stop stop"]
BARGE_IN = True                # (used by "any_voice" mode)
BARGE_IN_SENSITIVITY = 1.0     # higher = easier to interrupt. On speakers, lower it if Little interrupts itself
ECHO_LEARN_SECONDS = 0.45      # Little listens to its own voice this long before you can cut in
ECHO_MARGIN = 1.6              # you must be this much louder than Little's echo (matters on speakers only)
BARGE_IN_FRAMES = 7            # of the last 10 frames (300 ms), this many must be loud

# ---------- Brain (Ollama) ----------
OLLAMA_URL = "http://localhost:11434/api/chat"
OLLAMA_MODEL = "llama3.2:3b"
CONVERSATION_MESSAGES = 10       # Little follows the last few messages of the current chat only (not saved)
FORGET_CHAT_WHEN_ASLEEP = True   # start each wake-up with a fresh conversation (facts are always kept)
MAX_FACTS_SPOKEN = 10

# ---------- Apps ----------
# "names" are what you can say. "paths" are tried in order; if none exist,
# "start" is used (works for apps Windows knows by name). "process" is for closing.
APPS = {
    "chrome": {
        "names": ["chrome", "google chrome", "browser"],
        "paths": [PROGRAMFILES / "Google/Chrome/Application/chrome.exe",
                  PROGRAMFILES_X86 / "Google/Chrome/Application/chrome.exe",
                  LOCALAPPDATA / "Google/Chrome/Application/chrome.exe"],
        "start": "chrome",
        "process": "chrome.exe",
    },
    "edge": {
        "names": ["edge", "microsoft edge"],
        "paths": [PROGRAMFILES_X86 / "Microsoft/Edge/Application/msedge.exe",
                  PROGRAMFILES / "Microsoft/Edge/Application/msedge.exe"],
        "start": "msedge",
        "process": "msedge.exe",
    },
    "vs code": {
        "names": ["vs code", "vscode", "visual studio code", "code editor"],
        "paths": [LOCALAPPDATA / "Programs/Microsoft VS Code/Code.exe",
                  PROGRAMFILES / "Microsoft VS Code/Code.exe"],
        "start": "code",
        "process": "Code.exe",
    },
    "github desktop": {
        "names": ["github desktop", "github"],
        "paths": [LOCALAPPDATA / "GitHubDesktop/GitHubDesktop.exe"],
        "start": None,
        "process": "GitHubDesktop.exe",
    },
    "notepad": {"names": ["notepad"], "paths": [], "start": "notepad", "process": "notepad.exe"},
    "calculator": {"names": ["calculator", "calc"], "paths": [], "start": "calc",
                   "process": "CalculatorApp.exe"},
    "file explorer": {"names": ["file explorer", "explorer", "files", "my files"], "paths": [],
                      "start": "explorer", "process": None},   # never kill explorer.exe
    "task manager": {"names": ["task manager"], "paths": [], "start": "taskmgr",
                     "process": "Taskmgr.exe"},
    "settings": {"names": ["settings"], "paths": [], "start": "ms-settings:",
                 "process": "SystemSettings.exe"},
    "word": {"names": ["word", "microsoft word"], "paths": [], "start": "winword",
             "process": "WINWORD.EXE"},
    "excel": {"names": ["excel", "microsoft excel"], "paths": [], "start": "excel",
              "process": "EXCEL.EXE"},
    "powerpoint": {"names": ["powerpoint", "power point"], "paths": [], "start": "powerpnt",
                   "process": "POWERPNT.EXE"},
    "spotify": {"names": ["spotify"], "paths": [LOCALAPPDATA / "../Roaming/Spotify/Spotify.exe"],
                "start": "spotify:", "process": "Spotify.exe"},
}

# ---------- Websites ----------
WEBSITES = {
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "google": "https://www.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "linkedin": "https://www.linkedin.com",
    "chatgpt": "https://chatgpt.com",
    "claude": "https://claude.ai",
    "github website": "https://github.com",
}

# ---------- Folders ----------
# Folders you can open by name. Others are searched for under SEARCH_ROOTS.
def _known(name: str) -> Path:
    onedrive = HOME / "OneDrive" / name          # Windows often moves these into OneDrive
    return onedrive if onedrive.exists() else HOME / name

KNOWN_FOLDERS = {
    "desktop": _known("Desktop"),
    "documents": _known("Documents"),
    "downloads": HOME / "Downloads",
    "pictures": _known("Pictures"),
    "music": HOME / "Music",
    "videos": HOME / "Videos",
    "home": HOME,
}
SEARCH_ROOTS = [KNOWN_FOLDERS["desktop"], KNOWN_FOLDERS["documents"], KNOWN_FOLDERS["downloads"]]
SEARCH_DEPTH = 3
