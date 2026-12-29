"""
Urdu Script Conversion & Bilingual Output Helpers
==================================================
Keeps on-screen display text in clean Roman Urdu while ensuring that
Microsoft Edge Neural TTS (`ur-PK-*` / `ur-IN-*`) receives genuine
Perso-Arabic Urdu script (`اردو`) for natural pronunciation.
"""

import re
from typing import Tuple

_URDU_CHAR_RE = re.compile(r"[\u0600-\u06FF]")

# High-frequency Roman Urdu phrases (longest match first)
_PHRASE_MAP = [
    ("assalam-o-alaikum", "السلام علیکم"),
    ("assalam o alaikum", "السلام علیکم"),
    ("assalamualaikum", "السلام علیکم"),
    ("walaikum assalam", "وعلیکم السلام"),
    ("khush amdeed", "خوش آمدید"),
    ("khushamdeed", "خوش آمدید"),
    ("cash on delivery", "کیش آن ڈیلیوری"),
    ("in sha allah", "ان شاء اللہ"),
    ("inshallah", "ان شاء اللہ"),
    ("masha allah", "ماشاء اللہ"),
    ("mashallah", "ماشاء اللہ"),
    ("subhan allah", "سبحان اللہ"),
    ("bohat shukriya", "بہت شکریہ"),
    ("bahut shukriya", "بہت شکریہ"),
    ("bohat khushi", "بہت خوشی"),
    ("bahut khushi", "بہت خوشی"),
    ("kya haal hai", "کیا حال ہے"),
    ("aap kaise hain", "آپ کیسے ہیں"),
    ("main aap ki", "میں آپ کی"),
    ("aap ki", "آپ کی"),
    ("aap ka", "آپ کا"),
    ("aap ke", "آپ کے"),
    ("aap ko", "آپ کو"),
    ("aap se", "آپ سے"),
    ("mera naam", "میرا نام"),
    ("aapka naam", "آپ کا نام"),
    ("apna naam", "اپنا نام"),
    ("kya madad", "کیا مدد"),
    ("madad kar sakta hoon", "مدد کر سکتا ہوں"),
    ("madad kar sakti hoon", "مدد کر سکتی ہوں"),
    ("kar sakta hoon", "کر سکتا ہوں"),
    ("kar sakti hoon", "کر سکتی ہوں"),
    ("kar doon", "کر دوں"),
    ("bata dein", "بتا دیں"),
    ("bata sakte hain", "بتا سکتے ہیں"),
    ("dikha deta hoon", "دکھا دیتا ہوں"),
    ("dikha deti hoon", "دکھا دیتی ہوں"),
    ("shuru karein", "شروع کریں"),
    ("confirm karo", "کنفرم کرو"),
    ("confirm order", "آرڈر کنفرم"),
    ("add to cart", "کارٹ میں شامل"),
    ("theek hai", "ٹھیک ہے"),
    ("ji bilkul", "جی بالکل"),
    ("arey wah", "ارے واہ"),
    ("hamare paas", "ہمارے پاس"),
    ("free delivery", "مفت ڈیلیوری"),
    ("out of stock", "اسٹاک ختم"),
    ("in stock", "دستیاب ہے"),
]

# Word-level Roman Urdu -> Urdu script dictionary
_WORD_MAP = {
    "assalam": "السلام",
    "alaikum": "علیکم",
    "salam": "سلام",
    "hello": "ہیلو",
    "hi": "ہائے",
    "welcome": "خوش آمدید",
    "to": "میں",
    "our": "ہمارے",
    "store": "اسٹور",
    "shop": "دکان",
    "mein": "میں",
    "me": "میں",
    "main": "میں",
    "hum": "ہم",
    "hamara": "ہمارا",
    "hamari": "ہماری",
    "hamare": "ہمارے",
    "mera": "میرا",
    "meri": "میری",
    "mere": "میرے",
    "apna": "اپنا",
    "apni": "اپنی",
    "apne": "اپنے",
    "aap": "آپ",
    "ap": "آپ",
    "aapse": "آپ سے",
    "tum": "تم",
    "naam": "نام",
    "name": "نام",
    "hai": "ہے",
    "hain": "ہیں",
    "hoon": "ہوں",
    "hun": "ہوں",
    "ho": "ہو",
    "tha": "تھا",
    "thi": "تھی",
    "aur": "اور",
    "ya": "یا",
    "lekin": "لیکن",
    "magar": "مگر",
    "kyun": "کیوں",
    "kyunki": "کیونکہ",
    "taake": "تاکہ",
    "taki": "تاکہ",
    "agar": "اگر",
    "toh": "تو",
    "to": "تو",
    "jab": "جب",
    "tak": "تک",
    "ab": "اب",
    "abhi": "ابھی",
    "aaj": "آج",
    "kal": "کل",
    "kya": "کیا",
    "kaun": "کون",
    "kahan": "کہاں",
    "kaise": "کیسے",
    "kaisa": "کیسا",
    "kaisi": "کیسی",
    "kitna": "کتنا",
    "kitne": "کتنے",
    "kitni": "کتنی",
    "kab": "کب",
    "ki": "کی",
    "ka": "کا",
    "ke": "کے",
    "ko": "کو",
    "se": "سے",
    "par": "پر",
    "pe": "پہ",
    "liye": "لیے",
    "liyay": "لیے",
    "saath": "ساتھ",
    "sath": "ساتھ",
    "paas": "پاس",
    "pas": "پاس",
    "andar": "اندر",
    "bahar": "باہر",
    "madad": "مدد",
    "help": "مدد",
    "hazir": "حاضر",
    "haazir": "حاضر",
    "shuru": "شروع",
    "karein": "کریں",
    "karen": "کریں",
    "karo": "کرو",
    "karna": "کرنا",
    "karni": "کرنی",
    "karte": "کرتے",
    "karta": "کرتا",
    "karti": "کرتی",
    "sakta": "سکتا",
    "sakti": "سکتی",
    "sakte": "سکتے",
    "chahiye": "چاہیے",
    "chahie": "چاہیے",
    "chahte": "چاہتے",
    "chahti": "چاہتی",
    "pasand": "پسند",
    "bata": "بتا",
    "batayein": "بتائیں",
    "bataiye": "بتائیے",
    "batao": "بتاؤ",
    "dein": "دیں",
    "den": "دیں",
    "do": "دو",
    "dikhao": "دکھاؤ",
    "dikha": "دکھا",
    "dikhayein": "دکھائیں",
    "dekhein": "دیکھیں",
    "dekh": "دیکھ",
    "lena": "لینا",
    "leni": "لینی",
    "kharidna": "خریدنا",
    "shopping": "شاپنگ",
    "products": "پراڈکٹس",
    "product": "پراڈکٹ",
    "collection": "کلیکشن",
    "catalog": "کیٹلاگ",
    "category": "کیٹیگری",
    "price": "قیمت",
    "qimat": "قیمت",
    "qeemat": "قیمت",
    "rate": "ریٹ",
    "rupees": "روپے",
    "rupay": "روپے",
    "rupee": "روپے",
    "pkr": "روپے",
    "rs": "روپے",
    "color": "رنگ",
    "rang": "رنگ",
    "size": "سائز",
    "stock": "اسٹاک",
    "available": "دستیاب",
    "maujood": "موجود",
    "mojood": "موجود",
    "order": "آرڈر",
    "cart": "کارٹ",
    "checkout": "چیک آؤٹ",
    "delivery": "ڈیلیوری",
    "shipping": "شپنگ",
    "return": "واپسی",
    "refund": "رقم واپسی",
    "exchange": "تبدیلی",
    "policy": "پالیسی",
    "guarantee": "گارنٹی",
    "warranty": "وارنٹی",
    "address": "پتہ",
    "phone": "فون",
    "number": "نمبر",
    "email": "ای میل",
    "confirm": "کنفرم",
    "cancel": "منسوخ",
    "status": "اسٹیٹس",
    "track": "ٹریک",
    "ji": "جی",
    "haan": "ہاں",
    "han": "ہاں",
    "hanji": "ہاں جی",
    "nahi": "نہیں",
    "na": "نہ",
    "bilkul": "بالکل",
    "zaroor": "ضرور",
    "shukriya": "شکریہ",
    "shukria": "شکریہ",
    "thanks": "شکریہ",
    "bohat": "بہت",
    "bahut": "بہت",
    "acha": "اچھا",
    "accha": "اچھا",
    "achi": "اچھی",
    "ache": "اچھے",
    "behtareen": "بہترین",
    "behtar": "بہتر",
    "zabardast": "زبردست",
    "khoobsurat": "خوبصورت",
    "pyara": "پیارا",
    "khushi": "خوشی",
    "hui": "ہوئی",
    "hua": "ہوا",
    "bhai": "بھائی",
    "behan": "بہن",
    "sir": "سر",
    "madam": "میڈم",
    "dost": "دوست",
    "please": "براہ کرم",
    "kindly": "براہ کرم",
    "meherbani": "مہربانی",
    "maafi": "معافی",
    "maaf": "معاف",
    "dobara": "دوبارہ",
    "samjha": "سمجھا",
    "samjhi": "سمجھی",
    "mukhatab": "مخاطب",
    "yeh": "یہ",
    "ye": "یہ",
    "woh": "وہ",
    "wo": "وہ",
    "is": "اس",
    "us": "اس",
    "in": "ان",
    "un": "ان",
    "sab": "سب",
    "kuch": "کچھ",
    "koi": "کوئی",
    "ek": "ایک",
    "aik": "ایک",
    "do": "دو",
    "teen": "تین",
    "chaar": "چار",
    "paanch": "پانچ",
    "sasta": "سستا",
    "mehenga": "مہنگا",
    "naya": "نیا",
    "nayi": "نئی",
    "naye": "نئے",
    "shirt": "شرٹ",
    "shirts": "شرٹس",
    "suit": "سوٹ",
    "suits": "سوٹس",
    "kurta": "کرتا",
    "dress": "لباس",
    "shoes": "جوتے",
    "bag": "بیگ",
    "black": "کالا",
    "white": "سفید",
    "blue": "نیلا",
    "red": "لال",
    "green": "سبز",
    "cotton": "کاٹن",
    "lawn": "لان",
    "chaliye": "چلیے",
    "chalein": "چلیں",
    "chalte": "چلتے",
    "aaiye": "آئیے",
    "asad": "اسد",
    "uzma": "عظمیٰ",
    "ali": "علی",
    "ahmed": "احمد",
    "bilal": "بلال",
    "hamza": "حمزہ",
    "sara": "سارہ",
    "ayesha": "عائشہ",
    "fatima": "فاطمہ",
    "zain": "زین",
    "usman": "عثمان",
    "umar": "عمر",
    "hassan": "حسن",
    "hussain": "حسین",
    "salman": "سلمان",
    "gul": "گل",
    "merchant": "مرچنٹ",
    "bazaar": "بازار",
    "bazar": "بازار",
    "ai": "اے آئی",
    "salesman": "سیلز مین",
    "assistant": "اسسٹنٹ",
    "small": "اسمال",
    "medium": "میڈیم",
    "large": "لارج",
    "xl": "ایکس ایل",
    "xxl": "ڈبل ایکس ایل",
    "only": "صرف",
    "left": "باقی",
    "din": "دن",
    "roz": "روز",
    "final": "آخری",
    "total": "کل",
    "subtotal": "ذیلی کل",
    "payment": "ادائیگی",
    "ready": "تیار",
    "information": "معلومات",
    "provide": "فراہم",
    "detail": "تفصیل",
    "details": "تفصیلات",
    "quality": "کوالٹی",
    "premium": "پریمیم",
    "choice": "پسند",
    "baat": "بات",
    "sawaal": "سوال",
    "sawal": "سوال",
    "jawab": "جواب",
    "cheez": "چیز",
    "talash": "تلاش",
    "dhoond": "ڈھونڈ",
    "dhoondh": "ڈھونڈ",
    "rahe": "رہے",
    "raha": "رہا",
    "rahi": "رہی",
    "mil": "مل",
    "kar": "کر",
    "ke": "کے",
    "zaroor": "ضرور",
    "poochein": "پوچھیں",
    "pochein": "پوچھیں",
    "sunein": "سنیں",
    "sunain": "سنیں",
    "di": "دی",
    "dia": "دیا",
    "diya": "دیا",
    "gaya": "گیا",
    "gayi": "گئی",
    "gaye": "گئے",
}

_DIGRAPH_MAP = [
    ("sh", "ش"),
    ("ch", "چ"),
    ("kh", "خ"),
    ("gh", "غ"),
    ("th", "تھ"),
    ("ph", "پھ"),
    ("bh", "بھ"),
    ("dh", "دھ"),
    ("zh", "ژ"),
    ("oo", "و"),
    ("ee", "ی"),
    ("ai", "ے"),
    ("au", "و"),
]

_CHAR_MAP = {
    "a": "ا",
    "b": "ب",
    "c": "ک",
    "d": "د",
    "e": "ے",
    "f": "ف",
    "g": "گ",
    "h": "ہ",
    "i": "ی",
    "j": "ج",
    "k": "ک",
    "l": "ل",
    "m": "م",
    "n": "ن",
    "o": "و",
    "p": "پ",
    "q": "ق",
    "r": "ر",
    "s": "س",
    "t": "ت",
    "u": "و",
    "v": "و",
    "w": "و",
    "x": "کس",
    "y": "ی",
    "z": "ز",
}


def has_urdu_script(text: str) -> bool:
    """True if text contains Arabic/Urdu Unicode characters."""
    return bool(text and _URDU_CHAR_RE.search(text))


def _phonetic_word_to_urdu(word: str) -> str:
    """Phonetic fallback transliteration for unknown Roman Urdu / proper nouns."""
    lower = word.lower()
    if not lower.isascii() or not any(c.isalpha() for c in lower):
        return word
    if lower in _WORD_MAP:
        return _WORD_MAP[lower]

    out = []
    i = 0
    n = len(lower)
    while i < n:
        matched_di = False
        if i + 1 < n:
            pair = lower[i : i + 2]
            for dg, urdu_dg in _DIGRAPH_MAP:
                if pair == dg:
                    # Skip medial short vowel "oo"/"ee" at very end carefully
                    out.append(urdu_dg)
                    i += 2
                    matched_di = True
                    break
        if matched_di:
            continue

        ch = lower[i]
        if ch in ("a", "e", "i", "o", "u") and 0 < i < n - 1:
            # Skip short medial vowels except explicit long hints
            if ch in ("i", "e"):
                out.append("ی")
            elif ch in ("o", "u"):
                out.append("و")
            elif ch == "a" and i == 0:
                out.append("ا")
            i += 1
            continue

        if i == 0 and ch == "a":
            out.append("ا")
        elif i == n - 1 and ch == "a":
            out.append("ہ")
        elif i == n - 1 and ch == "e":
            out.append("ے")
        elif ch in _CHAR_MAP:
            out.append(_CHAR_MAP[ch])
        else:
            out.append(ch)
        i += 1

    return "".join(out) or word


def roman_urdu_to_urdu_script(text: str) -> str:
    """
    Converts Roman Urdu (Latin script) text into readable Perso-Arabic Urdu script
    for Edge-TTS synthesis while preserving numbers and Urdu punctuation.
    If the input already contains Urdu script, returns it with normalized currency/punctuation.
    """
    if not text or not text.strip():
        return ""
    if has_urdu_script(text):
        return text.strip()

    normalized = text.strip()
    # Normalize currency: "Rs. 1,500" / "PKR 1500" -> "1500 روپے"
    normalized = re.sub(
        r"\b(?:Rs\.?|PKR)\s*([\d,]+(?:\.\d+)?)\b",
        lambda m: f"{m.group(1).replace(',', '')} روپے",
        normalized,
        flags=re.IGNORECASE,
    )
    normalized = re.sub(r"(?<=\d),(?=\d{3}\b)", "", normalized)

    # Apply multi-word phrase replacements first (case-insensitive)
    for phrase, urdu_phrase in _PHRASE_MAP:
        normalized = re.sub(
            r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
            urdu_phrase,
            normalized,
            flags=re.IGNORECASE,
        )

    # Convert remaining Latin words token-by-token
    def _replace_word(match: re.Match) -> str:
        token = match.group(0)
        key = token.lower()
        if key in _WORD_MAP:
            return _WORD_MAP[key]
        return _phonetic_word_to_urdu(token)

    converted = re.sub(r"[A-Za-z]+", _replace_word, normalized)

    # Convert punctuation to Urdu punctuation for natural Edge-TTS prosody
    converted = converted.replace("?", "؟").replace(",", "،")
    converted = re.sub(r"\.(?!\d)", "۔", converted)
    converted = re.sub(r"\s+", " ", converted).strip()
    return converted


def urdu_script_to_roman_fallback(text: str) -> str:
    """
    Lightweight reverse helper when Edge-TTS falls back to an English voice
    (`en-US-AndrewNeural` / `en-US-AvaNeural`) that cannot synthesize Urdu script.
    """
    if not text or not has_urdu_script(text):
        return text
    reverse_phrases = [(u, p.title() if p == "assalam-o-alaikum" else p) for p, u in _PHRASE_MAP]
    out = text
    for urdu_p, roman_p in reverse_phrases:
        out = out.replace(urdu_p, roman_p)
    reverse_words = {u: r for r, u in _WORD_MAP.items()}
    for urdu_w, roman_w in reverse_words.items():
        out = re.sub(r"(?<!\S)" + re.escape(urdu_w) + r"(?!\S)", roman_w, out)
    out = out.replace("۔", ".").replace("،", ",").replace("؟", "?")
    # Strip any untranslated Arabic-block chars so English voices never reject input
    out = _URDU_CHAR_RE.sub("", out)
    out = re.sub(r"\s+", " ", out).strip()
    return out or "Welcome to our store. How can I help you today?"


def build_welcome_texts(
    store_name: str,
    salesman_name: str,
    language: str = "ur-PK",
    salesman_gender: str = "male",
) -> Tuple[str, str]:
    """
    Returns `(display_reply, tts_text)` for the initial storefront welcome greeting.
    Kept short (<2s speech) with salam, salesman name, and name request only —
    zero product category assumptions before the customer speaks.
    """
    is_english = bool(language and "en" in language.lower())
    if is_english:
        msg = f"Assalam-o-Alaikum! I'm {salesman_name}. May I know your name?"
        return msg, msg

    display_msg = f"Assalam-o-Alaikum! Main {salesman_name} hoon. Aap ka naam kya hai?"
    urdu_salesman = roman_urdu_to_urdu_script(salesman_name)
    tts_msg = f"السلام علیکم! میں {urdu_salesman} ہوں۔ آپ کا نام کیا ہے؟"
    return display_msg, tts_msg


def parse_display_and_tts(raw_text: str, language: str = "ur-PK") -> Tuple[str, str]:
    """
    Parses LLM output that may contain `DISPLAY:` and `TTS:` lines.
    - Always returns `display_text` in clean Roman Urdu / English (no tags).
    - Always returns `tts_text` in Urdu script for `ur-PK` (converting Roman Urdu
      automatically if the LLM omitted `TTS:` or wrote Latin characters).
    """
    text = (raw_text or "").strip()
    if not text:
        return "", ""

    is_english = bool(language and "en" in language.lower())

    display_match = re.search(
        r"(?:^|\n)\s*DISPLAY\s*:\s*(.+?)(?=(?:\n\s*TTS\s*:)|$)",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    tts_match = re.search(
        r"(?:^|\n)\s*TTS\s*:\s*(.+)$",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )

    display_text = display_match.group(1).strip() if display_match else text
    # Strip any stray TTS: label if display regex missed
    display_text = re.sub(r"\n?\s*TTS\s*:.*$", "", display_text, flags=re.IGNORECASE | re.DOTALL).strip()
    display_text = re.sub(r"^\s*DISPLAY\s*:\s*", "", display_text, flags=re.IGNORECASE).strip()

    if is_english:
        # In English mode, keep English clean for both display and TTS
        clean_en = display_text
        if has_urdu_script(clean_en) and tts_match and not has_urdu_script(tts_match.group(1)):
            clean_en = tts_match.group(1).strip()
        return clean_en, clean_en

    if tts_match and has_urdu_script(tts_match.group(1)):
        tts_text = tts_match.group(1).strip()
    else:
        tts_text = roman_urdu_to_urdu_script(display_text)

    # If the model accidentally put Urdu script in DISPLAY, keep display clean
    if has_urdu_script(display_text) and not re.search(r"[A-Za-z]{3,}", display_text):
        display_text = urdu_script_to_roman_fallback(display_text)
    elif has_urdu_script(display_text):
        display_text = re.sub(r"\s*روپے", " rupees", display_text)
        display_text = _URDU_CHAR_RE.sub("", display_text)
        display_text = re.sub(r"\s+", " ", display_text).strip()

    return display_text, tts_text
