# Benchmarks

No results are published here yet: they depend on your microphone, your connection and your Sarvam plan,
so run them on your own recordings.

## 1. Record samples

Make 10 or more short recordings (5-20 s) of real Malayalam sentences, at least some in a noisy place.
Save each as a 16 kHz mono `.wav` in a folder, for example `samples/` (the folder is not uploaded to
GitHub, `*.wav` is ignored), with two text files next to each:

    samples/q1.wav       the recording
    samples/q1.txt       what was said, typed in Malayalam
    samples/q1.en.txt    a good English translation (optional: chrF, BLEU)
    samples/q1.terms.txt English technical terms that must appear, one per line (optional)
    samples/terms.txt    terms that apply to every sample (optional)

## 2. Run

    .\run.bat --benchmark samples --repeat 3 --semantic

This calls Sarvam AI for every sample, so it uses your credits and uploads the recordings.
`--semantic` is optional and adds one more call per sample to ask a model whether the meaning was kept.
The result is printed and saved as `docs/benchmarks/report.html` (open it in a browser) and `latest.md`.
Both contain the text of your recordings, so they are in `.gitignore` and are not uploaded.

## What is measured

| Measure | Meaning |
|---|---|
| Word / character error rate | Speech recognition mistakes against your typed transcript (lower is better). Character rate is fairer for long Malayalam words. |
| chrF | How close the English is to your reference translation, 0-100 (higher is better). It is a rough score; read some outputs too. |
| BLEU | Word-level n-gram overlap with the reference, 0-100. Stricter than chrF about wording. |
| Technical terms | Share of the terms you listed that appear in the English (whole word, any case). |
| Meaning score | 1-5 from a model (`--semantic`). A hint only: it is the same model family that translates. |
| Failure analysis | Each sample is checked against thresholds (in `voicebridge/evallab/failures.py`) and named: api_error, no_speech, stt_errors, missing_terms, low_translation, meaning_changed, slow. |
| Stage times | Seconds for speech to text, translation and English speech generation, with mean, median and 95th percentile. |
| Delay | From the end of your sentence until the English audio is ready to play. |

## Latency work

The app logs the time of each stage for every sentence (numbers only, never the words) to
`.tmp/voicebridge.log`, so you can see which stage is slowest in a real meeting.

What is already done to cut waiting time without changing the translation:

- The next sentence is translated while the previous one is still playing (two background workers).
- Long recordings (over 28 s) are sent to speech-to-text in pieces side by side, not one by one.
- Long English text is sent to text-to-speech in pieces side by side; the order is kept.

Not done, because it would need measuring first and may cost quality: streaming the translation,
starting playback before the whole sentence is generated, and a smaller or faster translation model.
Use the benchmark numbers to decide.
