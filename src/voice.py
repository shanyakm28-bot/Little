"""
Everything to do with sound:
  Mic      - reads the microphone in 30 ms frames and decides when you start / stop talking
  Speaker  - Windows voice; can be cut off by a hotkey or by you talking over it (barge-in)
  Ears     - turns recorded audio into text (Google speech recognition)
"""
import collections
import logging
import re
import time
from array import array

import speech_recognition as sr

import config

log = logging.getLogger("little")

try:
    import audioop                       # built in up to Python 3.12, "audioop-lts" after
except ImportError:                      # pragma: no cover
    audioop = None

TIMEOUT = object()    # nobody spoke
UNCLEAR = object()    # spoke, but couldn't make it out
STOPPED = object()    # something else (hotkey, typed message) interrupted


def rms(frame: bytes) -> float:
    if audioop:
        return audioop.rms(frame, 2)
    a = array("h", frame)
    return (sum(x * x for x in a) / len(a)) ** 0.5 if a else 0.0


# ---------------------------------------------------------------- microphone

class Mic:
    RATE = 16000
    FRAME = 480                 # samples = 30 ms
    FRAME_SEC = FRAME / RATE

    def __init__(self, pa=None):
        if pa is None:
            import pyaudio
            self._paInt16 = pyaudio.paInt16
            pa = pyaudio.PyAudio()
        else:
            self._paInt16 = 8
        self.pa = pa
        self.stream = None
        self.ambient = 150.0    # background noise level, learned by calibrate()

    def open(self):
        if self.stream is None:
            self.stream = self.pa.open(format=self._paInt16, channels=1, rate=self.RATE,
                                       input=True, frames_per_buffer=self.FRAME)

    def close(self):
        if self.stream is not None:
            try:
                self.stream.stop_stream()
                self.stream.close()
            finally:
                self.stream = None

    def read(self) -> bytes:
        return self.stream.read(self.FRAME, exception_on_overflow=False)

    def flush(self):
        """Throw away audio that piled up while we weren't listening."""
        try:
            n = self.stream.get_read_available()
            if n:
                self.stream.read(n, exception_on_overflow=False)
        except Exception:
            pass

    def calibrate(self, seconds: float = 0.5):
        self.open()
        self.flush()
        levels = sorted(rms(self.read()) for _ in range(max(1, int(seconds / self.FRAME_SEC))))
        self.ambient = max(levels[len(levels) // 2], 1.0)
        log.info("Mic calibrated: noise %.0f, speech threshold %.0f", self.ambient, self.threshold)

    @property
    def threshold(self) -> float:
        """How loud a frame must be to count as you talking. Higher MIC_SENSITIVITY = lower bar."""
        return max(config.MIN_SPEECH_ENERGY, self.ambient * config.SPEECH_OVER_NOISE) / config.MIC_SENSITIVITY

    def record(self, timeout: float, phrase_limit: float, stop=None, preroll=None):
        """Wait up to `timeout` seconds for you to start talking, then record until you pause.
        `stop()` is checked every 30 ms. If `preroll` (frames) is given, you're already talking
        (barge-in) and recording simply continues from there.
        Returns sr.AudioData, TIMEOUT or STOPPED."""
        self.open()
        if preroll is None:
            self.flush()
        ring = collections.deque(maxlen=int(0.3 / self.FRAME_SEC))
        started = preroll is not None
        frames = list(preroll) if started else []
        voiced = silent = 0
        t0 = t_start = time.time()
        start_frames = max(1, int(config.SPEECH_START_SECONDS / self.FRAME_SEC))
        pause_frames = max(1, int(config.PAUSE_SECONDS / self.FRAME_SEC))

        while True:
            if stop is not None and stop():
                return STOPPED
            f = self.read()
            e = rms(f)
            thr = self.threshold
            if not started:
                ring.append(f)
                if e > thr:
                    voiced += 1
                else:
                    voiced = 0
                    self.ambient = 0.97 * self.ambient + 0.03 * max(e, 1.0)   # follow the room slowly
                if voiced >= start_frames:
                    started = True
                    frames = list(ring)
                    t_start = time.time()
                elif time.time() - t0 > timeout:
                    return TIMEOUT
            else:
                frames.append(f)
                # end of sentence = back near the room's noise level (fans/chatter don't keep it open)
                silent = 0 if e > thr * config.END_OF_SPEECH_RATIO else silent + 1
                if silent >= pause_frames or time.time() - t_start > phrase_limit:
                    break
        return sr.AudioData(b"".join(frames), self.RATE, 2)


# ---------------------------------------------------------------- speech to text

class Ears:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.offline = False

    def recognize(self, audio):
        try:
            text = self.recognizer.recognize_google(audio, language=config.SPEECH_LANGUAGE)
            self.offline = False
            log.info("You: %s", text)
            return text
        except sr.UnknownValueError:
            return UNCLEAR
        except sr.RequestError as e:
            log.warning("Speech service unavailable: %s", e)
            self.offline = True
            return UNCLEAR


# ---------------------------------------------------------------- "stop" while Little is talking

def is_stop_command(text: str) -> bool:
    """True for short stop commands ("stop", "Little stop", "okay wait"), not for sentences that
    merely contain the word ("how do I stop procrastinating")."""
    filler = {"little", "hey", "please", "ok", "okay", "just", "now"}
    words = re.sub(r"[^a-z' ]", " ", text.lower()).split()
    if not words or len(words) > 4:
        return False
    core = " ".join(w for w in words if w not in filler)
    phrases = {" ".join(w for w in p.split() if w not in filler) for p in config.STOP_WORDS}
    return bool(core) and core in phrases


class StopWordListener:
    """Listens while Little is talking and reports True when you say a stop word.

    With the offline Vosk model (the same one used for "Hey Little") it understands every frame
    instantly. Without it, it waits for a short burst of sound clearly above the noise/echo,
    then asks Google what it was."""

    MAX_CLIP = 2.5      # stop commands are short
    END_GAP = 0.35      # this much quiet ends the clip

    def __init__(self, ears, vosk_model=None):
        self.ears = ears
        self.model = vosk_model
        self.rec = None
        self.clip = []
        self.quiet = 0
        self.just_checked = False      # True right after a (slow) online check

    def start(self):
        self.clip, self.quiet = [], 0
        if self.model is not None:
            import json
            import vosk
            words = sorted({w for p in config.STOP_WORDS for w in re.findall(r"[a-z']+", p)})
            self.rec = vosk.KaldiRecognizer(self.model, Mic.RATE, json.dumps(words + ["[unk]"]))

    def feed(self, frame: bytes, energy: float, threshold: float) -> bool:
        if self.rec is not None:
            import json
            if self.rec.AcceptWaveform(frame):
                heard = json.loads(self.rec.Result()).get("text", "")
            else:
                heard = json.loads(self.rec.PartialResult()).get("partial", "")
            heard = heard.replace("[unk]", "").strip()
            if heard and is_stop_command(heard):
                log.info("Stop word (offline): %s", heard)
                return True
            return False

        # Google fallback: collect a short loud clip, then check it
        if energy > threshold:
            self.clip.append(frame)
            self.quiet = 0
        elif self.clip:
            self.clip.append(frame)
            self.quiet += 1
        if not self.clip:
            return False
        clip_sec = len(self.clip) * Mic.FRAME_SEC
        if self.quiet * Mic.FRAME_SEC >= self.END_GAP or clip_sec >= self.MAX_CLIP:
            loud = (len(self.clip) - self.quiet) * Mic.FRAME_SEC
            clip, self.clip, self.quiet = self.clip, [], 0
            if loud < 0.15:                 # a click or a cough
                return False
            text = self.ears.recognize(sr.AudioData(b"".join(clip), Mic.RATE, 2))
            self.just_checked = True
            if isinstance(text, str) and is_stop_command(text):
                log.info("Stop word: %s", text)
                return True
        return False


# ---------------------------------------------------------------- text to speech

SVSF_ASYNC = 1
SVSF_PURGE = 2


class SayResult:
    def __init__(self, kind, preroll=None):
        self.kind = kind            # "done" | "stopped" | "barge" | "voice_stop"
        self.preroll = preroll      # audio frames of you starting to talk (for "barge")


class Speaker:
    def __init__(self, voice=None):
        if voice is None:
            import win32com.client
            voice = win32com.client.Dispatch("SAPI.SpVoice")
            voices = voice.GetVoices()
            if voices.Count > config.VOICE_INDEX:
                voice.Voice = voices.Item(config.VOICE_INDEX)
            voice.Rate = config.VOICE_RATE
        self.voice = voice

    @staticmethod
    def clean(text: str) -> str:
        text = re.sub(r"[*_#`>]+", "", text)            # markdown the model sometimes adds
        return re.sub(r"\s+", " ", text).strip()

    def _stop_talking(self):
        self.voice.Speak("", SVSF_ASYNC | SVSF_PURGE)

    def say(self, text: str, stop=None, mic=None, barge_in=False, stop_words=None) -> SayResult:
        """Speak `text`.
        stop()       -> checked constantly; if True, stop talking   (hotkey, typed message)
        stop_words   -> a StopWordListener: stop only when you say "stop" / "wait" ...
        barge_in     -> stop as soon as you start talking, and hand over your audio."""
        text = self.clean(text)
        if not text:
            return SayResult("done")
        self.voice.Speak(text, SVSF_ASYNC)

        if stop_words is not None and mic is not None:
            return self._say_until_stop_word(stop, mic, stop_words)

        if not (barge_in and mic is not None):
            while not self.voice.WaitUntilDone(50):
                if stop is not None and stop():
                    self._stop_talking()
                    return SayResult("stopped")
            return SayResult("done")

        # Barge-in: watch the mic while talking. With speakers the mic also hears Little,
        # so first learn how loud that echo is, and only react to sound clearly above it.
        mic.open()
        mic.flush()
        preroll = collections.deque(maxlen=int(0.6 / Mic.FRAME_SEC))
        recent = collections.deque(maxlen=10)
        learn_frames = max(1, int(config.ECHO_LEARN_SECONDS / Mic.FRAME_SEC))
        echo_samples = []
        echo_level = None
        while not self.voice.WaitUntilDone(0):
            if stop is not None and stop():
                self._stop_talking()
                return SayResult("stopped")
            f = mic.read()
            e = rms(f)
            preroll.append(f)
            if echo_level is None:
                echo_samples.append(e)
                if len(echo_samples) >= learn_frames:
                    s = sorted(echo_samples)
                    echo_level = s[int(len(s) * 0.85)]
                continue
            thr = max(mic.threshold, echo_level * config.ECHO_MARGIN / config.BARGE_IN_SENSITIVITY)
            recent.append(e > thr)
            if sum(recent) >= config.BARGE_IN_FRAMES:
                self._stop_talking()
                log.info("Barge-in (level %.0f > %.0f, echo %.0f)", e, thr, echo_level)
                return SayResult("barge", list(preroll))
        return SayResult("done")


    def _say_until_stop_word(self, stop, mic, listener) -> SayResult:
        mic.open()
        mic.flush()
        listener.start()
        learn_frames = max(1, int(config.ECHO_LEARN_SECONDS / Mic.FRAME_SEC))
        echo_samples, echo_level = [], None
        while not self.voice.WaitUntilDone(0):
            if stop is not None and stop():
                self._stop_talking()
                return SayResult("stopped")
            f = mic.read()
            e = rms(f)
            if echo_level is None:
                echo_samples.append(e)
                if len(echo_samples) >= learn_frames:
                    srt = sorted(echo_samples)
                    echo_level = srt[int(len(srt) * 0.85)]
                thr = float("inf")
            else:
                thr = max(mic.threshold, echo_level * config.ECHO_MARGIN)
            if listener.feed(f, e, thr):
                self._stop_talking()
                return SayResult("voice_stop")
            if listener.just_checked:
                listener.just_checked = False
                mic.flush()                 # drop audio that piled up while Google was checking a clip
        return SayResult("done")


def beep(kind: str):
    try:
        import winsound
        if kind == "wake":
            winsound.Beep(880, 90); winsound.Beep(1175, 110)
        elif kind == "sleep":
            winsound.Beep(1175, 90); winsound.Beep(784, 120)
        else:
            winsound.Beep(660, 120)
    except Exception:
        pass
