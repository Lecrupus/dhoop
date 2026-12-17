"""Hear warning symptoms in a Hindi voice note.

Amazon Transcribe (hi-IN) turns the voice note into text. This module spots
possible warning symptoms with plain phrase lists. Nothing escalates on a match
alone: he is shown what was heard and confirms with a button, because speech
can be misheard and "dard nahi hai" must not become an emergency.
"""
from __future__ import annotations

import json
import re
import time
import uuid
from typing import Optional

# Phrases in Devanagari and the Roman Hinglish that Transcribe sometimes returns.
PHRASES = {
    "chest_pain": ["सीने में दर्द", "सीने में", "छाती में दर्द", "छाती में", "सीना", "छाती", "seene", "chhati", "chest"],
    "breathless": ["साँस", "सांस", "दम फूल", "saans", "breath"],
    "one_side_weak": ["एक तरफ", "एक साइड", "सुन्न", "लकवा", "हाथ नहीं उठ", "पैर नहीं उठ", "sunn", "lakwa"],
    "slurred_speech": ["बोलने में", "बोल नहीं पा", "ज़बान", "जबान", "जुबान", "लड़खड़ा", "zuban"],
    "severe_headache": ["तेज़ सिरदर्द", "तेज सिरदर्द", "सिर में तेज", "सिर में बहुत", "सिर फट", "बहुत सिरदर्द", "sir dard"],
    "vision_loss": ["धुंधला", "दिखाई नहीं", "अंधेरा", "dhundhla"],
    "confusion": ["समझ नहीं आ", "उलझन", "होश नहीं"],
    "fainting": ["बेहोश", "behosh"],
    "cold_sweat": ["ठंडा पसीना", "पसीना", "pasina", "paseena", "sweat"],
    "nausea": ["जी मिचला", "मिचली", "उल्टी", "उलटी", "ulti", "vomit", "nausea", "ji michla"],
    "dizzy": ["चक्कर", "chakkar", "सिर घूम", "संतुलन", "गिर गया", "गिर गई"],
    "fever": ["बुखार", "bukhar", "bukhaar", "fever", "ताप"],
    "irregular_beat": ["अनियमित", "धड़कन", "धकधक", "धक-धक", "घबराहट", "dhadkan", "heartbeat", "palpitation"],
}


def find_symptoms(text: str) -> list[str]:
    """Possible warning symptoms mentioned in the text, in a stable order. Over-matching is fine:
    the person confirms each one before anything happens."""
    low = text.lower()
    return [code for code, phrases in PHRASES.items() if any(p.lower() in low for p in phrases)]


def transcribe_voice(audio: bytes, *, s3, transcribe, bucket: str, key: str,
                     timeout_s: float = 45.0) -> Optional[str]:
    """Upload an OGG/Opus voice note, run a hi-IN Transcribe job, return the text (or None)."""
    job = f"dhoop-{key[:12]}-{uuid.uuid4().hex[:10]}"
    media_key = f"voice/{key}/{job}.ogg"
    out_key = f"transcripts/{key}/{job}.json"
    s3.put_object(Bucket=bucket, Key=media_key, Body=audio, ContentType="audio/ogg")
    transcribe.start_transcription_job(
        TranscriptionJobName=job, LanguageCode="hi-IN", MediaFormat="ogg",
        Media={"MediaFileUri": f"s3://{bucket}/{media_key}"},
        OutputBucketName=bucket, OutputKey=out_key)
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        status = transcribe.get_transcription_job(TranscriptionJobName=job)["TranscriptionJob"]["TranscriptionJobStatus"]
        if status == "COMPLETED":
            body = json.loads(s3.get_object(Bucket=bucket, Key=out_key)["Body"].read())
            texts = [t["transcript"] for t in body.get("results", {}).get("transcripts", [])]
            return re.sub(r"\s+", " ", " ".join(texts)).strip() or None
        if status == "FAILED":
            return None
        time.sleep(1.5)
    return None
