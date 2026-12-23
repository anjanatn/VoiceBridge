# Benchmarks

No results are published here yet: they depend on your microphone, your connection and your Sarvam plan,
so run them on your own recordings.

## 1. Record samples

Make 10 or more short recordings (5-20 s) of real Malayalam sentences, at least some in a noisy place.
Save each as a 16 kHz mono `.wav` in a folder, for example `samples/` (the folder is not uploaded to
GitHub, `*.wav` is ignored), with two text files next to each:

    samples/q1.wav       the recording
    samples/q1.txt       what was said, typed in Malayalam
    samples/q1.en.txt    a good English translation (optional, needed for the translation score)

## 2. Run

    .\run.bat --benchmark samples --repeat 3

This calls Sarvam AI for every sample, so it uses your credits and uploads the recordings.
The result is printed and saved to `docs/benchmarks/latest.md`.

## What is measured

| Measure | Meaning |
|---|---|
| Word / character error rate | Speech recognition mistakes against your typed transcript (lower is better). Character rate is fairer for long Malayalam words. |
| chrF | How close the English is to your reference translation, 0-100 (higher is better). It is a rough score; read some outputs too. |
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
