"""Audio logic tested with a simulated microphone and voice, so it runs on any OS."""
import math
import random
import types
from array import array

import pytest

import voice


class Clock:
    t = 0.0


@pytest.fixture
def clock(monkeypatch):
    c = Clock()
    monkeypatch.setattr(voice, "time", types.SimpleNamespace(time=lambda: c.t))
    random.seed(1)
    return c


def make_mic(clock, loudness):
    """loudness(t) -> RMS level of the room at virtual time t."""
    def frame(a):
        return array("h", [int(a * 1.414 * math.sin(i * 0.3)) for i in range(voice.Mic.FRAME)]).tobytes()

    class Stream:
        def read(self, n, exception_on_overflow=False):
            clock.t += voice.Mic.FRAME_SEC
            return frame(loudness(clock.t))
        def get_read_available(self): return 0
        def stop_stream(self): pass
        def close(self): pass

    pa = types.SimpleNamespace(open=lambda **k: Stream())
    mic = voice.Mic(pa=pa)
    mic.ambient = 500
    return mic


class FakeVoice:
    """Stands in for the Windows voice: talks for 8 virtual seconds unless cut off."""
    def __init__(self, clock):
        self.clock, self.end = clock, 0
    def Speak(self, text, flags):
        self.end = self.clock.t if flags & voice.SVSF_PURGE else self.clock.t + 8
    def WaitUntilDone(self, ms):
        self.clock.t += ms / 1000
        return self.clock.t >= self.end


@pytest.mark.parametrize("text,expected", [
    ("stop", True), ("Little stop", True), ("okay wait", True), ("that's enough", True),
    ("how do I stop procrastinating", False), ("I can't wait", False), ("stopping", False),
])
def test_stop_command_phrases(text, expected):
    assert voice.is_stop_command(text) is expected


def run_speech(clock, sounds):
    """sounds: [(start, end, extra_loudness, what_was_said)] on top of a noisy room + Little's echo."""
    def loudness(t):
        level = 500 * random.uniform(0.7, 1.6) + 400
        return level + sum(a for s, e, a, _ in sounds if s <= t <= e)

    class Ears:
        def recognize(self, audio):
            for s, e, _, words in sounds:
                if s - 0.5 <= clock.t - 0.2 <= e + 1:
                    return words
            return voice.UNCLEAR

    mic = make_mic(clock, loudness)
    return voice.Speaker(voice=FakeVoice(clock)).say(
        "a long reply", mic=mic, stop_words=voice.StopWordListener(Ears()))


def test_noise_and_chatter_do_not_stop_little(clock):
    assert run_speech(clock, [(2.0, 2.1, 3000, "*cough*"), (3, 4.5, 2500, "are you coming")]).kind == "done"


def test_saying_stop_stops_little(clock):
    result = run_speech(clock, [(3.0, 3.6, 2500, "Little stop")])
    assert result.kind == "voice_stop"
    assert clock.t < 5


def test_record_ends_after_speech_in_noisy_room(clock):
    def loudness(t):
        return 600 * random.uniform(0.7, 1.8) + (2500 if 1.0 < t < 2.5 else 0)
    mic = make_mic(clock, loudness)
    mic.calibrate(0.5)
    audio = mic.record(timeout=3, phrase_limit=10)
    assert 1.5 <= len(audio.frame_data) / 32000 <= 3.0


def test_record_times_out_in_silence(clock):
    mic = make_mic(clock, lambda t: 110)
    mic.calibrate(0.3)
    assert mic.record(timeout=2, phrase_limit=10) is voice.TIMEOUT
