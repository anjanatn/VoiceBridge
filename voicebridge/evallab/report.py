"""One self-contained HTML report (no internet needed to open it)."""
import html
import statistics
from datetime import datetime

from .failures import HINTS, MAX_CER, MAX_DELAY, MIN_CHRF, MIN_SEMANTIC, analyse
from .metrics import percentile

STAGES = (("stt", "Speech to text", "#2f6fed"), ("translate", "Translation", "#1e9e5a"),
          ("tts", "English speech", "#e08a1e"))
CSS = """body{font:15px/1.5 Segoe UI,Arial,sans-serif;margin:0;background:#f5f6f8;color:#1b1f24}
main{max-width:1000px;margin:0 auto;padding:24px}h1{margin:0 0 4px}h2{margin-top:32px}
.cards{display:flex;flex-wrap:wrap;gap:12px}.card{background:#fff;border:1px solid #d9dde3;border-radius:10px;
padding:12px 16px;min-width:140px}.card b{display:block;font-size:24px}.card span{color:#6b737d;font-size:13px}
table{border-collapse:collapse;width:100%;background:#fff;border:1px solid #d9dde3}
th,td{padding:6px 10px;border-bottom:1px solid #e6e9ed;text-align:left;vertical-align:top}th{background:#eef0f3}
.bar{display:flex;height:16px;border-radius:4px;overflow:hidden;min-width:200px;background:#eee}
.bad{color:#c0392b;font-weight:600}.good{color:#1e9e5a}.muted{color:#6b737d;font-size:13px}
.legend i{display:inline-block;width:10px;height:10px;margin:0 4px 0 12px;border-radius:2px}"""


def _avg(rows, key):
    values = [r[key] for r in rows if r.get(key) is not None]
    return statistics.mean(values) if values else None


def _card(label, value):
    return f'<div class="card"><b>{value}</b><span>{html.escape(label)}</span></div>'


def _fmt(value, template="{:.1f}"):
    return "n/a" if value is None else template.format(value)


def _pct(value):
    return "n/a" if value is None else f"{value * 100:.1f}%"


def _meaning(rows):
    scores = [r["semantic"]["score"] for r in rows if r.get("semantic")]
    return _fmt(statistics.mean(scores) if scores else None)


def build(rows, title="VoiceBridge Evaluation Report", semantic_used=False) -> str:
    ok = [r for r in rows if not r.get("error")]
    found = {r["name"]: analyse(r) for r in rows}
    term_rows = [r["terms"]["score"] for r in ok if r.get("terms") and r["terms"]["score"] is not None]
    cards = [
        _card("samples evaluated", len({r["name"] for r in rows})),
        _card("word error rate", _pct(_avg(ok, "wer"))),
        _card("character error rate", _pct(_avg(ok, "cer"))),
        _card("chrF (0-100)", _fmt(_avg(ok, "chrf"))),
        _card("BLEU (0-100)", _fmt(_avg(ok, "bleu"))),
        _card("technical terms kept", _fmt(statistics.mean(term_rows) * 100 if term_rows else None, "{:.0f}%")),
        _card("meaning score (1-5)", _meaning(ok) if semantic_used else "not run"),
        _card("median delay", _fmt(statistics.median(r["total"] for r in ok) if ok else None, "{:.1f} s")),
        _card("samples with problems", sum(1 for p in found.values() if p)),
    ]
    out = [f"<!doctype html><meta charset=utf-8><title>{html.escape(title)}</title><style>{CSS}</style><main>",
           f"<h1>{html.escape(title)}</h1><p class=muted>Created {datetime.now():%Y-%m-%d %H:%M}. "
           "Contains the text of your recordings: do not publish it.</p>",
           '<div class="cards">' + "".join(cards) + "</div>"]

    out.append("<h2>Latency analytics</h2><p class=legend>" + "".join(
        f'<i style="background:{c}"></i>{n}' for _, n, c in STAGES) + "</p>")
    if ok:
        out.append("<table><tr><th>Stage</th><th>Mean</th><th>Median</th><th>95th percentile</th></tr>")
        for key, name, _ in STAGES + (("total", "Delay until English is ready", ""),):
            v = [r[key] for r in ok]
            out.append(f"<tr><td>{name}</td><td>{statistics.mean(v):.2f} s</td>"
                       f"<td>{statistics.median(v):.2f} s</td><td>{percentile(v, .95):.2f} s</td></tr>")
        out.append("</table><br><table><tr><th>Sample</th><th>Time split</th><th>Total</th></tr>")
        scale = max(r["total"] for r in ok) or 1
        for r in ok:
            parts = "".join(f'<div style="width:{r[k] / scale * 100:.1f}%;background:{c}" title="{n}: {r[k]:.2f} s"></div>'
                            for k, n, c in STAGES)
            out.append(f'<tr><td>{html.escape(r["name"])}</td><td><div class=bar>{parts}</div></td>'
                       f'<td class="{"bad" if r["total"] > MAX_DELAY else ""}">{r["total"]:.1f} s</td></tr>')
        out.append("</table>")

    out.append("<h2>Failure analysis</h2>")
    bad = [(r["name"], p) for r in rows for p in found[r["name"]]]
    if not bad:
        out.append("<p class=good>No sample crossed a failure threshold.</p>")
    else:
        counts = {}
        for _, (cat, _) in bad:
            counts[cat] = counts.get(cat, 0) + 1
        out.append("<table><tr><th>Problem</th><th>Samples</th><th>What to try</th></tr>")
        for cat, n in sorted(counts.items(), key=lambda kv: -kv[1]):
            out.append(f"<tr><td>{cat}</td><td>{n}</td><td>{html.escape(HINTS[cat])}</td></tr>")
        out.append("</table><br><table><tr><th>Sample</th><th>Problem</th><th>Detail</th></tr>")
        for name, (cat, detail) in bad:
            out.append(f'<tr><td>{html.escape(name)}</td><td class=bad>{cat}</td><td>{html.escape(detail)}</td></tr>')
        out.append("</table>")
    out.append(f"<p class=muted>Thresholds: character error over {MAX_CER:.0%}, chrF under {MIN_CHRF:.0f}, "
               f"meaning score under {MIN_SEMANTIC}, delay over {MAX_DELAY:.0f} s.</p>")

    out.append("<h2>Every sample</h2><table><tr><th>Sample</th><th>Recognised</th><th>English</th>"
               "<th>WER</th><th>CER</th><th>chrF</th><th>BLEU</th><th>Terms</th><th>Meaning</th></tr>")
    for r in rows:
        if r.get("error"):
            out.append(f'<tr><td>{html.escape(r["name"])}</td><td colspan=8 class=bad>{html.escape(r["error"])}</td></tr>')
            continue
        t = r.get("terms")
        terms = "" if not t else f'{len(t["found"])}/{len(t["found"]) + len(t["missing"])}'
        sem = f'{r["semantic"]["score"]}/5' if r.get("semantic") else ""
        pct = lambda v: "" if v is None else f"{v:.0%}"
        num = lambda v: "" if v is None else f"{v:.0f}"
        out.append(f'<tr><td>{html.escape(r["name"])}</td><td lang=ml>{html.escape(r["said"])}</td>'
                   f'<td>{html.escape(r["english"])}</td><td>{pct(r.get("wer"))}</td><td>{pct(r.get("cer"))}</td>'
                   f'<td>{num(r.get("chrf"))}</td><td>{num(r.get("bleu"))}</td><td>{terms}</td><td>{sem}</td></tr>')
    out.append("</table><p class=muted>The meaning score is a model's opinion (the same Sarvam chat model "
               "family that translates), so treat it as a hint, not proof. chrF and BLEU compare with one "
               "reference translation, so a correct but differently worded sentence scores lower.</p></main>")
    return "\n".join(out)
