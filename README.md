# VoiceBridge

Speak Malayalam; the other people in your meeting hear English.

![How VoiceBridge works](docs/how-it-works.gif)

*The animation is an illustration of the flow, not a screen recording.*

## How it works

1. **Mic**: you hold F9 and speak Malayalam (or turn on hands-free and just speak).
2. **Speech to text**: your recording is sent to Sarvam AI, which writes down the Malayalam.
3. **Translate**: Sarvam AI translates that text into English. Your job role and terms from `context.txt` help it choose the right words.
4. **Voice**: Sarvam AI turns the English into speech. By default it is a standard voice; with a
   cloned voice (see below) the English sounds like the speaker.
5. **Meeting**: the speech is played into a virtual audio cable (VB-CABLE). In Meet, Zoom or Teams you
   choose **CABLE Output** as your microphone, so the others hear the English as if you said it.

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

## Setup

In a PowerShell terminal, type `.\` before the script names (`.\run.bat`).

1. Run `setup.bat`.
2. Create a key at https://dashboard.sarvam.ai and put it in `.env` as `SARVAM_API_KEY`.
3. Run `run.bat --selftest`. It should print an English translation.
4. Install VB-CABLE from https://vb-audio.com/Cable/ (run the installer as administrator, then restart).
5. In Windows sound settings, make sure your speakers and real mic are still the defaults.
6. Run `run.bat --check`. It should say the virtual cable was found.
7. In Meet, Zoom or Teams, set the **microphone** to **CABLE Output**. Leave the speaker as your headphones.

## Use

Run `run.bat`. Hold **F9**, speak Malayalam, release; the English is spoken right away.
**F10** stops the voice or discards a sentence.

Tick "Hands-free" to speak without a key: a pause of about a second ends the sentence.
Tick "read before sending" to check the English first, then press **F8** to send it.

Put your job role, names and technical terms in `context.txt` before a meeting.

## Speak in your own voice, or in the voice of a reference speaker

Run `.\run.bat --clone-voice`, read the text aloud, and confirm the upload. Your recording is sent to
Sarvam AI and saved as a voice on your account. To use an existing recording of the speaker instead (a clear .wav, 10-30 seconds, Malayalam is fine), run
`.\run.bat --clone-voice-file path\to\speaker.wav`. Only use voices you have permission to copy.
Clear `CLONE_VOICE_ID` in `.env` to go back to the
standard voice; delete the saved voice in the Sarvam dashboard.

## Good to know

- Use headphones, so the mic does not pick up the meeting.
- There is a delay of some seconds after each sentence. Speak in short sentences, and tell the
  other side you are using a translator. Check that an interviewer allows it.
- Without VB-CABLE the app runs in test mode and plays English on your speakers.
- Your audio and text are sent to Sarvam AI for processing, and use is billed to your account.

## Tests

    .venv\Scripts\python -m unittest discover -s tests
