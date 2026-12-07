"""
Little — always-on voice + chat assistant.

  Ctrl+Alt+L   talk  (press again, or say "stop", to send it back to sleep)
  Ctrl+Alt+K   type  (opens / hides the chat window)
  Talk over Little while it's speaking to interrupt it.
  "Quit Little" shuts it down completely.

Run with  --console  to also see everything in a console window (start_little.bat does this).
"""
import argparse
import logging
import sys

import config

log = logging.getLogger("little")


def setup_logging(console: bool):
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    handlers = [logging.FileHandler(config.LOG_FILE, encoding="utf-8")]
    if console and sys.stdout:
        handlers.append(logging.StreamHandler(sys.stdout))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                        datefmt="%H:%M:%S", handlers=handlers)


def already_running() -> bool:
    """Only one Little at a time (e.g. the startup copy + one you double-clicked)."""
    try:
        import win32api, win32event, winerror
        already_running.mutex = win32event.CreateMutex(None, False, "Little_Assistant_SingleInstance")
        return win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS
    except Exception:
        return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--console", action="store_true", help="show what Little hears and says")
    args = parser.parse_args()

    setup_logging(args.console)
    if already_running():
        log.info("Little is already running.")
        return

    import keyboard
    from assistant import Assistant
    from chat import Brain
    from ui import ChatWindow
    from voice import Ears, Mic, Speaker, StopWordListener
    from wake import Waker

    assistant = None
    ui = ChatWindow(on_send=lambda msg: assistant.post("text", msg),
                    on_mic=lambda: assistant.post("mic"),
                    on_close=lambda: assistant.post("window_closed"))
    brain = Brain()
    ears = Ears()
    waker = Waker()
    assistant = Assistant(ui=ui, speaker_factory=Speaker, mic=Mic(), ears=ears, brain=brain, waker=waker,
                          stop_words=StopWordListener(ears, vosk_model=waker.model))
    assistant.on_finished = ui.quit

    keyboard.add_hotkey(config.WAKE_HOTKEY, lambda: assistant.post("hotkey_voice"))
    keyboard.add_hotkey(config.TEXT_HOTKEY, lambda: assistant.post("hotkey_text"))

    assistant.start()
    ui.run()                       # returns when Little quits
    keyboard.unhook_all()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        logging.getLogger("little").exception("Little crashed")
        raise
