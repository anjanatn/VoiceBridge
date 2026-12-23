"""Runs speech -> Malayalam text -> English text -> English speech in background threads."""
import queue
import threading
import time
from collections import deque

from . import audio


class Pipeline:
    """Two workers: the next sentence is translated while the previous one is still playing."""

    def __init__(self, client, config, devices, emit, play=audio.play):
        self.client = client
        self.config = config
        self.devices = devices
        self.emit = emit  # emit(kind, text)
        self.play = play
        self.preview = False
        self.pending = None
        self.history = deque(maxlen=4)
        self.user_talking = lambda: False  # do not speak over the user
        self._playing = False
        self._quiet_after = 0.0
        self._cancel = threading.Event()
        self._recordings = queue.Queue()
        self._speech = queue.Queue()
        threading.Thread(target=self._translate_loop, daemon=True).start()
        threading.Thread(target=self._speak_loop, daemon=True).start()

    def speaking(self) -> bool:
        """True while English is playing, plus a moment for the echo to die away."""
        return self._playing or time.monotonic() < self._quiet_after

    def submit(self, samples):
        if len(samples) < audio.RATE * 0.5 or audio.is_silent(samples):
            self.emit("status", "Nothing heard. Hold the key while you speak.")
            return
        self.pending = None
        # Each job carries the cancel flag that was current when it was created.
        self._recordings.put((samples, self._cancel))

    def send_pending(self):
        if self.pending:
            self._speech.put((self.pending, self._cancel, None))
            self.pending = None

    def stop(self):
        """Stop playback and drop everything queued or in progress."""
        self._cancel.set()
        self._cancel = threading.Event()
        self.pending = None
        self.emit("status", "Stopped.")

    def wait(self):
        self._recordings.join()
        self._speech.join()

    def _translate_loop(self):
        while True:
            samples, cancel = self._recordings.get()
            try:
                if not cancel.is_set():
                    self._translate(samples, cancel)
            except Exception as error:
                self.emit("error", str(error))
            finally:
                self._recordings.task_done()

    def _translate(self, samples, cancel):
        started = time.monotonic()
        self.emit("status", "Listening to what you said...")
        parts = [self.client.transcribe(audio.to_wav(c)) for c in audio.split_long(samples)]
        said = " ".join(p for p in parts if p)
        if not said:
            self.emit("status", "Could not make out any words. Please try again.")
            return
        self.emit("said", said)
        self.emit("status", "Translating...")
        english = self.client.to_english(said, self.config.context, list(self.history))
        if cancel.is_set():
            return
        if self.preview:
            self.pending = (said, english)
            self.emit("english", english)
            self.emit("status", f"Press {self.config.send_key.upper()} to send, "
                                f"{self.config.stop_key.upper()} to discard.")
        else:
            self.emit("english", english)
            self._speech.put(((said, english), cancel, started))

    def _speak_loop(self):
        while True:
            (said, english), cancel, started = self._speech.get()
            try:
                if not cancel.is_set():
                    clips = self.client.speak(english, self.config.speaker, self.config.pace)
                    if not cancel.is_set():
                        delay = f" ({time.monotonic() - started:.1f} s delay)" if started else ""
                        while self.user_talking() and not cancel.is_set():
                            time.sleep(0.1)
                        self.emit("status", f"Speaking{delay}...")
                        self._playing = True
                        try:
                            for clip in clips:
                                self.play(clip, self.devices, cancel)
                        finally:
                            self._playing = False
                            self._quiet_after = time.monotonic() + 0.5
                        if not cancel.is_set():
                            self.history.append((said, english))
                            self.emit("status", "Ready.")
            except Exception as error:
                self.emit("error", str(error))
            finally:
                self._speech.task_done()
