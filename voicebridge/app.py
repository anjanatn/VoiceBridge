"""Desktop window with global push-to-talk keys."""
import logging
import queue
import tkinter as tk
from tkinter import scrolledtext

from pynput import keyboard

from . import audio
from .config import ROOT
from .pipeline import Pipeline
from .sarvam import LANGUAGES, Sarvam


def output_devices(config):
    """Return (devices to play on, warning or '')."""
    devices, warning = [], ""
    meeting = audio.find_device(config.meeting_device, "output")
    if meeting is None:
        warning = (f"Virtual cable '{config.meeting_device}' not found. "
                   "TEST MODE: English plays on your speakers, not into meetings.")
        devices.append(None)
    else:
        devices.append(meeting)
        monitor = audio.find_device(config.monitor_device, "output")
        if monitor is not None:
            devices.append(monitor)
    return devices, warning


def run(config):
    events = queue.Queue()

    # What happened and when, for troubleshooting. Speech and translations are not logged.
    (ROOT / ".tmp").mkdir(exist_ok=True)
    logging.basicConfig(filename=ROOT / ".tmp" / "voicebridge.log", filemode="w",
                        format="%(asctime)s %(message)s", level=logging.INFO)

    def emit(kind, text=""):
        if kind in ("status", "error"):
            logging.info("%s: %s", kind, text)
        elif kind == "audio":
            peak = int(abs(text.astype("int32")).max()) if len(text) else 0
            logging.info("recorded %.1f s, peak level %d", len(text) / audio.RATE, peak)
        events.put((kind, text))

    root = tk.Tk()
    root.title("VoiceBridge")
    root.geometry("560x420")
    root.attributes("-topmost", True)

    try:
        recorder = audio.Recorder(
            audio.find_device(config.mic_device, "input"),
            silence_seconds=config.silence_seconds,
            on_sentence=lambda samples: emit("audio", samples),
            muted=lambda: pipeline.speaking(),
        )
        devices, warning = output_devices(config)
    except Exception as error:
        root.withdraw()
        from tkinter import messagebox
        messagebox.showerror("VoiceBridge", f"Could not open audio devices:\n{error}")
        return

    pipeline = Pipeline(Sarvam(config.api_key, voice_id=config.clone_voice_id, language=config.source_language), config, devices, emit)
    talk, send, stop = (k.upper() for k in (config.talk_key, config.send_key, config.stop_key))

    status = tk.StringVar(value="Ready.")
    preview = tk.BooleanVar(value=False)
    hands_free = tk.BooleanVar(value=config.hands_free)
    heading = tk.StringVar()
    language = LANGUAGES.get(config.source_language, config.source_language)

    def apply_hands_free():
        recorder.set_hands_free(hands_free.get())
        heading.set((f"Just speak {language}   |   {stop} stops" if hands_free.get()
                     else f"Hold {talk} and speak {language}   |   {stop} stops"))
        status.set("Listening..." if hands_free.get() else "Ready.")

    tk.Label(root, textvariable=heading, font=("Segoe UI", 12, "bold")).pack(pady=(10, 4))
    tk.Checkbutton(root, text="Hands-free (untick to stop listening)",
                   variable=hands_free, command=apply_hands_free).pack()
    tk.Checkbutton(root, text=f"Let me read the English before sending ({send} sends)",
                   variable=preview,
                   command=lambda: setattr(pipeline, "preview", preview.get())).pack()
    log = scrolledtext.ScrolledText(root, wrap="word", font=("Nirmala UI", 11), height=12)
    log.pack(fill="both", expand=True, padx=10, pady=6)
    log.tag_configure("english", font=("Segoe UI", 12, "bold"))
    log.tag_configure("error", foreground="#b00020")
    log.configure(state="disabled")
    tk.Label(root, textvariable=status, anchor="w").pack(fill="x", padx=10, pady=(0, 8))

    def write(text, tag=None):
        log.configure(state="normal")
        log.insert("end", text + "\n", tag)
        log.see("end")
        log.configure(state="disabled")

    if warning:
        write(warning, "error")

    pipeline.user_talking = lambda: recorder.talking
    apply_hands_free()

    held = set()

    def key_name(key):
        return getattr(key, "name", None) or (getattr(key, "char", None) or "").lower()

    def on_press(key):
        name = key_name(key)
        if name in held:  # ignore keyboard auto-repeat
            return
        held.add(name)
        if name == config.talk_key and not recorder.hands_free:
            recorder.start()
            emit("status", "Recording... release the key when done.")
        elif name == config.send_key:
            events.put(("send", ""))
        elif name == config.stop_key:
            events.put(("stop", ""))

    def on_release(key):
        name = key_name(key)
        held.discard(name)
        if name == config.talk_key and not recorder.hands_free:
            emit("audio", recorder.stop())

    listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    listener.start()

    def poll():
        while not events.empty():
            kind, value = events.get()
            if kind == "audio":
                pipeline.submit(value)
            elif kind == "send":
                pipeline.send_pending()
            elif kind == "stop":
                recorder.discard()
                pipeline.stop()
            elif kind == "status":
                status.set(value)
            elif kind == "said":
                write("You: " + value)
            elif kind == "english":
                write(value, "english")
            elif kind == "error":
                write(value, "error")
                status.set("Ready.")
        root.after(50, poll)

    poll()
    try:
        root.mainloop()
    finally:
        listener.stop()
        recorder.close()
