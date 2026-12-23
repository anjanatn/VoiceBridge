# VoiceBridge

Speak Malayalam; the other people in your meeting hear English.

    mic -> Sarvam speech-to-text -> Sarvam translation -> Sarvam voice -> virtual cable -> Meet/Zoom/Teams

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

## Speak in your own voice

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
