"""Microphone capture and playback to the virtual cable."""
import io
import threading
import time
import wave
from collections import deque

import numpy as np

RATE = 16000
BLOCK = 1600  # 0.1 s
MAX_CHUNK_SECONDS = 28  # the speech-to-text REST limit is 30 s


def to_wav(samples: np.ndarray, rate: int = RATE) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(samples.astype(np.int16).tobytes())
    return buffer.getvalue()


def read_wav(data: bytes):
    with wave.open(io.BytesIO(data), "rb") as source:
        rate = source.getframerate()
        channels = source.getnchannels()
        samples = np.frombuffer(source.readframes(source.getnframes()), dtype=np.int16)
    return samples.reshape(-1, channels), rate


def is_silent(samples: np.ndarray, threshold: float = 120.0) -> bool:
    """True if no 0.1 s block is loud enough to be speech."""
    for start in range(0, len(samples), BLOCK):
        block = samples[start:start + BLOCK].astype(np.float64)
        if np.sqrt(np.mean(block ** 2)) > threshold:
            return False
    return True


def split_long(samples: np.ndarray, rate: int = RATE, max_seconds: int = MAX_CHUNK_SECONDS) -> list:
    """Cut long recordings at the quietest point in the last 8 s of each window."""
    limit, search, step = max_seconds * rate, 8 * rate, rate // 10
    chunks = []
    while len(samples) > limit:
        starts = range(limit - search, limit - step + 1, step)
        quietest = min(starts, key=lambda i: np.abs(samples[i:i + step].astype(np.int32)).mean())
        cut = quietest + step // 2
        chunks.append(samples[:cut])
        samples = samples[cut:]
    chunks.append(samples)
    return chunks


def list_devices(kind: str) -> list:
    """(index, name) of devices on the default Windows audio API. kind: 'input' or 'output'."""
    import sounddevice as sd

    api = sd.default.hostapi
    api = api if api >= 0 else 0
    return [
        (i, d["name"])
        for i, d in enumerate(sd.query_devices())
        if d["hostapi"] == api and d[f"max_{kind}_channels"] > 0
    ]


def find_device(name_part: str, kind: str):
    if not name_part:
        return None
    for index, name in list_devices(kind):
        if name_part.lower() in name.lower():
            return index
    return None


class Segmenter:
    """Hands-free mode: cuts the mic stream into sentences at pauses."""

    MIN_LEVEL = 150.0  # never treat anything quieter than this as speech
    MIN_VOICED = 3  # loud blocks needed, so a click or a tap is ignored

    def __init__(self, silence_seconds: float = 1.0):
        self._end = max(1, round(silence_seconds * RATE / BLOCK))
        self._levels = deque(maxlen=50)  # last 5 s, to follow the room noise
        self._preroll = deque(maxlen=3)
        self.reset()

    def reset(self):
        self._blocks, self._voiced, self._quiet = [], 0, 0
        self._preroll.clear()

    @property
    def talking(self) -> bool:
        return bool(self._blocks)

    def feed(self, block: np.ndarray):
        """Add one block. Returns the whole sentence once a pause ends it, else None."""
        level = float(np.sqrt(np.mean(block.astype(np.float64) ** 2)))
        floor = float(np.percentile(self._levels, 10)) if self._levels else 0.0
        self._levels.append(level)
        loud = level > max(self.MIN_LEVEL, floor * 3)

        if not self._blocks:
            if not loud:
                self._preroll.append(block)
                return None
            self._blocks = list(self._preroll)
            self._preroll.clear()

        self._blocks.append(block)
        self._voiced += loud
        self._quiet = 0 if loud else self._quiet + 1
        too_long = len(self._blocks) * BLOCK >= MAX_CHUNK_SECONDS * RATE
        if self._quiet < self._end and not too_long:
            return None
        sentence = np.concatenate(self._blocks) if self._voiced >= self.MIN_VOICED else None
        self.reset()
        return sentence


class Recorder:
    """Keeps the mic open with a short pre-roll so the first syllable is not clipped."""

    def __init__(self, device=None, silence_seconds=1.0, on_sentence=None, muted=lambda: False):
        import sounddevice as sd

        self.hands_free = False
        self._segmenter = Segmenter(silence_seconds)
        self._on_sentence = on_sentence
        self._muted = muted  # true while the app itself is talking

        self._lock = threading.Lock()
        self._preroll = deque(maxlen=3)
        self._blocks = None
        self._stream = sd.InputStream(
            samplerate=RATE, channels=1, dtype="int16", blocksize=BLOCK,
            device=device, callback=self._on_audio,
        )
        self._stream.start()

    def _on_audio(self, indata, frames, time_info, status):
        block = indata[:, 0].copy()
        sentence = None
        with self._lock:
            if self.hands_free:
                if self._muted():
                    self._segmenter.reset()
                else:
                    sentence = self._segmenter.feed(block)
            elif self._blocks is None:
                self._preroll.append(block)
            else:
                self._blocks.append(block)
        if sentence is not None:
            self._on_sentence(sentence)

    @property
    def talking(self) -> bool:
        return self.hands_free and self._segmenter.talking

    def set_hands_free(self, on: bool):
        with self._lock:
            self.hands_free = on
            self._blocks = None
            self._preroll.clear()
            self._segmenter.reset()

    def discard(self):
        """Drop a half-heard sentence."""
        with self._lock:
            self._segmenter.reset()

    def start(self):
        with self._lock:
            if self._blocks is None:
                self._blocks = list(self._preroll)
                self._preroll.clear()

    def stop(self) -> np.ndarray:
        with self._lock:
            blocks, self._blocks = self._blocks, None
        return np.concatenate(blocks) if blocks else np.zeros(0, dtype=np.int16)

    def close(self):
        self._stream.stop()
        self._stream.close()


def play(clip: bytes, devices: list, cancel: threading.Event) -> None:
    """Play one WAV clip on all devices at once. None means the default output."""
    import sounddevice as sd

    samples, rate = read_wav(clip)
    errors = []

    def run(device):
        for attempt in (1, 2):
            try:
                with sd.OutputStream(samplerate=rate, channels=samples.shape[1],
                                     dtype="int16", device=device) as stream:
                    step = rate // 10
                    for start in range(0, len(samples), step):
                        if cancel.is_set():
                            stream.abort()
                            return
                        stream.write(samples[start:start + step])
                return
            except Exception as error:
                # A device that is briefly busy often opens on the second try.
                if attempt == 2:
                    name = sd.query_devices(device, "output")["name"]
                    errors.append(f"{name}: {error}")  # surfaced to the caller below
                else:
                    time.sleep(0.3)

    threads = [threading.Thread(target=run, args=(d,), daemon=True) for d in devices]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    if errors:
        raise RuntimeError(f"Could not play audio on {errors[0]}. Restart VoiceBridge "
                           "after plugging in or removing headphones.")
