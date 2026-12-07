"""
Little's brain-stem: decides what state Little is in and reacts to everything.

States
  asleep  - quiet. Wakes on Ctrl+Alt+L / "Hey Little" (-> voice), Ctrl+Alt+K or typing (-> typing)
  voice   - listening. Takes commands one after another; you can talk over Little to interrupt it.
            "stop" -> asleep, "switch to typing" -> typing, silence for a while -> asleep
  typing  - chat window. "switch to voice" / 🎤 -> voice, closing the window -> asleep
"Quit Little" (said or typed) shuts it down completely.

Events (from hotkeys and the window) arrive through post() and are noticed within ~30 ms,
even while Little is listening or talking.
"""
import logging
import queue
import re
import threading
import time

import commands
import config
import memory as memory_mod
from safety import is_yes
from voice import STOPPED, TIMEOUT, UNCLEAR, beep

log = logging.getLogger("little")

ASLEEP, VOICE, TYPING, QUIT = "asleep", "voice", "typing", "quit"


def _norm(text: str) -> str:
    t = re.sub(r"[^a-z' ]", "", text.lower()).strip()
    return re.sub(r"^(?:ok(?:ay)? |hey )?little ", "", t).strip()


def is_sleep_phrase(text):  return _norm(text) in config.SLEEP_PHRASES
def is_quit_phrase(text):   return re.sub(r"[^a-z' ]", "", text.lower()).strip() in config.QUIT_PHRASES
def is_typing_phrase(text): return _norm(text) in config.TYPING_PHRASES
def is_voice_phrase(text):  return _norm(text) in config.VOICE_PHRASES
def is_help_phrase(text):
    return bool(re.search(r"\bwhat can you do\b|\bwhat are your commands\b|^help$", _norm(text)))


class Assistant:
    def __init__(self, ui, speaker_factory, mic, ears, brain, waker, stop_words=None):
        self.ui = ui
        self.speaker_factory = speaker_factory   # Speaker must be created on the worker thread (COM)
        self.speaker = None
        self.mic, self.ears, self.brain, self.waker = mic, ears, brain, waker
        self.stop_words = stop_words
        self.events = queue.Queue()
        self.state = ASLEEP
        self.on_finished = None

    # ------------------------------------------------------------------ plumbing
    def post(self, kind, data=None):
        self.events.put((kind, data))

    def pending(self) -> bool:
        return not self.events.empty()

    def next_event(self, timeout=None):
        try:
            return self.events.get(timeout=timeout) if timeout is not None else self.events.get_nowait()
        except queue.Empty:
            return None

    def start(self):
        t = threading.Thread(target=self._thread_main, daemon=True, name="little-assistant")
        t.start()
        return t

    def _thread_main(self):
        try:
            try:
                import pythoncom
                pythoncom.CoInitialize()
            except ImportError:
                pass
            self.speaker = self.speaker_factory()
            self.run()
        except Exception:
            log.exception("Assistant crashed")
        finally:
            try:
                self.mic.close()
            except Exception:
                pass
            if self.on_finished:
                self.on_finished()

    # ------------------------------------------------------------------ main loop
    def run(self):
        beep("wake")
        how = f"Press {config.WAKE_HOTKEY.title()} to talk" + \
              (" (or say 'Hey Little')" if self.waker.has_wake_word else "") + \
              f", {config.TEXT_HOTKEY.title()} to type."
        self.ui.add("system", "Little is running. " + how)
        if config.STARTUP_GREETING:
            self.speaker.say(config.STARTUP_GREETING)

        while self.state != QUIT:
            if self.state == ASLEEP:
                if config.FORGET_CHAT_WHEN_ASLEEP:
                    self.brain.clear_conversation()
                self.ui.status("Asleep")
                log.info("[asleep]")
                woke = self.waker.wait(self.mic, self.pending)
                if woke == "voice":
                    self.state = VOICE
                else:
                    self.state = self.handle_event(self.next_event())
            elif self.state == VOICE:
                self.state = self.voice_session()
                if self.state != VOICE:
                    beep("sleep" if self.state == ASLEEP else "")
            elif self.state == TYPING:
                self.ui.status("Typing")
                self.state = self.handle_event(self.next_event(timeout=3600))
                if self.state == TYPING and not self.ui.visible:
                    self.state = ASLEEP

        self.speaker.say("Shutting myself down. Bye!")
        log.info("Little stopped.")

    def handle_event(self, ev):
        """React to a hotkey / window event. Returns the new state."""
        if ev is None:
            return self.state
        kind, data = ev
        if kind == "quit":
            return QUIT
        if kind == "hotkey_voice":
            return ASLEEP if self.state == VOICE else VOICE
        if kind == "mic":
            return VOICE
        if kind == "hotkey_text":
            if self.state == TYPING and self.ui.visible:
                self.ui.hide()
                return ASLEEP
            self.ui.show()
            return TYPING
        if kind == "window_closed":
            return ASLEEP if self.state == TYPING else self.state
        if kind == "text":
            return self.typed(data)
        return self.state

    # ------------------------------------------------------------------ answering
    def respond(self, text: str, confirm, spoken: bool) -> str:
        if is_help_phrase(text):
            return commands.HELP_TEXT
        norm = commands.normalize(text)
        reply = memory_mod.handle(norm, self.brain.memory, confirm, original=text,
                                  clear_chat=self.brain.clear_conversation)
        if reply is None:
            try:
                reply = commands.handle(text, confirm)
            except Exception as e:
                log.exception("Command failed")
                reply = f"That didn't work: {e}"
        if reply is None:
            learned = memory_mod.learn(text, self.brain.memory)   # "my name is…", "I live in…"
            for key, value in learned:
                self.ui.add("system", f"Remembered: {memory_mod.PROFILE_LABELS[key]} = {value}")
            self.ui.status("Thinking…")
            reply = self.brain.ask(text, spoken=spoken)
        return reply

    # ------------------------------------------------------------------ typing
    def typed(self, msg: str) -> str:
        self.ui.add("you", msg)
        if is_quit_phrase(msg):
            return QUIT
        if is_voice_phrase(msg):
            self.ui.add("system", "Voice mode, so go ahead and talk.")
            return VOICE
        self.ui.show()
        reply = self.respond(msg, self.typed_confirm, spoken=False)
        self.ui.add("little", reply)
        if config.SPEAK_IN_TYPING_MODE:
            self.speaker.say(reply, stop=self.pending)
        return TYPING

    def typed_confirm(self, question: str) -> bool:
        self.ui.add("little", question + "  (type yes or no)")
        self.ui.status("Waiting for yes / no")
        ev = self.next_event(timeout=120)
        if ev is None:
            return False
        if ev[0] != "text":
            self.events.put(ev)              # something else happened; deal with it after
            return False
        self.ui.add("you", ev[1])
        return is_yes(ev[1])

    # ------------------------------------------------------------------ voice
    def voice_confirm(self, question: str) -> bool:
        for attempt in range(2):
            self.ui.add("little", question)
            self.speaker.say(question if attempt == 0 else "Sorry, yes or no?", stop=self.pending)
            audio = self.mic.record(timeout=6, phrase_limit=4, stop=self.pending)
            if audio is STOPPED or audio is TIMEOUT:
                return False
            answer = self.ears.recognize(audio)
            if isinstance(answer, str):
                self.ui.add("you", answer, "🎤")
                return is_yes(answer)
        return False

    def voice_session(self) -> str:
        """One stretch of being awake and listening. Returns the next state."""
        log.info("[awake: voice]")
        beep("wake")
        try:
            self.mic.calibrate()
        except Exception as e:
            log.error("Microphone problem: %s", e)
            self.ui.add("system", f"Microphone problem: {e}")
            self.speaker.say("I can't reach the microphone.")
            return ASLEEP

        self.ui.status("Listening…")
        last_heard = time.time()
        unclear = 0
        preroll = None                       # set when you interrupt Little mid-sentence

        while True:
            ev = self.next_event()
            if ev is not None:
                new = self.handle_event(ev)
                if new != VOICE:
                    return new
                if ev[0] == "hotkey_voice":  # pressed while already listening -> sleep
                    return ASLEEP
                continue

            self.ui.status("Listening…")
            if preroll is not None:
                audio = self.mic.record(timeout=1, phrase_limit=config.MAX_PHRASE_SECONDS, stop=self.pending, preroll=preroll)
                preroll = None
            else:
                audio = self.mic.record(timeout=3, phrase_limit=config.MAX_PHRASE_SECONDS, stop=self.pending)

            if audio is STOPPED:
                continue
            if audio is TIMEOUT:
                if time.time() - last_heard > config.IDLE_SLEEP_SECONDS:
                    return ASLEEP
                continue

            text = self.ears.recognize(audio)
            last_heard = time.time()
            if text is UNCLEAR:
                if self.ears.offline:
                    self.ui.add("system", "Can't reach the speech service. Check the internet.")
                    self.speaker.say("I can't reach the speech service. Check the internet.")
                    return ASLEEP
                unclear += 1
                if unclear >= 3:
                    return ASLEEP
                continue
            unclear = 0
            self.ui.add("you", text, "🎤")

            if is_quit_phrase(text):
                return QUIT
            if is_sleep_phrase(text):
                return ASLEEP
            if is_typing_phrase(text):
                self.speaker.say("Okay, type away.")
                self.ui.show()
                return TYPING

            reply = self.respond(text, self.voice_confirm, spoken=True)
            self.ui.add("little", reply)
            mode = config.INTERRUPT_MODE
            if mode == "stop_word" and self.stop_words is not None:
                self.ui.status("Speaking…  (say 'stop' to interrupt)")
                result = self.speaker.say(reply, stop=self.pending, mic=self.mic, stop_words=self.stop_words)
            elif mode == "any_voice":
                self.ui.status("Speaking…  (talk to interrupt)")
                result = self.speaker.say(reply, stop=self.pending, mic=self.mic, barge_in=True)
            else:
                self.ui.status("Speaking…")
                result = self.speaker.say(reply, stop=self.pending)
            if result.kind == "barge":
                preroll = result.preroll
            elif result.kind == "voice_stop":
                self.ui.add("system", "Stopped. Listening…")
            last_heard = time.time()
