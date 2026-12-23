"""Measure speech recognition accuracy, translation quality and delay on your own recordings.

Folder layout (one trio per sample; the .en.txt file is optional):
    samples/q1.wav       16 kHz mono recording of someone speaking Malayalam
    samples/q1.txt       what was said, written in Malayalam (the reference transcript)
    samples/q1.en.txt    a good English translation (the reference translation)
"""
import statistics
import time
from collections import Counter
from pathlib import Path

from . import audio
from .sarvam import Sarvam


def edit_distance(a, b) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[-1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def _error_rate(reference: str, guess: str, unit) -> float:
    ref, hyp = unit(reference), unit(guess)
    return edit_distance(ref, hyp) / max(len(ref), 1)


def _normalise(text: str) -> str:
    return " ".join("".join(c for c in text.lower() if c.isalnum() or c.isspace()).split())


def wer(reference: str, guess: str) -> float:
    """Word error rate: 0 is perfect, 1 means as many mistakes as words."""
    return _error_rate(_normalise(reference), _normalise(guess), str.split)


def cer(reference: str, guess: str) -> float:
    """Character error rate (fairer than WER for Malayalam, which has very long words)."""
    return _error_rate(_normalise(reference), _normalise(guess), list)


def chrf(reference: str, guess: str, max_n: int = 6, beta: float = 2.0) -> float:
    """chrF translation score from 0 to 100 (higher is better): overlap of character n-grams."""
    ref, hyp = _normalise(reference).replace(" ", ""), _normalise(guess).replace(" ", "")
    precisions, recalls = [], []
    for n in range(1, max_n + 1):
        r = Counter(ref[i:i + n] for i in range(len(ref) - n + 1))
        h = Counter(hyp[i:i + n] for i in range(len(hyp) - n + 1))
        if not r or not h:
            continue
        match = sum((r & h).values())
        precisions.append(match / sum(h.values()))
        recalls.append(match / sum(r.values()))
    if not precisions:
        return 0.0
    p, r = statistics.mean(precisions), statistics.mean(recalls)
    if p + r == 0:
        return 0.0
    return 100 * (1 + beta ** 2) * p * r / (beta ** 2 * p + r)


def percentile(values, q: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, round(q * (len(values) - 1)))]


def run_sample(client: Sarvam, config, wav_path: Path) -> dict:
    samples, rate = audio.read_wav(wav_path.read_bytes())
    if rate != audio.RATE:
        raise ValueError(f"{wav_path.name} is {rate} Hz; record or convert it to {audio.RATE} Hz mono.")
    t0 = time.perf_counter()
    said = client.transcribe_all([audio.to_wav(c) for c in audio.split_long(samples)])
    t1 = time.perf_counter()
    english = client.to_english(said, config.context) if said else ""
    t2 = time.perf_counter()
    clips = client.speak(english, config.speaker, config.pace) if english else []
    t3 = time.perf_counter()
    spoken = sum(len(s) / r for s, r in (audio.read_wav(c) for c in clips))
    return {"name": wav_path.stem, "said": said, "english": english, "audio_s": len(samples) / rate,
            "stt": t1 - t0, "translate": t2 - t1, "tts": t3 - t2, "total": t3 - t0, "spoken_s": spoken}


def run(client: Sarvam, config, folder: str, repeat: int = 1, report: str = "") -> None:
    wavs = sorted(Path(folder).glob("*.wav"))
    if not wavs:
        print(f"No .wav files in {folder}. See the layout in voicebridge/benchmark.py.")
        return
    rows = []
    for wav in wavs:
        ref = wav.with_suffix(".txt")
        ref_en = wav.with_suffix(".en.txt")
        for _ in range(repeat):
            row = run_sample(client, config, wav)
            if ref.exists():
                reference = ref.read_text(encoding="utf-8-sig").strip()
                row["wer"], row["cer"] = wer(reference, row["said"]), cer(reference, row["said"])
            if ref_en.exists():
                row["chrf"] = chrf(ref_en.read_text(encoding="utf-8-sig").strip(), row["english"])
            rows.append(row)
            print(f"{row['name']}: stt {row['stt']:.1f}s  translate {row['translate']:.1f}s  "
                  f"tts {row['tts']:.1f}s  total {row['total']:.1f}s")
    text = summarise(rows)
    print("\n" + text)
    if report:
        Path(report).parent.mkdir(parents=True, exist_ok=True)
        Path(report).write_text(text, encoding="utf-8")
        print(f"Saved {report}")


def summarise(rows) -> str:
    def col(key):
        return [r[key] for r in rows if key in r]

    lines = [f"# Benchmark: {len(rows)} runs on {len({r['name'] for r in rows})} samples", "",
             "| Measure | Mean | Median | 95th percentile |", "|---|---|---|---|"]
    for label, key, unit in (("Speech to text", "stt", "s"), ("Translation", "translate", "s"),
                             ("English speech generation", "tts", "s"),
                             ("**Delay until English is ready to play**", "total", "s")):
        v = col(key)
        lines.append(f"| {label} | {statistics.mean(v):.2f} {unit} | {statistics.median(v):.2f} {unit} "
                     f"| {percentile(v, 0.95):.2f} {unit} |")
    lines.append("")
    if col("wer"):
        lines.append(f"- Word error rate (lower is better): {statistics.mean(col('wer')):.1%}")
        lines.append(f"- Character error rate (lower is better): {statistics.mean(col('cer')):.1%}")
    if col("chrf"):
        lines.append(f"- Translation chrF (0-100, higher is better): {statistics.mean(col('chrf')):.1f}")
    lines += ["", "Delay is measured from the end of your sentence to the moment the English audio is "
              "ready, and does not include the time you spend speaking or the length of the English clip."]
    return "\n".join(lines) + "\n"
