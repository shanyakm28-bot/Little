"""
Waits while Little is asleep. Wakes on the hotkeys / chat window always, and on "Hey Little" if the
optional offline Vosk model is installed (nothing is sent online while asleep).
"""
import json
import logging
import time

import config

log = logging.getLogger("little")


class Waker:
    def __init__(self):
        self.model = None
        try:
            if config.VOSK_MODEL_DIR.exists():
                import vosk
                vosk.SetLogLevel(-1)
                self.model = vosk.Model(str(config.VOSK_MODEL_DIR))
                log.info("Wake word on: %s", ", ".join(config.WAKE_WORDS))
            else:
                log.info("No wake-word model at %s, so hotkey only.", config.VOSK_MODEL_DIR)
        except Exception as e:
            log.warning("Wake word unavailable (%s), so hotkey only.", e)
            self.model = None

    @property
    def has_wake_word(self) -> bool:
        return self.model is not None

    def wait(self, mic, interrupted) -> str:
        """Blocks until woken. Returns 'voice' (wake word heard) or 'event' (hotkey, typed text...)."""
        if self.model is None:
            mic.close()                          # mic fully off while asleep
            while not interrupted():
                time.sleep(0.05)
            return "event"

        import vosk
        rec = vosk.KaldiRecognizer(self.model, mic.RATE,
                                   json.dumps(config.WAKE_WORDS + ["little", "[unk]"]))
        mic.open()
        mic.flush()
        while True:
            if interrupted():
                return "event"
            data = mic.read()
            if rec.AcceptWaveform(data):
                heard = json.loads(rec.Result()).get("text", "")
            else:
                heard = json.loads(rec.PartialResult()).get("partial", "")
            if any(w in heard for w in config.WAKE_WORDS):
                log.info("Wake word heard: %s", heard)
                return "voice"
