"""Failure analysis: turn each sample's scores into named problems, so you know what to fix."""

# Thresholds: a sample is flagged when it crosses these. Change them to be stricter or looser.
MAX_CER = 0.30       # speech recognition: more than 30 % of characters wrong
MIN_CHRF = 40.0      # translation: less than 40 / 100 overlap with the reference
MIN_SEMANTIC = 3     # meaning check (1-5): below 3 means meaning was changed
MAX_DELAY = 6.0      # seconds from end of sentence until English is ready

HINTS = {
    "api_error": "A Sarvam call failed. Check the key, credits and connection, then re-run.",
    "no_speech": "Nothing was recognised. Check the recording level, noise and the 16 kHz mono format.",
    "stt_errors": "Many recognition mistakes. Try a closer microphone, less noise, or a shorter sentence.",
    "missing_terms": "A technical term was lost or changed. Add it to context.txt.",
    "low_translation": "The English is far from the reference. Read the output; add context.txt notes.",
    "meaning_changed": "The meaning may have changed. Compare with the reference before trusting it.",
    "slow": "Too slow for a live meeting. See which stage is slowest in the latency table.",
}


def analyse(row: dict) -> list:
    """Return a list of (category, detail) problems for one sample row."""
    if row.get("error"):
        return [("api_error", row["error"])]
    problems = []
    if not row.get("said"):
        return [("no_speech", "the speech recogniser returned no words")]
    if row.get("cer") is not None and row["cer"] > MAX_CER:
        problems.append(("stt_errors", f"character error rate {row['cer']:.0%}"))
    if row.get("terms") and row["terms"]["missing"]:
        problems.append(("missing_terms", "missing: " + ", ".join(row["terms"]["missing"])))
    if row.get("chrf") is not None and row["chrf"] < MIN_CHRF:
        problems.append(("low_translation", f"chrF {row['chrf']:.0f}"))
    if row.get("semantic") is not None and row["semantic"]["score"] < MIN_SEMANTIC:
        problems.append(("meaning_changed", f"meaning score {row['semantic']['score']}/5: "
                                            f"{row['semantic']['issues']}"))
    if row.get("total") is not None and row["total"] > MAX_DELAY:
        stages = {k: row[k] for k in ("stt", "translate", "tts")}
        problems.append(("slow", f"{row['total']:.1f} s, slowest stage: {max(stages, key=stages.get)}"))
    return problems
