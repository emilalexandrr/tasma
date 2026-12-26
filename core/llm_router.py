"""Optional live language layer. It receives no raw user query and no numeric facts."""

import json
import os
import re
import urllib.request

MODEL_IDS = {"claude": "claude-opus-5-6", "gpt-4o": "gpt-4o"}


def _load_dotenv():
    path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("\"'"))
    except FileNotFoundError:
        pass


def _post(url, headers, payload):
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), headers=headers, method="POST"
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return json.loads(resp.read())


def live_rephrase(model, verified_answer):
    _load_dotenv()
    model = model or "claude"
    # Mask every numeric token before the approved provider call. The exact values are restored locally.
    values = []

    def mask(m):
        values.append(m.group(0))
        return f"[[FACT_{len(values) - 1}]]"

    safe = re.sub(
        r"€\s?[\d][\d,.]*(?:\s?%?)?|\b(?:Q[1-4]\s+)?20\d{2}\b|\b\d+(?:\.\d+)?%",
        mask,
        verified_answer,
    )
    system = (
        "Rewrite the supplied approved fund/portfolio text as one concise, calm factual response. "
        "Do not add facts, recommendations or explanations. Preserve every [[FACT_n]] placeholder exactly. "
        "If you cannot do that, return the text unchanged."
    )
    if model.startswith("claude"):
        key = os.getenv("ANTHROPIC_API_KEY")
        if not key:
            raise RuntimeError("MODE=live requires ANTHROPIC_API_KEY in .env")
        data = _post(
            "https://api.anthropic.com/v1/messages",
            {
                "x-api-key": key,
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            {
                "model": os.getenv("ANTHROPIC_MODEL", MODEL_IDS["claude"]),
                "max_tokens": 4000,
                "output_config": {"effort": "low"},
                "system": system,
                "messages": [{"role": "user", "content": safe}],
            },
        )
        result = " ".join(
            x.get("text", "")
            for x in data.get("content", [])
            if x.get("type") == "text"
        ).strip()
    elif model.startswith("gpt"):
        key = os.getenv("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("MODE=live requires OPENAI_API_KEY in .env")
        data = _post(
            "https://api.openai.com/v1/chat/completions",
            {"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            {
                "model": os.getenv("OPENAI_MODEL", MODEL_IDS["gpt-4o"]),
                "temperature": 0,
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": safe},
                ],
            },
        )
        result = data["choices"][0]["message"]["content"].strip()
    else:
        raise ValueError(f"Unsupported live model: {model}")
    expected = [f"[[FACT_{i}]]" for i in range(len(values))]
    if any(result.count(x) != 1 for x in expected):
        return verified_answer
    if any(
        re.search(r"\b\d+(?:[,.]\d+)?%?\b", result.replace(x, "")) for x in expected
    ):
        return verified_answer
    for i, value in enumerate(values):
        result = result.replace(f"[[FACT_{i}]]", value)
    return result or verified_answer


def answer(model, question, verified_answer):
    _load_dotenv()
    mode = os.getenv("MODE", "local").strip().lower()
    if mode == "live" and model in ("local", None):
        model = "claude"
    if mode == "live" or model in MODEL_IDS:
        return live_rephrase(model, verified_answer)
    if model not in ("local", None):
        raise ValueError(f"Unknown model: {model}")
    return verified_answer
