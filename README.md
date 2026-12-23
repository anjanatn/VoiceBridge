# VoiceBridge: real-time Malayalam to English voice translator for meetings and interviews

**VoiceBridge is an open-source, real-time speech-to-speech translator.** You speak Malayalam; the other
people in your Google Meet, Zoom or Microsoft Teams call hear English, spoken in your own cloned voice. It
uses [Sarvam AI](https://www.sarvam.ai) for Malayalam speech recognition, translation and text-to-speech,
and runs on Windows with a virtual microphone (VB-CABLE). It can also be set up for other Indian languages
such as Hindi, Tamil and Telugu.

![VoiceBridge: speak Malayalam, the meeting hears English (animated diagram of microphone, speech recognition, translation, voice and meeting)](docs/how-it-works.gif)

*The animation is an illustration of the flow, not a screen recording.*

## How it works

1. **Mic**: you hold F9 and speak Malayalam (or turn on hands-free and just speak).
2. **Speech to text**: your recording is sent to Sarvam AI, which writes down the Malayalam.
3. **Translate**: Sarvam AI translates that text into English. Your job role and terms from `context.txt` help it choose the right words.
4. **Voice**: Sarvam AI turns the English into speech. It is spoken in a cloned voice, yours or a
   reference speaker's (see "Speak in your own voice" below).
5. **Meeting**: the speech is played into a virtual audio cable (VB-CABLE). In Meet, Zoom or Teams you
   choose **CABLE Output** as your microphone, so the others hear the English as if you said it.

```
VoiceBridge
 |- Speech Recognition   (Sarvam speech-to-text)
 |- Translation          (Sarvam chat model + your context.txt)
 |- TTS                  (Sarvam text-to-speech, cloned voice)
 '- Evaluation Lab       (voicebridge/evallab, run with --benchmark)
      |- WER / CER                 speech recognition errors
      |- chrF / BLEU               translation score against your reference English
      |- Technical term validation required terms present in the English
      |- Semantic consistency      model-rated meaning check (--semantic)
      |- Latency analytics         per-stage mean / median / 95th percentile
      |- Failure analysis          named problems with what to try
      '- HTML evaluation report    docs/benchmarks/report.html
```

Everything is in the `voicebridge/` folder: `app.py` (window and keys), `audio.py` (recording and playback),
`pipeline.py` (the steps above), `sarvam.py` (the Sarvam AI calls), `clone.py` (voice copying).


## Other languages

Malayalam is the default, but the language you speak is a setting. In `.env` set `SOURCE_LANGUAGE` to
another code, for example `hi-IN` (Hindi), `ta-IN` (Tamil), `te-IN` (Telugu), `kn-IN` (Kannada),
`bn-IN` (Bengali), `mr-IN` (Marathi), `gu-IN` (Gujarati), `pa-IN` (Punjabi) or `od-IN` (Odia). The window
heading, the speech recognition and the translation prompt all follow it. The other side still hears
English. To add a language, add its Sarvam code to `LANGUAGES` in `voicebridge/sarvam.py`. Only Malayalam
has been tried by the author; check the other languages against Sarvam's supported list. Making the
*listening* language selectable too (for example English in, Hindi out) would need changes in `sarvam.py`
and `pipeline.py`.

## What makes it different

Built-in meeting translators (such as Google Meet's) and general translator apps are good, but they are
tied to one platform, one plan or one vendor's defaults. VoiceBridge is built around one person speaking
in a high-stakes meeting such as an interview:

- **Works in any meeting app.** It speaks through a virtual microphone, so Meet, Zoom, Teams or any
  other app works, and nobody needs a paid plan or to turn anything on. You are the only one who installs it.
- **Faithful, not creative.** The translation prompt forbids adding skills, numbers or claims you did not
  say, and forbids answering a question it hears; it only translates. Fillers and repetitions are removed.
- **Your own vocabulary.** `context.txt` holds your job role, names and technical terms, so they are
  spelled and translated correctly. Mixed Malayalam and English speech ("code-mix") is handled.
- **Remembers the conversation.** Recent sentences are sent along with the new one, so "it" and "that"
  are translated in context.
- **You stay in control.** Tick "read before sending" to check the English and press F8 to send it, or
  F10 to discard it. Nothing reaches the meeting until you allow it.
- **Your voice, or a reference voice.** Speak the English in your own voice or in the voice from a
  reference recording, made through Sarvam AI (see below).
- **No echo loop.** The microphone is muted while the English is playing, so the app does not
  translate its own voice.
- **Push-to-talk or hands-free.** Hold a key, or let a pause of about a second end each sentence.
- **Careful with your data.** The API key stays in your local `.env`, speech and translations are not
  written to the log, and cloning asks for confirmation before uploading. Be aware that your audio, the
  text, and your voice sample are all sent to Sarvam AI; nothing is processed fully offline.
- **Built for Indian languages.** Sarvam AI's models are made for Indian speech, accents and
  code-mixing, and the language you speak is a setting (see "Other languages").
- **Tried in noisy places.** The author tried it in a noisy environment and found it usable. That was
  informal, not a measurement: no numbers are published yet, and results depend on your microphone,
  so a headset mic close to your mouth is still the best choice.
- **Safe to try.** Without VB-CABLE it runs in test mode and plays the English on your speakers.

## Setup

In a PowerShell terminal, type `.\` before the script names (`.\run.bat`).

1. Run `setup.bat`.
2. Create a key at https://dashboard.sarvam.ai and put it in `.env` as `SARVAM_API_KEY`.
3. Run `run.bat --selftest`. It should print an English translation.
4. Install VB-CABLE from https://vb-audio.com/Cable/ (run the installer as administrator, then restart).
5. In Windows sound settings, make sure your speakers and real mic are still the defaults.
6. Run `run.bat --check`. It should say the virtual cable was found.
7. Save a voice, because the English is spoken only in a cloned voice: run `.\run.bat --clone-voice`
   (record yourself) or `.\run.bat --clone-voice-file speaker.wav` (see "Speak in your own voice" below).
8. In Meet, Zoom or Teams, set the **microphone** to **CABLE Output**. Leave the speaker as your headphones.

## Use

Run `run.bat`. Hold **F9**, speak Malayalam, release; the English is spoken right away.
**F10** stops the voice or discards a sentence.

Tick "Hands-free" to speak without a key: a pause of about a second ends the sentence.
Tick "read before sending" to check the English first, then press **F8** to send it. An unsent sentence
stays until a newer one has been translated; then it is replaced and the window log says so.

Put your job role, names and technical terms in `context.txt` before a meeting.

## Speak in your own voice, or in the voice of a reference speaker

By default (`OWN_VOICE_ONLY=true` in `.env`) the English is spoken **only** in a cloned voice, yours or a
reference speaker's, and never in a standard voice. VoiceBridge will not start until one is saved, and shows
how to create it. Set `OWN_VOICE_ONLY=false` to allow the standard voice again.

Run `.\run.bat --clone-voice`, read the text aloud, and confirm the upload. Your recording is sent to
Sarvam AI and saved as a voice on your account. To use an existing recording of the speaker instead (a clear .wav, 10-30 seconds, Malayalam is fine), run
`.\run.bat --clone-voice-file path\to\speaker.wav`. Only use voices you have permission to copy.
To go back to the standard voice, clear `CLONE_VOICE_ID` in `.env` and set `OWN_VOICE_ONLY=false`; delete the saved voice in the Sarvam dashboard.

## Benchmarks, speed and a demo

- **Evaluation Lab:** `.\run.bat --benchmark samples` (add `--semantic` for a model-rated meaning check)
  scores your own recordings: WER and CER, chrF and BLEU, technical-term validation, latency per stage,
  and a failure analysis, then writes an HTML report you open in a browser. The report holds your
  recordings' text, so it is not uploaded to GitHub.
  See [docs/benchmarks/](docs/benchmarks/README.md). No results are published yet; run it on your samples.
- **Speed:** the app logs the time of every stage per sentence, translates the next sentence while the
  last one plays, and handles long recordings and long text in parallel. Details are in the same file.
- **Demo:** [docs/DEMO.md](docs/DEMO.md) is a step-by-step guide to recording a mock interview where you
  speak Malayalam and the interviewer hears English. A real recording is not in the repo yet.

## Questions people ask

**Can I speak Malayalam in a Zoom, Google Meet or Teams interview and have the other person hear English?**
Yes, that is what VoiceBridge is for. Set the microphone in the meeting app to the virtual cable (CABLE Output).

**Is there a Malayalam speech-to-speech translator that works in any meeting app?**
VoiceBridge works through a virtual microphone, so it does not depend on the meeting app or on anyone's plan.

**Does it translate other Indian languages?**
The language you speak is a setting (Hindi, Tamil, Telugu and more); only Malayalam has been tried by the author.

**Does it sound like me?**
Yes, if you save your voice with `--clone-voice`; the English is spoken in the cloned voice.

**Is it free?**
The code is free to read and run. It calls Sarvam AI, which is billed to your own account.

## Good to know

- Use headphones, so the mic does not pick up the meeting.
- There is a delay of some seconds after each sentence. Speak in short sentences, and tell the
  other side you are using a translator. Check that an interviewer allows it.
- Without VB-CABLE the app runs in test mode and plays English on your speakers.
- Your audio and text are sent to Sarvam AI for processing, and use is billed to your account.

## Status and known limits

- Tried by the author on Windows with Malayalam only; no benchmark numbers or demo recording are published yet.
- The Evaluation Lab keeps Malayalam vowel signs and the virama when scoring, so words that differ by a
  vowel sign count as different (covered by tests).
- Only one unsent preview is kept; a newer sentence replaces it rather than queueing.
- The meaning score is a model's opinion, not proof of a correct translation.
- The automatic test workflow (`.github/workflows/tests.yml`) is not on GitHub yet; run the tests locally
  with the command under "Tests".
- Check that an employer or interviewer allows a translation tool, and tell them the voice is generated.

## License

MIT, see [LICENSE](LICENSE). The cloned-voice and benchmark features send audio to a third-party service;
only use voices you have permission to copy, and tell the people you meet that a translator is in use and that
the English voice is generated.

## Tests

    .venv\Scripts\python -m unittest discover -s tests
