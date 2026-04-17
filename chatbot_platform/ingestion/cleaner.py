"""
ingestion/cleaner.py
====================
Normalises raw text extracted from websites and PDFs.
"""

from __future__ import annotations

import re
import unicodedata


class Cleaner:
    # Collapse any whitespace sequence (including \t \n \r) to a single space
    _WS = re.compile(r"\s+")
    # Strip common ligatures and fancy quotes that confuse tokenisers
    _REPLACE_MAP = str.maketrans({
        "\u2018": "'", "\u2019": "'",
        "\u201c": '"', "\u201d": '"',
        "\u2013": "-", "\u2014": "-",
        "\ufb01": "fi", "\ufb02": "fl",
        "\u00a0": " ",
    })

    def clean(self, text: str) -> str:
        if not text:
            return ""

        # Unicode normalisation (NFC → consistent codepoints)
        text = unicodedata.normalize("NFC", text)

        # Replace fancy punctuation
        text = text.translate(self._REPLACE_MAP)

        # Collapse whitespace
        text = self._WS.sub(" ", text)

        # Strip control characters (keep printable + space)
        text = "".join(ch for ch in text if unicodedata.category(ch)[0] != "C")

        return text.strip()
