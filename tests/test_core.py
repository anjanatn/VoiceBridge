import base64
import types
import unittest

import numpy as np

from voicebridge import audio
from voicebridge.pipeline import Pipeline
from voicebridge.sarvam import Sarvam, SarvamError, split_text


class Response:
    def __init__(self, status, body):
        self.status_code, self.body, self.text = status, body, str(body)

    def json(self):
        return self.body


class Session:
    def __init__(self, *responses):
        self.headers, self.calls, self.responses = {}, [], list(responses)

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return self.responses.pop(0)


def chat(content, finish="stop"):
    return Response(200, {"choices": [{"message": {"content": content}, "finish_reason": finish}]})


def tone(seconds):
    return (3000 * np.sin(np.arange(int(audio.RATE * seconds)) / 5)).astype(np.int16)


class AudioTests(unittest.TestCase):
    def test_wav_round_trip(self):
        samples, rate = audio.read_wav(audio.to_wav(tone(0.5)))
        self.assertEqual(rate, audio.RATE)
        np.testing.assert_array_equal(samples[:, 0], tone(0.5))

    def test_silence(self):
        self.assertTrue(audio.is_silent(np.zeros(audio.RATE, dtype=np.int16)))
        self.assertFalse(audio.is_silent(tone(1)))

    def test_long_audio_is_cut_at_pause_without_losing_samples(self):
        samples = tone(65)
        samples[25 * audio.RATE:26 * audio.RATE] = 0
        chunks = audio.split_long(samples)
        self.assertTrue(all(len(c) <= 28 * audio.RATE for c in chunks))
        self.assertTrue(25 * audio.RATE <= len(chunks[0]) <= 26 * audio.RATE)
        np.testing.assert_array_equal(np.concatenate(chunks), samples)


    def test_segmenter_ends_sentence_at_pause_and_ignores_clicks(self):
        def run(samples):
            segmenter = audio.Segmenter(silence_seconds=1.0)
            blocks = samples.reshape(-1, audio.BLOCK)
            return [s for s in map(segmenter.feed, blocks) if s is not None]

        quiet = np.zeros(audio.RATE * 2, dtype=np.int16)
        sentences = run(np.concatenate([quiet, tone(1), quiet, tone(2), quiet]))
        self.assertEqual([len(s) / audio.RATE for s in sentences], [2.3, 3.3])
        self.assertEqual(run(np.concatenate([quiet, tone(0.1), quiet])), [])


class SarvamTests(unittest.TestCase):
    def test_split_text(self):
        pieces = split_text("One two. " * 600, limit=100)
        self.assertTrue(all(len(p) <= 100 for p in pieces))
        self.assertEqual(" ".join(pieces).split(), ("One two. " * 600).split())

    def test_translation_sends_history_and_context(self):
        session = Session(chat(" Hello. "))
        english = Sarvam("k", session).to_english("നമസ്കാരം", "Interview", [("a", "b")])
        self.assertEqual(english, "Hello.")
        messages = session.calls[0][1]["json"]["messages"]
        self.assertIn("Interview", messages[0]["content"])
        self.assertEqual([m["role"] for m in messages], ["system", "user", "assistant", "user"])

    def test_empty_or_cut_off_translation_is_rejected(self):
        for reply in (chat(""), chat("Half a", "length")):
            with self.assertRaises(SarvamError):
                Sarvam("k", Session(reply)).to_english("x")

    def test_cloned_voice_is_used_when_set(self):
        session = Session(Response(200, {"audio_b64": base64.b64encode(b"wav").decode()}))
        clips = Sarvam("k", session, voice_id="svc-1").speak("Hello.", "shubh")
        self.assertEqual(clips, [b"wav"])
        url, kwargs = session.calls[0]
        self.assertTrue(url.endswith("/voices/clone"))
        self.assertEqual(kwargs["files"]["voice_id"], (None, "svc-1"))

    def test_bad_key_is_not_retried(self):
        session = Session(Response(403, {}))
        with self.assertRaisesRegex(SarvamError, "API key"):
            Sarvam("k", session).transcribe(b"")
        self.assertEqual(len(session.calls), 1)


class PipelineTests(unittest.TestCase):
    def make(self, *responses):
        self.events, self.played = [], []
        config = types.SimpleNamespace(context="", speaker="s", pace=1.0,
                                       send_key="f8", stop_key="f10")
        return Pipeline(Sarvam("k", Session(*responses)), config, [None],
                        lambda kind, text="": self.events.append((kind, text)),
                        play=lambda clip, devices, cancel: self.played.append(clip))

    def replies(self):
        return (Response(200, {"transcript": "നമസ്കാരം"}), chat("Hello."),
                Response(200, {"audios": [base64.b64encode(b"wav").decode()]}))

    def test_end_to_end(self):
        pipeline = self.make(*self.replies())
        pipeline.submit(tone(1))
        pipeline.wait()
        self.assertEqual(self.played, [b"wav"])
        self.assertEqual(list(pipeline.history), [("നമസ്കാരം", "Hello.")])

    def test_preview_waits_for_send(self):
        pipeline = self.make(*self.replies())
        pipeline.preview = True
        pipeline.submit(tone(1))
        pipeline.wait()
        self.assertEqual(self.played, [])
        pipeline.send_pending()
        pipeline.wait()
        self.assertEqual(self.played, [b"wav"])

    def test_unsent_preview_is_kept_until_a_new_translation_replaces_it(self):
        pipeline = self.make(*self.replies(), Response(200, {"transcript": "x"}), Response(500, {}),
                             Response(500, {}))
        pipeline.preview = True
        pipeline.submit(tone(1))
        pipeline.wait()
        first = pipeline.pending
        self.assertIsNotNone(first)
        pipeline.submit(tone(1))  # this translation fails, so the old sentence must survive
        pipeline.wait()
        self.assertEqual(pipeline.pending, first)

    def test_replacing_an_unsent_preview_is_reported(self):
        pipeline = self.make(*self.replies()[:2], *self.replies()[:2])
        pipeline.preview = True
        pipeline.submit(tone(1))
        pipeline.wait()
        pipeline.submit(tone(1))
        pipeline.wait()
        self.assertTrue(any(kind == "error" and "replaced" in text for kind, text in self.events))

    def test_discarded_sentence_is_never_played(self):
        pipeline = self.make(*self.replies())
        pipeline.preview = True
        pipeline.submit(tone(1))
        pipeline.wait()
        pipeline.stop()
        pipeline.send_pending()
        pipeline.wait()
        self.assertEqual(self.played, [])


class BenchmarkTests(unittest.TestCase):
    def test_error_rates_and_score(self):
        from voicebridge import benchmark
        self.assertEqual(benchmark.wer("a b c d", "a b c d"), 0)
        self.assertEqual(benchmark.wer("a b c d", "a x c d"), 0.25)
        self.assertAlmostEqual(benchmark.cer("abcd", "abxd"), 0.25)
        self.assertEqual(round(benchmark.chrf("hello world", "hello world")), 100)
        self.assertLess(benchmark.chrf("hello world", "goodbye moon"), 40)

    def test_long_text_clips_stay_in_order(self):
        client = Sarvam("k", None)
        client._speak_standard = lambda piece, speaker, pace: piece.encode()
        text = " ".join(f"Sentence number {i} is here." for i in range(300))
        clips = client.speak(text, "s")
        self.assertGreater(len(clips), 1)
        self.assertEqual(b" ".join(clips).decode(), text)


class EvaluationLabTests(unittest.TestCase):
    def test_bleu_and_terms(self):
        from voicebridge.evallab import metrics
        self.assertGreater(metrics.bleu("I will send the report", "I will send the report"), 99)
        self.assertLess(metrics.bleu("I will send the report", "banana"), 20)
        result = metrics.check_terms(["Python", "Kubernetes", "SQL"], "I use python and sql daily.")
        self.assertEqual(result["missing"], ["Kubernetes"])
        self.assertAlmostEqual(result["score"], 2 / 3)

    def test_malayalam_vowel_signs_are_not_ignored(self):
        from voicebridge.evallab import metrics
        # Different words that differ only in a vowel sign or the virama must not score as equal.
        self.assertGreater(metrics.cer("പണി", "പണം"), 0)
        self.assertGreater(metrics.wer("പണി", "പണം"), 0)
        self.assertGreater(metrics.cer("റിപ്പോർട്ട്", "റിപോർട്ട്"), 0)
        self.assertEqual(metrics.wer("പണി", "പണി"), 0)

    def test_failure_analysis(self):
        from voicebridge.evallab.failures import analyse
        self.assertEqual(analyse({"error": "boom"})[0][0], "api_error")
        self.assertEqual(analyse({"said": ""})[0][0], "no_speech")
        row = {"said": "x", "cer": 0.5, "chrf": 10, "total": 9, "stt": 1, "translate": 1, "tts": 7,
               "terms": {"missing": ["SQL"], "found": []}, "semantic": {"score": 1, "issues": "wrong"}}
        found = {c for c, _ in analyse(row)}
        self.assertEqual(found, {"stt_errors", "missing_terms", "low_translation", "meaning_changed", "slow"})
        self.assertEqual(analyse({"said": "x", "cer": 0.05, "total": 2, "stt": 1, "translate": 1, "tts": 1}), [])

    def test_meaning_judge_reads_json(self):
        reply = chat('{"score": 4, "issues": "minor wording"}')
        self.assertEqual(Sarvam("k", Session(reply)).judge_meaning("a", "b"),
                         {"score": 4, "issues": "minor wording"})

    def test_report_escapes_text_and_handles_failures(self):
        from voicebridge.evallab import report
        rows = [{"name": "ok", "said": "<script>x</script>", "english": "Hi & bye", "stt": 1, "translate": 1,
                 "tts": 1, "total": 3, "wer": 0.1, "cer": 0.05},
                {"name": "bad", "error": "Sarvam error 500"}]
        page = report.build(rows)
        self.assertNotIn("<script>x", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("api_error", page)
        report.build([{"name": "only-bad", "error": "x"}])


if __name__ == "__main__":
    unittest.main()
