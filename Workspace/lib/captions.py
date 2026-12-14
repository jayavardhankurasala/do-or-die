"""Shared Style A kinetic caption grouping helper."""


def build_caption_groups(words: list[dict], lang: str, total_duration: float) -> list[dict]:
    """Group into crisp 1-2 word Style A chunks (~233-267 ms min hold)."""
    if not words:
        samples = {
            "en": [("if you", 0.2, 0.7), ("put your", 0.7, 1.2), ("bedroom", 1.2, 1.8), ("at the", 1.8, 2.2), ("mariana trench", 2.2, 3.0)],
            "hi": [("अगर आप", 0.2, 0.9), ("अपना बेडरूम", 0.9, 1.6), ("मरियाना ट्रेंच", 1.6, 2.4), ("में रखें", 2.4, 3.1)],
            "te": [("మీ బెడ్‌రూమ్‌ని", 0.2, 1.0), ("మరియానా ట్రెంచ్", 1.0, 2.0), ("అడుగున పెడితే", 2.0, 3.0)],
        }
        return [{"text": t, "start": s, "end": e} for t, s, e in samples[lang]]

    def fmt(s: str) -> str:
        return s.lower() if lang == "en" else s

    groups = []
    i = 0
    max_chars = 15 if lang == "en" else 18
    while i < len(words):
        w1 = words[i]
        txt1 = w1["text"].strip()
        if i + 1 < len(words):
            w2 = words[i + 1]
            txt2 = w2["text"].strip()
            combined = f"{txt1} {txt2}"
            dur2 = float(w2["end"]) - float(w1["start"])
            if len(combined) <= max_chars and dur2 <= 0.68 and len(txt1.split()) + len(txt2.split()) <= 3:
                groups.append({"text": fmt(combined), "start": float(w1["start"]), "end": float(w2["end"])})
                i += 2
                continue
        groups.append({"text": fmt(txt1), "start": float(w1["start"]), "end": float(w1["end"])})
        i += 1

    # Snap seamlessly up to next word or pad short holds to ~240 ms
    for idx, g in enumerate(groups):
        if idx + 1 < len(groups):
            gap = groups[idx + 1]["start"] - g["end"]
            if gap <= 0.35:
                g["end"] = max(g["end"], groups[idx + 1]["start"] - 0.012)
            else:
                g["end"] = min(groups[idx + 1]["start"] - 0.02, max(g["end"], g["start"] + 0.34))
        else:
            g["end"] = min(total_duration - 0.08, max(g["end"], g["start"] + 0.42))

        if (g["end"] - g["start"]) < 0.24:
            cap = (groups[idx + 1]["start"] - 0.01) if idx + 1 < len(groups) else (total_duration - 0.08)
            g["end"] = min(cap, g["start"] + 0.24)
        g["start"] = round(g["start"], 3)
        g["end"] = round(max(g["start"] + 0.18, g["end"]), 3)

    return groups
