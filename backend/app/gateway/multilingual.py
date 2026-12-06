import re
from typing import Tuple, Optional
from app.gateway.chat_gateway import ChatGateway


# Offline deterministic glossary for financial Hindi to ensure 100% zero-cost resilience
HINDI_FINANCIAL_GLOSSARY = [
    (r"(?<![\u0900-\u097f])कच्चे तेल(?![\u0900-\u097f])", "crude oil"),
    (r"(?<![\u0900-\u097f])कच्चा तेल(?![\u0900-\u097f])", "crude oil"),
    (r"(?<![\u0900-\u097f])कीमतों में(?![\u0900-\u097f])", "in prices"),
    (r"(?<![\u0900-\u097f])कीमत(?![\u0900-\u097f])", "price"),
    (r"(?<![\u0900-\u097f])बढ़ोतरी(?![\u0900-\u097f])", "surge / increase"),
    (r"(?<![\u0900-\u097f])गिरावट(?![\u0900-\u097f])", "fall / slump"),
    (r"(?<![\u0900-\u097f])भारतीय रिजर्व बैंक(?![\u0900-\u097f])", "Reserve Bank of India (RBI)"),
    (r"(?<![\u0900-\u097f])आरबीआई(?![\u0900-\u097f])", "RBI"),
    (r"(?<![\u0900-\u097f])रेपो रेट(?![\u0900-\u097f])", "repo rate"),
    (r"(?<![\u0900-\u097f])ब्याज दर(ों)?(?![\u0900-\u097f])", "interest rate(s)"),
    (r"(?<![\u0900-\u097f])मुद्रास्फीति(?![\u0900-\u097f])", "inflation"),
    (r"(?<![\u0900-\u097f])महंगाई(?![\u0900-\u097f])", "inflation"),
    (r"(?<![\u0900-\u097f])रुपया(?![\u0900-\u097f])", "Indian Rupee (INR)"),
    (r"(?<![\u0900-\u097f])अमेरिकी डॉलर(?![\u0900-\u097f])", "US Dollar (USD)"),
    (r"(?<![\u0900-\u097f])शेयर बाजार(?![\u0900-\u097f])", "stock market"),
    (r"(?<![\u0900-\u097f])सेंसेक्स(?![\u0900-\u097f])", "Sensex"),
    (r"(?<![\u0900-\u097f])निफ्टी(?![\u0900-\u097f])", "Nifty"),
    (r"(?<![\u0900-\u097f])घाटा(?![\u0900-\u097f])", "deficit / loss"),
    (r"(?<![\u0900-\u097f])मुनाफा(?![\u0900-\u097f])", "profit"),
    (r"(?<![\u0900-\u097f])कंपनियां(?![\u0900-\u097f])", "companies"),
    (r"(?<![\u0900-\u097f])कंपनी(?![\u0900-\u097f])", "company"),
    (r"(?<![\u0900-\u097f])निर्यात(?![\u0900-\u097f])", "exports"),
    (r"(?<![\u0900-\u097f])आयात(?![\u0900-\u097f])", "imports"),
    (r"(?<![\u0900-\u097f])प्रतिबंध(?![\u0900-\u097f])", "tariffs / sanctions"),
    (r"(?<![\u0900-\u097f])शुल्क(?![\u0900-\u097f])", "duty / tariff"),
]


class MultiLingualProcessor:
    """
    Detects Hindi/Devanagari financial inputs, isolates NSE tickers and numbers,
    and converts text to standardized English financial reporting phrasing.
    """

    @staticmethod
    def is_devanagari(text: str) -> bool:
        """
        Returns True if text contains characters in the Devanagari unicode block (\u0900 - \u097F).
        """
        for ch in text:
            if "\u0900" <= ch <= "\u097f":
                return True
        return False

    @staticmethod
    def offline_translate(text: str) -> str:
        """
        Deterministic word-level and phrase-level glossary fallback.
        """
        result = text
        for pattern, replacement in HINDI_FINANCIAL_GLOSSARY:
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
        # Clean any leftover non-ascii Devanagari characters gracefully if phrase translation was partial
        cleaned = re.sub(r"[\u0900-\u097f]+", " ", result)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        return cleaned or text

    @classmethod
    async def process_input_text(
        cls,
        text: str,
        chat_gateway: Optional[ChatGateway] = None,
    ) -> Tuple[str, str, Optional[str]]:
        """
        Takes raw event text.
        Returns: (english_text, detected_language, original_text_if_translated)
        """
        if not text or not cls.is_devanagari(text):
            return text, "en", None

        original_text = text

        # Attempt high-quality translation via Free LLM Gateway if available
        if chat_gateway:
            prompt = (
                "You are an expert bilingual Indian financial translator. "
                "Translate the following Hindi financial news headline/story into clear, professional English "
                "financial reporting phrasing.\n"
                "Rules:\n"
                "1. Keep all NSE/BSE company tickers, Indian stock names (e.g. Reliance, TCS, Maruti), and institutions (RBI, SEBI) intact.\n"
                "2. Keep all numbers, percentages (%), and currency amounts (₹, Cr, Lakh) exact.\n"
                "3. Return ONLY the English translation without any preamble or quotes.\n\n"
                f"Hindi Text: {text}"
            )
            try:
                res = await chat_gateway.chat([{"role": "user", "content": prompt}], max_tokens=250)
                if isinstance(res, str) and len(res.strip()) > 5:
                    return res.strip(), "hi", original_text
            except Exception:
                pass

        # Fallback to offline deterministic glossary
        translated = cls.offline_translate(text)
        return translated, "hi", original_text
