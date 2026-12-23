"""Scores. Pure functions with no network access."""
import math
import re
import statistics
import unicodedata
from collections import Counter


def edit_distance(a, b) -> int:
    previous = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        current = [i]
        for j, y in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[-1] + 1, previous[j - 1] + (x != y)))
        previous = current
    return previous[-1]


def _keep(c: str) -> bool:
    # Marks (category M*) must stay: in Malayalam the vowel signs and the virama are marks, and
    # dropping them would make different words look identical.
    return c.isalnum() or c.isspace() or unicodedata.category(c).startswith("M")


def normalise(text: str) -> str:
    return " ".join("".join(c for c in unicodedata.normalize("NFC", text.lower()) if _keep(c)).split())


def _rate(reference: str, guess: str, unit) -> float:
    ref, hyp = unit(normalise(reference)), unit(normalise(guess))
    return edit_distance(ref, hyp) / max(len(ref), 1)


def wer(reference: str, guess: str) -> float:
    """Word error rate: 0 is perfect. Can go above 1."""
    return _rate(reference, guess, str.split)


def cer(reference: str, guess: str) -> float:
    """Character error rate; fairer than WER for Malayalam, which has very long words."""
    return _rate(reference, guess, list)


def chrf(reference: str, guess: str, max_n: int = 6, beta: float = 2.0) -> float:
    """chrF, 0-100: overlap of character n-grams between the translation and the reference."""
    ref, hyp = normalise(reference).replace(" ", ""), normalise(guess).replace(" ", "")
    precisions, recalls = [], []
    for n in range(1, max_n + 1):
        r = Counter(ref[i:i + n] for i in range(len(ref) - n + 1))
        h = Counter(hyp[i:i + n] for i in range(len(hyp) - n + 1))
        if not r or not h:
            continue
        match = sum((r & h).values())
        precisions.append(match / sum(h.values()))
        recalls.append(match / sum(r.values()))
    if not precisions:
        return 0.0
    p, r = statistics.mean(precisions), statistics.mean(recalls)
    return 0.0 if p + r == 0 else 100 * (1 + beta ** 2) * p * r / (beta ** 2 * p + r)


def bleu(reference: str, guess: str, max_n: int = 4) -> float:
    """Sentence BLEU, 0-100, with add-one smoothing so short sentences do not score zero."""
    ref, hyp = normalise(reference).split(), normalise(guess).split()
    if not ref or not hyp:
        return 0.0
    log_sum = 0.0
    for n in range(1, max_n + 1):
        r = Counter(tuple(ref[i:i + n]) for i in range(len(ref) - n + 1))
        h = Counter(tuple(hyp[i:i + n]) for i in range(len(hyp) - n + 1))
        match, total = sum((r & h).values()), max(sum(h.values()), 0)
        log_sum += math.log((match + 1) / (total + 1))
    brevity = 1.0 if len(hyp) >= len(ref) else math.exp(1 - len(ref) / len(hyp))
    return 100 * brevity * math.exp(log_sum / max_n)


def check_terms(terms, english: str) -> dict:
    """Which of the technical terms that must appear in the English are present (whole words, any case)."""
    found, missing = [], []
    for term in terms:
        pattern = r"(?<!\w)" + re.escape(term.strip()) + r"(?!\w)"
        (found if re.search(pattern, english, re.IGNORECASE) else missing).append(term)
    total = len(found) + len(missing)
    return {"found": found, "missing": missing, "score": len(found) / total if total else None}


def percentile(values, q: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, round(q * (len(values) - 1)))]
