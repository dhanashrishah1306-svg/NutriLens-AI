"""Vision-language model (VLM) back-end: Gemini (new google.genai SDK).

Used as an accuracy supplement / fallback when OCR fails to read ingredient and
allergen panels (e.g. dense small text, glare, skew). The VLM is asked to
transcribe the ingredient list and any "CONTAINS / MAY CONTAIN" allergen
statements exactly as printed on the pack, PLUS identify allergen groups and
INS additive codes in structured form.

Requires:  pip install -r requirements-vlm.txt
API key:   set GEMINI_API_KEY in the environment (see .env.example)

Never logs or returns the API key.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Optional

from PIL import Image  # optional dependency


@dataclass
class VlmResult:
    engine: str
    ingredients_text: str
    allergen_text: str
    full_text: str
    ok: bool
    note: str = ""
    allergen_groups: list[str] = field(default_factory=list)
    ins_codes: list[str] = field(default_factory=list)
    contains_statement: str = ""
    may_contain_statement: str = ""


class GeminiVLM:
    """Thin wrapper around the Google Generative AI (Gemini) API for label reading."""

    def __init__(self, api_key: Optional[str] = None, model: str = "gemini-3.5-flash-lite"):
        self.api_key = (api_key or "").strip() or __import__("os").environ.get("GEMINI_API_KEY", "").strip()
        self.model_name = model
        self._client = None
        self._init_error: Optional[str] = None

    @property
    def available(self) -> bool:
        self._ensure()
        return bool(self.api_key) and self._client is not None and self._init_error is None

    def _ensure(self) -> None:
        if self._client is not None or self._init_error is not None:
            return
        if not self.api_key:
            self._init_error = "GEMINI_API_KEY not set"
            return
        try:
            from google import genai  # new SDK
            self._client = genai.Client(api_key=self.api_key)
        except Exception as exc:  # pragma: no cover - network / import failure
            self._init_error = f"{type(exc).__name__}: {exc}"

    def extract(self, image_bytes: bytes) -> VlmResult:
        """Send a label image to Gemini and return transcribed ingredients + allergens + INS codes."""
        self._ensure()
        if not self.available:
            return VlmResult(
                engine="gemini",
                ingredients_text="",
                allergen_text="",
                full_text="",
                ok=False,
                note=self._init_error or "Gemini unavailable",
            )

        prompt = (
            "You are reading an Indian packaged-food product label. "
            "Transcribe EXACTLY what is printed. "
            "Return FOUR sections only, labelled as shown:\n\n"
            "INGREDIENTS:\n<full ingredient list as printed, or 'NOT FOUND'>\n\n"
            "ALLERGEN_STATEMENT:\n<any 'CONTAINS', 'MAY CONTAIN', 'TRACES OF' statement, or 'NONE'>\n\n"
            "ALLERGEN_GROUPS:\n<comma-separated list of allergen groups present: gluten, milk, egg, peanut, soy, fish, crustacean, sesame, sulphite, mustard, tree_nut, or 'NONE'>\n\n"
            "INS_CODES:\n<comma-separated list of INS/E additive codes like 330, 211, 322, 955, or 'NONE'>\n\n"
            "OTHER_TEXT:\n<any other readable text on the pack>\n\n"
            "Do not invent ingredients. If a section is not legible, write NOT FOUND."
        )

        try:
            img = Image.open(io.BytesIO(image_bytes))
            resp = self._client.models.generate_content(
                model=self.model_name,
                contents=[prompt, img],
            )
            text = (resp.text or "").strip()
        except Exception as exc:  # pragma: no cover - network / API failure
            return VlmResult(
                engine="gemini",
                ingredients_text="",
                allergen_text="",
                full_text="",
                ok=False,
                note=f"{type(exc).__name__}: {exc}",
            )

        ingredients_text = self._section(text, "INGREDIENTS")
        allergen_text = self._section(text, "ALLERGEN_STATEMENT")
        allergen_groups_text = self._section(text, "ALLERGEN_GROUPS")
        ins_codes_text = self._section(text, "INS_CODES")
        other_text = self._section(text, "OTHER_TEXT")

        allergen_groups = self._parse_comma_list(allergen_groups_text)
        ins_codes = self._parse_comma_list(ins_codes_text)

        contains_statement = ""
        may_contain_statement = ""
        if allergen_text and allergen_text != "NONE":
            low = allergen_text.lower()
            if "may contain" in low or "traces" in low:
                may_contain_statement = allergen_text
            else:
                contains_statement = allergen_text

        full_text = "\n".join(
            s for s in [ingredients_text, allergen_text, other_text]
            if s and s not in ("NOT FOUND", "NONE")
        )
        ok = bool(ingredients_text and ingredients_text != "NOT FOUND")
        return VlmResult(
            engine="gemini",
            ingredients_text=ingredients_text,
            allergen_text=allergen_text,
            full_text=full_text,
            ok=ok,
            note="ok" if ok else "no ingredients legible",
            allergen_groups=allergen_groups,
            ins_codes=ins_codes,
            contains_statement=contains_statement,
            may_contain_statement=may_contain_statement,
        )

    @staticmethod
    def _section(text: str, label: str) -> str:
        """Extract the body of a labelled section from the VLM response."""
        pattern = re.compile(
            rf"{re.escape(label)}\s*:\s*\n?(.*?)(?=\n\s*(?:INGREDIENTS|ALLERGEN_STATEMENT|ALLERGEN_GROUPS|INS_CODES|OTHER_TEXT)\s*:|$)",
            re.I | re.S,
        )
        m = pattern.search(text)
        if not m:
            return ""
        return m.group(1).strip()

    @staticmethod
    def _parse_comma_list(text: str) -> list[str]:
        """Parse a comma-separated list, filtering out NONE/empty."""
        if not text or text.strip().upper() in ("NONE", "NOT FOUND", ""):
            return []
        parts = [p.strip() for p in text.split(",")]
        return [p for p in parts if p and p.upper() not in ("NONE", "NOT FOUND")]
