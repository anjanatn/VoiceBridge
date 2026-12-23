import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _read_env_file(path: Path) -> dict:
    values = {}
    if path.exists():
        # utf-8-sig: Notepad may add a byte-order mark
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip().strip('"')
    return values


@dataclass
class Config:
    api_key: str
    speaker: str
    pace: float
    mic_device: str
    meeting_device: str
    monitor_device: str
    talk_key: str
    send_key: str
    stop_key: str
    context: str
    hands_free: bool
    silence_seconds: float
    clone_voice_id: str
    source_language: str = "ml-IN"
    own_voice_only: bool = True


def load(root: Path = ROOT) -> Config:
    env = _read_env_file(root / ".env")

    def get(name, default=""):
        return env.get(name, os.environ.get(name, default))

    context = ""
    context_file = root / "context.txt"
    if context_file.exists():
        lines = context_file.read_text(encoding="utf-8-sig").splitlines()
        context = "\n".join(l for l in lines if not l.startswith("#")).strip()

    return Config(
        api_key=get("SARVAM_API_KEY"),
        speaker=get("TTS_SPEAKER", "shubh_en_narration"),
        pace=float(get("TTS_PACE") or 1.0),
        mic_device=get("MIC_DEVICE"),
        meeting_device=get("MEETING_DEVICE", "CABLE Input"),
        monitor_device=get("MONITOR_DEVICE"),
        talk_key=get("TALK_KEY", "f9").lower(),
        send_key=get("SEND_KEY", "f8").lower(),
        stop_key=get("STOP_KEY", "f10").lower(),
        context=context,
        hands_free=get("HANDS_FREE", "false").lower() in ("1", "true", "yes", "on"),
        silence_seconds=float(get("SILENCE_SECONDS") or 1.0),
        clone_voice_id=get("CLONE_VOICE_ID"),
        source_language=get("SOURCE_LANGUAGE", "ml-IN"),
        own_voice_only=get("OWN_VOICE_ONLY", "true").lower() in ("1", "true", "yes", "on"),
    )
