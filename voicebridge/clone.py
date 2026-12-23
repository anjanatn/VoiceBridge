"""One-time setup: record your voice and save a copy of it with Sarvam."""
import re
from pathlib import Path

import numpy as np

from . import audio
from .config import ROOT
from .sarvam import Sarvam

RATE = 24000
SECONDS = 15
SCRIPT = (
    "Hello, this is my normal speaking voice. I am happy to join the meeting today. "
    "I will explain my work clearly and answer your questions one by one. "
    "Please let me know if you would like me to repeat anything."
)


def save_setting(path: Path, key: str, value: str) -> None:
    text = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    line = f"{key}={value}"
    text, found = re.subn(rf"(?m)^{key}=.*$", lambda _: line, text)
    if not found:
        text = text.rstrip("\n") + f"\n\n{line}\n"
    path.write_text(text, encoding="utf-8")


def clone_voice(config) -> None:
    import sounddevice as sd

    print("This records your voice and uploads it to Sarvam AI to create a copy of it.")
    print("Record only your own voice, in a quiet room.\n")
    print(f"Read this aloud, naturally, for about {SECONDS} seconds:\n\n  {SCRIPT}\n")
    input("Press Enter, then start reading...")
    device = audio.find_device(config.mic_device, "input")
    samples = sd.rec(RATE * SECONDS, samplerate=RATE, channels=1, dtype="int16", device=device)
    sd.wait()
    samples = samples[:, 0]
    if np.abs(samples.astype(np.int32)).max() < 1500:
        print("That was too quiet. Move closer to the mic and try again.")
        return
    if input("Done. Upload this recording? (y/n) ").strip().lower() != "y":
        print("Nothing was uploaded.")
        return
    voice_id = Sarvam(config.api_key).create_voice(audio.to_wav(samples, RATE), "my-voice")
    save_setting(ROOT / ".env", "CLONE_VOICE_ID", voice_id)
    print("Saved. VoiceBridge will now speak in your voice. Start it with run.bat")


def clone_voice_from_file(config, path: str) -> None:
    """Make the English voice sound like the speaker in an existing recording (WAV, Malayalam is fine)."""
    file = Path(path)
    if file.suffix.lower() != ".wav" or not file.is_file():
        print("Give the path of an existing .wav recording of the speaker.")
        return
    wav = file.read_bytes()
    samples, rate = audio.read_wav(wav)
    seconds = len(samples) / rate
    if seconds < 5:
        print(f"The recording is only {seconds:.1f} s. Use 10-30 s of clear speech.")
        return
    print(f"Reference: {file.name}, {seconds:.1f} s. It will be uploaded to Sarvam AI to make a voice copy.")
    if input("Only use a voice you have permission to copy. Upload? (y/n) ").strip().lower() != "y":
        print("Nothing was uploaded.")
        return
    voice_id = Sarvam(config.api_key).create_voice(wav, "reference-voice")
    save_setting(ROOT / ".env", "CLONE_VOICE_ID", voice_id)
    print("Saved. The English will now be spoken in that speaker's voice. Start it with run.bat")
