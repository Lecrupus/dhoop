"""Minimal Telegram Bot API client (standard library only)."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
import uuid

API = "https://api.telegram.org"
BACKOFF_S = (0.5, 1.5)      # waits between tries; a repeated message is better than a lost alert


def _retryable(e: Exception) -> bool:
    """Network trouble, throttling and Telegram's own errors. Not 4xx: a blocked bot stays blocked."""
    if isinstance(e, urllib.error.HTTPError):
        return e.code == 429 or e.code >= 500
    return isinstance(e, OSError)      # URLError, TimeoutError, connection resets


class Telegram:
    def __init__(self, token: str, timeout: float = 6.0):
        self.token = token
        self.timeout = timeout

    def call(self, method: str, **params) -> dict:
        body = json.dumps({k: v for k, v in params.items() if v is not None}).encode()
        req = urllib.request.Request(f"{API}/bot{self.token}/{method}", data=body,
                                     headers={"Content-Type": "application/json"})
        for wait in (*BACKOFF_S, None):
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as r:
                    return json.loads(r.read())
            except Exception as e:
                if wait is None or not _retryable(e):
                    raise
                time.sleep(wait)

    def send(self, chat_id, text: str, buttons=None, reply_keyboard=None, remove_keyboard=False, md=False,
             persistent=False):
        markup = None
        if buttons:
            markup = {"inline_keyboard": [[{"text": t, "callback_data": d} for t, d in row] for row in buttons]}
        elif reply_keyboard:
            markup = {"keyboard": reply_keyboard, "resize_keyboard": True, "one_time_keyboard": not persistent}
            if persistent:
                markup["is_persistent"] = True
        elif remove_keyboard:
            markup = {"remove_keyboard": True}
        return self.call("sendMessage", chat_id=chat_id, text=text, reply_markup=markup,
                         parse_mode="Markdown" if md else None)

    def answer_callback(self, callback_id: str, text: str = ""):
        return self.call("answerCallbackQuery", callback_query_id=callback_id, text=text or None)

    def send_voice(self, chat_id, mp3: bytes, caption: str = ""):
        boundary = uuid.uuid4().hex
        parts = []
        for name, value in (("chat_id", str(chat_id)), ("caption", caption[:1000])):
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
        parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="voice"; filename="dhoop.mp3"\r\n'
                     f'Content-Type: audio/mpeg\r\n\r\n'.encode() + mp3 + b"\r\n")
        parts.append(f"--{boundary}--\r\n".encode())
        req = urllib.request.Request(f"{API}/bot{self.token}/sendVoice", data=b"".join(parts),
                                     headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            return json.loads(r.read())

    def download_file(self, file_id: str) -> bytes:
        info = self.call("getFile", file_id=file_id)["result"]
        with urllib.request.urlopen(f"{API}/file/bot{self.token}/{info['file_path']}", timeout=self.timeout) as r:
            return r.read()
