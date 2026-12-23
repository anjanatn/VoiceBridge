# Recording a mock interview demo

A recording shows the whole thing working better than text. It has to be recorded on your own machine, with
your own voice. Follow these steps.

## Setup

1. Run `.\run.bat --check` and make sure the virtual cable is found.
2. Save a voice: `.\run.bat --clone-voice` (see the README), since the app speaks only in a cloned voice.
3. Open two things side by side: VoiceBridge and a meeting app (Meet, Zoom or Teams). In the meeting app set the microphone to **CABLE Output**.
4. Ask a friend to be the interviewer on another device or account, so they really hear the call. Tell them
   they are in a demo and that translation is being used.
5. Use headphones.

## Record

Use any screen recorder that can capture the meeting audio (OBS Studio is free). Capture the meeting window,
the VoiceBridge window and, if you can, the interviewer's side or their reaction.

Suggested script (about 2 minutes), speaking Malayalam:

1. Greeting and a one-line introduction of yourself.
2. Answer "Tell me about a project you worked on."
3. Answer a technical question with a few English technical terms, to show code-mixed speech and `context.txt`.
4. One sentence in a noisy place (play background noise nearby) if you want to show that.
5. Use "read before sending" once: show the English on screen, press F8.
6. Press F10 once to discard a sentence.

## Share it

Convert a short clip to a GIF or MP4, put it in `docs/` and link it from the README, for example:

    ![Mock interview demo](docs/demo.gif)

Large videos are better kept out of the repo: upload to YouTube or a GitHub release and link it. Do not
record other people without their permission, and do not show your API key (`.env`) on screen.
