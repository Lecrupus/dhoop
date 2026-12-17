"""Hindi voice replies with Amazon Polly (Kajal, neural, hi-IN)."""
from __future__ import annotations

import time

VOICE = {"VoiceId": "Kajal", "Engine": "neural", "LanguageCode": "hi-IN"}


def speak(text: str, polly) -> tuple[bytes, dict]:
    """Return (mp3 bytes, meta). Polly's limit is 3,000 characters; our lines are ~200."""
    t0 = time.time()
    resp = polly.synthesize_speech(Text=text[:2900], OutputFormat="mp3", TextType="text", **VOICE)
    audio = resp["AudioStream"].read()
    return audio, {"voice": "Kajal (neural, hi-IN)", "latency_ms": int((time.time() - t0) * 1000),
                   "chars": len(text), "bytes": len(audio)}
