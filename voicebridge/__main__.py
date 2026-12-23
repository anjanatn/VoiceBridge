import argparse
import sys

from . import audio, config as config_module


def check(config) -> None:
    print("API key:", "set" if config.api_key else "MISSING (add it to .env)")
    for kind in ("input", "output"):
        print(f"\n{kind.title()} devices:")
        for _, name in audio.list_devices(kind):
            print("  ", name)
    found = audio.find_device(config.meeting_device, "output") is not None
    print(f"\nVirtual cable '{config.meeting_device}':", "found" if found else "NOT FOUND")


def selftest(config) -> None:
    """One real call to each Sarvam service, without using the mic or speakers."""
    from .sarvam import Sarvam

    client = Sarvam(config.api_key)
    english = client.to_english("എനിക്ക് Python-ൽ രണ്ട് വർഷത്തെ experience ഉണ്ട്.")
    print("Translation:", english)
    clip = client.speak(english, config.speaker, config.pace)[0]
    samples, rate = audio.read_wav(clip)
    print(f"Speech: {len(samples) / rate:.1f} s of audio at {rate} Hz")
    # Feed the English speech back in; this only proves the speech-to-text call is accepted.
    print("Speech-to-text reply:", client.transcribe(clip))


from .sarvam import Sarvam


def main() -> None:
    parser = argparse.ArgumentParser(prog="voicebridge")
    parser.add_argument("--check", action="store_true", help="list audio devices")
    parser.add_argument("--selftest", action="store_true", help="test the API key and services")
    parser.add_argument("--clone-voice", action="store_true", help="copy your own voice")
    parser.add_argument("--clone-voice-file", metavar="WAV", help="copy the voice in a reference .wav recording")
    parser.add_argument("--benchmark", metavar="FOLDER", help="measure accuracy and delay on your recordings")
    parser.add_argument("--semantic", action="store_true", help="in --benchmark, also ask a model to rate meaning (extra API calls)")
    parser.add_argument("--repeat", type=int, default=1, help="times to run each sample in --benchmark")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    config = config_module.load()

    if args.check:
        check(config)
        return
    if not config.api_key:
        message = "No API key. Copy .env.example to .env and set SARVAM_API_KEY."
        if not (args.selftest or args.clone_voice or args.clone_voice_file or args.benchmark):
            from tkinter import Tk, messagebox
            Tk().withdraw()
            messagebox.showerror("VoiceBridge", message)
        sys.exit(message)
    if args.selftest:
        selftest(config)
        return
    if args.benchmark:
        from . import benchmark
        client = Sarvam(config.api_key, voice_id=config.clone_voice_id, language=config.source_language)
        benchmark.run(client, config, args.benchmark, args.repeat, "docs/benchmarks", args.semantic)
        return
    if args.clone_voice:
        from .clone import clone_voice
        clone_voice(config)
        return
    if args.clone_voice_file:
        from .clone import clone_voice_from_file
        clone_voice_from_file(config, args.clone_voice_file)
        return
    if config.own_voice_only and not config.clone_voice_id:
        message = ("No voice saved yet. VoiceBridge speaks only in your own voice (or a reference speaker's).\n\n"
                   "Run  run.bat --clone-voice  (record yourself) or\n"
                   "run.bat --clone-voice-file speaker.wav  (use a recording), then start it again.\n\n"
                   "To allow the standard voice, set OWN_VOICE_ONLY=false in .env.")
        from tkinter import Tk, messagebox
        Tk().withdraw()
        messagebox.showerror("VoiceBridge", message)
        sys.exit(message)
    from .app import run
    run(config)


if __name__ == "__main__":
    main()
