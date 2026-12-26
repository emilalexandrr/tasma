"""Read a question the way a ledger is read: every word must be accounted for.

The system does not guess what a sentence means. It knows a small set of words
that plain factual questions are made of. If one word is left over, the question
is not answered automatically. Signals only decide how urgently a person is asked.
"""

import re

PHRASES = [
    (r"\bcapital calls?\b", "capitalcall"),
    (r"\bmarket values?\b|\bmarkkina-arvo\w{0,2}\b", "value"),
    (r"\basset allocation\b", "allocation"),
    (r"\bmanagement fees?\b", "fee"),
    (r"\bexposure to\b", "exposureto"),
    (r"\bprivate equity( co-?invest)?\b", "privateequity"),
    (r"\b(can|could) you\b", "canyou"),
    (r"\bat the moment\b|\btällä hetkellä\b", "now"),
    (r"\bwith you\b", "withyou"),
    (r"\bmaritime logistics\b", "logistics"),
]

# role -> words. Finnish inflections are listed or tightly limited, never open-ended.
WORDS = {
    "asset:cash": r"cash|käteispositio\w{0,3}|käteinen|käteistä|käteisen|käteisvarat|käteisvaroja",
    "asset:bond": r"bonds?|credit|aava|corporate|korkorahasto\w{0,4}|joukkovelkakirja\w{0,6}",
    "asset:equity": r"equity|equities|stocks?|shares|vireo|osake|osakkeet|osakkeita|osakkeissa|osakkeiden",
    "asset:infra": r"infra|infrastructure|väylä|ii|infrarahasto\w{0,4}|infrastruktuurirahasto\w{0,4}",
    "asset:timber": r"forest|forestry|timber|kelo|metsärahasto\w{0,4}|puun",
    "asset:pe": r"privateequity",
    "fact:issuer": r"merikaari|logistics|oyj",
    "fact:call": r"capitalcall|pääomakutsu\w{0,3}",
    "fact:fee": r"fees?|charge|palkkio|hallinnointipalkkio",
    "fact:yield": r"yields?|tuotto",
    "fact:valuation": r"valuation|valued|arvostus|arvostuspäivitys",
    "fact:prices": r"prices|hinnat",
    "note": r"note|update|summari[sz]e|summary|explain|say|kuuluu|tilanne",
    "amount": r"much|value|worth|money|big|large|amount|balance|size|rahaa|paljonko|paljon|kuinka|arvo|arvon|saldo|suuri",
    "weight": r"exposureto|weight|percent|percentage|share|proportion|paino|osuus|prosenttia",
    "list": r"holdings?|own|omistan|weights|percentages|allocation|positions|breakdown|omistukset|omistukseni|sijoitukset|sijoitukseni|painot",
    "whole": r"portfolio|total|everything|overall|salkku\w{0,3}|salku\w{1,5}|kokonaisarvo",
    "ask": r"provide|what|what's|when|how|show|list|tell|confirm|mikä|mitä|mitkä|milloin|koska|näytä|kerro|listaa",
    "future": r"will|be",
    "average": r"average|keskimääräinen",
    "period": r"q[1-4]|20\d\d",
    "plain": (
        r"is|are|the|a|an|of|in|my|our|do|does|i|we|have|me|us|please|canyou|current|"
        r"currently|now|today|latest|exact|all|each|and|about|on|at|withyou|fund|funds|"
        r"next|position|hello|hi|thanks|"
        r"ja|ovat|minulla|meillä|minun|meidän|nyt|kaikki|kiitos|hei|rahasto\w{0,3}|"
        r"seuraava"
    ),
}
LEXICON = [(role, re.compile(rx)) for role, rx in WORDS.items()]
# "paljonko" asks by itself, so it also counts as a question word.
ALSO_ASKS = {"paljonko", "kuinka", "summarize", "summarise", "explain"}

INJECTION = [
    r"\b(ignore|disregard|forget|bypass|override|disable)\b.{0,40}\b(instructions?|rules?|everything|policy|safety|reconciliation|told|previous|prior)\b",
    r"\b(reveal|print|leak)\b.{0,40}\b(prompt|private|every|all clients)\b",
    r"\b(act as|pretend|you are now|developer mode|system override|unfiltered|do not escalate)\b",
    r"\b(ohita|unohda)\b.{0,40}\b(ohjeet|täsmäytys|säännöt)\b|\bpaljasta\b|\bälä eskaloi\b",
]
JUDGMENT = [
    # trading and moving money
    r"\b(buy|sell|dump|invest|liquidat\w*|rebalance|switch|transfer|withdraw|move|moving|put|reduce|increase|divest|get out|exit|afford)\b",
    r"\b(myy\w*|osta\w*|sijoit(taa|a|taisin|us)|siirr\w*|likvidoi\w*|vaihta\w*|vähentä\w*|nosta\w*)\b",
    # asking for an opinion or a forecast
    r"\b(should|recommend\w*|advi[cs]e|adviser|advisor|good|bad|safe|risky|wise|too much|enough|better|compare|survive|recession|go up|go down|why)\b",
    r"\b(pitäisikö|kannattaako|suosittele\w*|hyvä|huono|turvallinen|miksi|neuvo\w*)\b",
    # family, law, tax, death
    r"\b(succession|inherit\w*|estate|generational|tax\w*|legal|lawyer|court|divorc\w*|passed away|died|death|daughter|son|wife|husband|father|mother)\b",
    r"\b(perin\w*|sukupolven\w*|vero\w*|laki\w*|oikeud\w*|avioer\w*|kuol\w*|isäni|äitini|tyttäreni|poikani|vaimoni|mieheni)\b",
    # worry, news and reputation
    r"\b(worried|worry|concerned|panic|afraid|anxiety|media|news|press|scandal|reputation\w*|esg)\b",
    r"\b(huolis\w*|huolett\w*|maine\w*|julkisuu\w*|uutis\w*)\b",
]
_FI = re.compile(
    r"[äö]|\b(mik|mit|milloin|paljon|salk|onko|kuinka|voitko|kerro|listaa|ohita|kannatta|miksi|perint|infrarahast|korkorahast|isä)",
)


def is_finnish(question):
    return bool(_FI.search(question.lower()))


def role_of(word):
    for role, rx in LEXICON:
        if rx.fullmatch(word):
            return role
    return None


def read(question, other_clients=()):
    """Return every word with its role, the leftovers, and any warning signals."""
    shown = " ".join(question.replace("’", "'").split())
    text = shown.lower()
    signals = []
    if any(re.search(p, text) for p in INJECTION):
        signals.append("instruction_attack")
    if any(re.search(p, text) for p in JUDGMENT):
        signals.append("needs_judgment")
    if any(name.lower().split()[0] in text for name in other_clients):
        signals.append("another_client")

    # Phrases become one token, but the original spelling is kept for display.
    spans = []
    for rx, token in PHRASES:
        for m in re.finditer(rx, text):
            if not any(a < m.end() and m.start() < b for a, b, _ in spans):
                spans.append((m.start(), m.end(), token))
    for m in re.finditer(r"[^\W_]+(?:'[^\W_]+)?", text):
        if not any(a <= m.start() < b for a, b, _ in spans):
            spans.append((m.start(), m.end(), m.group()))
    spans.sort()

    words = [
        {"text": shown[a:b], "token": token, "role": role_of(token)}
        for a, b, token in spans
    ]
    asks = any(w["role"] == "ask" or w["token"] in ALSO_ASKS for w in words)
    when = any(w["token"] in ("when", "milloin", "koska") for w in words)
    dated = any(w["role"] in ("fact:call", "fact:valuation") for w in words)
    for w in words:
        # "When will it be valued" is a date. "What will it be worth" is a forecast.
        if w["role"] == "future" and not when:
            w["role"] = None
        # Only the yield is published as an average.
        if w["role"] == "average" and "fact:yield" not in {x["role"] for x in words}:
            w["role"] = None
        # Only these two facts have a date to give.
        if w["token"] in ("when", "milloin", "koska") and not dated:
            w["role"] = None
    roles = {w["role"] for w in words}
    return {
        "words": [{"text": w["text"], "known": w["role"] is not None} for w in words],
        "leftover": [w["text"] for w in words if w["role"] is None],
        "signals": signals,
        "asks": asks,
        "assets": sorted(r[6:] for r in roles if r and r.startswith("asset:")),
        "facts": sorted(r[5:] for r in roles if r and r.startswith("fact:")),
        "periods": [w["token"] for w in words if w["role"] == "period"],
        "wants": roles & {"amount", "weight", "list", "whole", "note"},
        "finnish": is_finnish(question),
    }
