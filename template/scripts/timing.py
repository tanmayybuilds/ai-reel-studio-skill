"""Word times for captions: match the caption words you wrote to what Whisper heard in the finished audio.

Whisper gives good times but unreliable spelling (and another script for some languages), so words that match are used
as anchors and the rest are spread over the voiced parts between them by syllable weight.
"""
import difflib, re, unicodedata, wave

import numpy as np


def read_wav(path):
    with wave.open(str(path)) as w:
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        return data.reshape(-1, w.getnchannels()).mean(axis=1), w.getframerate()


def voiced(path, floor_db=-38, min_gap=0.11):
    """Voiced spans [[start, end], ...] in seconds, from a 10 ms energy envelope."""
    x, sr = read_wav(path)
    hop = sr // 100
    frames = len(x) // hop
    if frames == 0:
        return []
    rms = np.sqrt(np.mean(x[: frames * hop].reshape(frames, hop) ** 2, axis=1) + 1e-12)
    db = 20 * np.log10(rms)
    on = db > max(floor_db, db.max() - 32)
    spans, start = [], None
    for i, v in enumerate(on):
        if v and start is None:
            start = i
        if not v and start is not None:
            spans.append([start / 100, i / 100]); start = None
    if start is not None:
        spans.append([start / 100, frames / 100])
    merged = []
    for s in spans:  # close gaps shorter than a real pause
        if merged and s[0] - merged[-1][1] < min_gap:
            merged[-1][1] = s[1]
        else:
            merged.append(s)
    return [s for s in merged if s[1] - s[0] > 0.04]


def norm(word):
    w = unicodedata.normalize("NFKD", word.lower())
    return "".join(c for c in w if unicodedata.category(c)[0] in "LNM" and not unicodedata.combining(c)) or word


def syllables(word):
    w = norm(word)
    if w.isdigit():
        return 1.2 * len(w)
    if re.fullmatch(r"[a-z0-9]+", w):
        return max(1, len(re.findall(r"[aeiouy]+", w))) + (0.3 if len(w) > 7 else 0)
    return max(1, len(w) / 2)


def spread(words, spans):
    """[[word, start, end], ...] over the voiced spans, by syllable weight."""
    if not words or not spans:
        return [[w, 0.0, 0.0] for w in words]
    weights = np.array([syllables(w) for w in words], float)
    edges = np.concatenate([[0], np.cumsum(weights)]) / weights.sum()
    total = sum(e - s for s, e in spans)

    def at(frac):
        left = frac * total
        for s, e in spans:
            if left <= e - s + 1e-9:
                return s + left
            left -= e - s
        return spans[-1][1]

    out = [[w, at(edges[i]), at(edges[i + 1])] for i, w in enumerate(words)]
    starts = [s for s, _ in spans]
    for i in range(1, len(out)):  # a comma or full stop usually lands on a pause
        if re.search(r"[,.?!।]$", out[i - 1][0]):
            nxt = min((s for s in starts if s >= out[i - 1][2] - 0.12), default=None)
            if nxt is not None and nxt - out[i][1] < 0.35:
                out[i][1] = max(out[i][1], nxt)
    return out


def inside(spans, a, b):
    cut = [[max(s, a), min(e, b)] for s, e in spans if min(e, b) - max(s, a) > 0.02]
    return cut or [[a, max(b, a + 0.05)]]


def time_words(spoken, spans, heard=()):
    """Caption words with times. `heard` is [[word, start, end], ...] from Whisper for the same audio (optional)."""
    words = spoken.split()
    if not words or not spans:
        return [[w, 0.0, 0.0] for w in words]
    anchors = {}
    if heard:
        match = difflib.SequenceMatcher(None, [norm(w) for w in words], [norm(h[0]) for h in heard], autojunk=False)
        for i, j, n in match.get_matching_blocks():
            for k in range(n):
                anchors[i + k] = heard[j + k]
    if len(anchors) < max(2, 0.35 * len(words)):
        if heard and len(heard) == len(words) and not anchors:  # another script, same word count: trust the order
            anchors = dict(enumerate(heard))
        else:
            out = spread(words, spans)
            return [[w, round(a, 3), round(b, 3)] for w, a, b in out]
    out, i, t = [], 0, spans[0][0]
    while i < len(words):
        if i in anchors:
            _, a, b = anchors[i]
            a = max(a, t)
            # Whisper pins the first word of a clip to 0 s: use the real onset.
            a = max(a, spans[0][0]) if i == 0 else a
            out.append([words[i], a, max(b, a + 0.05)])
            t, i = out[-1][2], i + 1
            continue
        j = i
        while j < len(words) and j not in anchors:
            j += 1
        stop = anchors[j][1] if j < len(words) else spans[-1][1]
        out += spread(words[i:j], inside(spans, t, max(stop, t + 0.06 * (j - i))))
        t, i = out[-1][2], j
    return [[w, round(a, 3), round(b, 3)] for w, a, b in out]


def heard_words(transcription):
    """Whisper -ml 1 -sow JSON segments -> [[word, start, end], ...]."""
    return [[s["text"].strip(), s["offsets"]["from"] / 1000, s["offsets"]["to"] / 1000] for s in transcription if s["text"].strip()]
