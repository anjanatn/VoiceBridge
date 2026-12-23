"""Evaluation Lab runner: score VoiceBridge on your own recordings.

Folder layout (one set per sample; everything except the .wav is optional):
    samples/q1.wav        16 kHz mono recording of someone speaking Malayalam
    samples/q1.txt        what was said, typed in Malayalam      -> WER / CER
    samples/q1.en.txt     a good English translation             -> chrF / BLEU
    samples/q1.terms.txt  English technical terms that must appear, one per line
    samples/terms.txt     terms that apply to every sample in the folder
"""
import statistics
import time
from pathlib import Path

from . import audio
from .evallab import report
from .evallab.failures import analyse
from .evallab.metrics import bleu, cer, check_terms, chrf, percentile, wer  # noqa: F401 (re-exported)
from .sarvam import Sarvam


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig").strip() if path.exists() else ""


def _terms(wav: Path) -> list:
    lines = _read(wav.with_suffix(".terms.txt")).splitlines() + _read(wav.parent / "terms.txt").splitlines()
    return [l.strip() for l in lines if l.strip() and not l.startswith("#")]


def run_sample(client: Sarvam, config, wav_path: Path, semantic: bool = False) -> dict:
    row = {"name": wav_path.stem}
    try:
        samples, rate = audio.read_wav(wav_path.read_bytes())
        if rate != audio.RATE:
            raise ValueError(f"{wav_path.name} is {rate} Hz; convert it to {audio.RATE} Hz mono.")
        t0 = time.perf_counter()
        said = client.transcribe_all([audio.to_wav(c) for c in audio.split_long(samples)])
        t1 = time.perf_counter()
        english = client.to_english(said, config.context) if said else ""
        t2 = time.perf_counter()
        clips = client.speak(english, config.speaker, config.pace) if english else []
        t3 = time.perf_counter()
        row.update(said=said, english=english, audio_s=len(samples) / rate, stt=t1 - t0,
                   translate=t2 - t1, tts=t3 - t2, total=t3 - t0,
                   spoken_s=sum(len(s) / r for s, r in (audio.read_wav(c) for c in clips)))
        reference, reference_en = _read(wav_path.with_suffix(".txt")), _read(wav_path.with_suffix(".en.txt"))
        if reference:
            row["wer"], row["cer"] = wer(reference, said), cer(reference, said)
        if reference_en:
            row["chrf"], row["bleu"] = chrf(reference_en, english), bleu(reference_en, english)
        terms = _terms(wav_path)
        if terms:
            row["terms"] = check_terms(terms, english)
        if semantic and said and english:
            row["semantic"] = client.judge_meaning(reference or said, english, reference_en)
    except Exception as error:
        row["error"] = str(error)
    return row


def run(client: Sarvam, config, folder: str, repeat: int = 1, report_dir: str = "",
        semantic: bool = False) -> None:
    wavs = sorted(Path(folder).glob("*.wav"))
    if not wavs:
        print(f"No .wav files in {folder}. See the layout in voicebridge/benchmark.py.")
        return
    rows = []
    for wav in wavs:
        for _ in range(repeat):
            row = run_sample(client, config, wav, semantic)
            rows.append(row)
            if row.get("error"):
                print(f"{row['name']}: FAILED {row['error']}")
            else:
                print(f"{row['name']}: stt {row['stt']:.1f}s  translate {row['translate']:.1f}s  "
                      f"tts {row['tts']:.1f}s  total {row['total']:.1f}s")
    text = summarise(rows)
    print("\n" + text)
    for row in rows:
        for category, detail in analyse(row):
            print(f"  problem in {row['name']}: {category} ({detail})")
    if report_dir:
        out = Path(report_dir)
        out.mkdir(parents=True, exist_ok=True)
        (out / "latest.md").write_text(text, encoding="utf-8")
        (out / "report.html").write_text(report.build(rows, semantic_used=semantic), encoding="utf-8")
        print(f"Saved {out / 'report.html'} (open it in a browser) and {out / 'latest.md'}")


def summarise(rows) -> str:
    good = [r for r in rows if not r.get("error")]

    def col(key):
        return [r[key] for r in good if key in r]

    lines = [f"# Benchmark: {len(rows)} runs on {len({r['name'] for r in rows})} samples "
             f"({len(rows) - len(good)} failed)", ""]
    if good:
        lines += ["| Measure | Mean | Median | 95th percentile |", "|---|---|---|---|"]
        for label, key in (("Speech to text", "stt"), ("Translation", "translate"),
                           ("English speech generation", "tts"),
                           ("**Delay until English is ready to play**", "total")):
            v = col(key)
            lines.append(f"| {label} | {statistics.mean(v):.2f} s | {statistics.median(v):.2f} s "
                         f"| {percentile(v, 0.95):.2f} s |")
    lines.append("")
    for label, key, unit in (("Word error rate (lower is better)", "wer", "%"),
                             ("Character error rate (lower is better)", "cer", "%")):
        if col(key):
            lines.append(f"- {label}: {statistics.mean(col(key)):.1%}")
    for label, key in (("Translation chrF (0-100, higher is better)", "chrf"),
                       ("Translation BLEU (0-100, higher is better)", "bleu")):
        if col(key):
            lines.append(f"- {label}: {statistics.mean(col(key)):.1f}")
    terms = [r["terms"]["score"] for r in good if r.get("terms") and r["terms"]["score"] is not None]
    if terms:
        lines.append(f"- Technical terms kept: {statistics.mean(terms):.0%}")
    meaning = [r["semantic"]["score"] for r in good if r.get("semantic")]
    if meaning:
        lines.append(f"- Meaning score (1-5, model opinion): {statistics.mean(meaning):.1f}")
    lines += ["", "Delay is measured from the end of your sentence to the moment the English audio is "
              "ready; it does not include your speaking time or the length of the English clip."]
    return "\n".join(lines) + "\n"
