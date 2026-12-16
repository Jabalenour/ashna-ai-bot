"""
ai.py — Google Gemini REST ক্লায়েন্ট (কোনো SDK লাগে না)।
ফিচার: মাল্টি API-key রোটেশন, টেক্সট চ্যাট, ভিশন (ছবি পড়া), ছবি জেনারেশন + ফ্রি ফলব্যাক।
"""
from __future__ import annotations

import asyncio
import base64
import json
import random
import urllib.parse

import httpx

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
POLLINATIONS = "https://image.pollinations.ai/prompt/"


class AIError(Exception):
    """ব্যবহারকারীকে দেখানোর মতো পরিষ্কার এরর।"""


def _extract_error(text: str) -> str:
    try:
        data = json.loads(text)
        return str(data.get("error", {}).get("message", text))[:300]
    except Exception:
        return text[:300]


def _parts_text(resp: dict) -> str:
    try:
        cands = resp.get("candidates") or []
        if not cands:
            fb = resp.get("promptFeedback", {}).get("blockReason")
            raise AIError(f"উত্তর ব্লক হয়েছে ({fb or 'no candidates'})। অন্যভাবে জিজ্ঞেস করুন।")
        parts = cands[0].get("content", {}).get("parts", []) or []
        out = "".join(p.get("text", "") for p in parts).strip()
        if not out:
            raise AIError("AI খালি উত্তর দিয়েছে, আবার চেষ্টা করুন।")
        return out
    except AIError:
        raise
    except Exception as exc:  # noqa: BLE001
        raise AIError(f"রেসপন্স পড়তে সমস্যা: {exc}") from exc


class AIClient:
    def __init__(self, api_keys: list[str], text_model: str, image_model: str,
                 temperature: float = 0.8, max_output_tokens: int = 2048,
                 timeout: float = 180.0):
        self.keys = [k for k in api_keys if k]
        if not self.keys:
            raise AIError("GEMINI_API_KEY সেট করা হয়নি।")
        self._i = 0
        self.text_model = text_model
        self.image_model = image_model
        self.temperature = temperature
        self.max_output_tokens = max_output_tokens
        self.timeout = timeout

    # ------------------------------------------------------------- internals
    @property
    def key(self) -> str:
        return self.keys[self._i % len(self.keys)]

    def _rotate(self) -> None:
        if len(self.keys) > 1:
            self._i = (self._i + 1) % len(self.keys)

    async def _call(self, model: str, payload: dict) -> dict:
        url = f"{API_BASE}/models/{model}:generateContent"
        last: AIError | None = None
        for _ in range(max(len(self.keys), 1) * 2):
            try:
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    r = await client.post(url, params={"key": self.key}, json=payload)
            except httpx.HTTPError as exc:
                last = AIError(f"নেটওয়ার্ক সমস্যা: {exc}")
                await asyncio.sleep(1.2)
                continue

            if r.status_code == 200:
                return r.json()

            msg = _extract_error(r.text)
            last = AIError(f"Gemini {r.status_code}: {msg}")
            if r.status_code in (401, 403, 429, 500, 502, 503, 504):
                self._rotate()
                await asyncio.sleep(1.5)
                continue
            break
        raise last or AIError("অজানা এরর হয়েছে।")

    @staticmethod
    def _contents(history: list[dict]) -> list[dict]:
        out = []
        for m in history:
            role = "model" if m.get("role") in ("model", "assistant", "ai") else "user"
            out.append({"role": role, "parts": [{"text": m.get("text", "")}]})
        return out

    # ------------------------------------------------------------------ chat
    async def chat(self, system: str, history: list[dict]) -> str:
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": self._contents(history),
            "generationConfig": {
                "temperature": self.temperature,
                "maxOutputTokens": self.max_output_tokens,
                "topP": 0.95,
            },
        }
        return _parts_text(await self._call(self.text_model, payload))

    # ----------------------------------------------------------------- vision
    async def vision(self, image_bytes: bytes, mime: str, prompt: str, system: str) -> str:
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {"inlineData": {
                        "mimeType": mime,
                        "data": base64.b64encode(image_bytes).decode(),
                    }},
                ],
            }],
            "generationConfig": {"temperature": 0.6, "maxOutputTokens": self.max_output_tokens},
        }
        return _parts_text(await self._call(self.text_model, payload))

    # --------------------------------------------------------- image generate
    async def generate_image(self, prompt: str) -> tuple[bytes, str]:
        """(image_bytes, note) রিটার্ন করে। প্রথমে Gemini, না হলে ফ্রি ফলব্যাক।"""
        note = ""
        try:
            payload = {
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]},
            }
            resp = await self._call(self.image_model, payload)
            cands = resp.get("candidates") or []
            if cands:
                for part in cands[0].get("content", {}).get("parts", []) or []:
                    inline = part.get("inlineData") or part.get("inline_data")
                    if inline and inline.get("data"):
                        mime = inline.get("mimeType", "image/png")
                        return base64.b64decode(inline["data"]), note
            note = "Gemini ইমেজ মডেল ছবি দেয়নি, ফলব্যাক ব্যবহার করছি।"
        except AIError as exc:
            note = f"Gemini ইমেজ মডেল: {exc}"

        # ---------- ফ্রি ফলব্যাক (কোনো API key লাগে না) ----------
        seed = random.randint(1, 9_999_999)
        url = (
            POLLINATIONS
            + urllib.parse.quote(prompt)
            + f"?width=1024&height=1024&seed={seed}&nologo=true&enhance=true&safe=true"
        )
        try:
            async with httpx.AsyncClient(timeout=240.0, follow_redirects=True) as client:
                r = await client.get(url)
                if r.status_code == 200 and r.content[:4] not in (b"", ) and len(r.content) > 5000:
                    return r.content, note
            raise AIError("ফলব্যাক ইমেজ সার্ভার উত্তর দেয়নি।")
        except httpx.HTTPError as exc:
            raise AIError(f"ছবি তৈরি ব্যর্থ: {exc}") from exc
