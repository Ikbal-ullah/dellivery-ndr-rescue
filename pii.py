"""The privacy marker: hides personal details before any text goes to the AI.

It also reads the address out of a message, because the AI is never allowed to see one.
"""

import re

PIN_LABEL = r"(?:pin\s*code|pincode|pin|पिन\s*कोड|पिनकोड|पिन|பின்\s*கோடு|பின்கோடு|பின்)"
LABELLED_PIN = re.compile(PIN_LABEL + r"\s*(?:is|hai|no\.?|number|है|:|-)?\s*(\d[\d ]{2,8}\d)", re.I)
BARE_PIN = re.compile(r"(?<![\d+])(\d{3} ?\d{3}|\d{5}|\d{7})(?!\d)")
PHONE = re.compile(r"(?:\+?91[\s-]*|\b0)?\b[6-9]\d{4}[\s-]?\d{5}\b")
EMAIL = re.compile(r"\S+@\S+")

# Words and shapes that mean "this piece is part of an address".
ADDRESS_WORD = (
    r"(?:\b(?:flat|house|plot|h\.?\s?no|door|shop|room|floor|block|tower|wing|sector|phase|lane|gali|"
    r"road|rd|street|st|marg|cross|nagar|colony|vihar|enclave|extension|layout|apartments?|"
    r"apts?|society|residency|heights|villa|building|bldg|chowk|bazaar|mohalla|puram|makaan|makan|"
    r"village|chs|hills|salai)\b"
    r"|फ्लैट|मकान|प्लॉट|गली|सड़क|रोड|नगर|कॉलोनी|सेक्टर|मोहल्ला|अपार्टमेंट"
    r"|வீடு எண்|தெரு|நகர்|சாலை|பிளாட்|குடியிருப்பு|கதவு எண்)"
)
ADDRESS_SHAPE = (
    r"\b\d{1,2}(?:st|nd|rd|th) main\b|\bc/o\b|(?<!\w)#\s?\d+"
    r"|\b[a-z]{1,2}[-/]?\d{1,4}\b|\b\d{1,4}[-/]?[a-z]\b"  # B-17, 302A
    r"|\b(?!(?:[0-2]?\d|3[01])/(?:0?\d|1[0-2])\b)\d{1,4}/\d{1,4}\b"  # 45/210, but not 28/12
)
ADDRESS_PIECE = re.compile(f"{ADDRESS_WORD}|{ADDRESS_SHAPE}", re.I)
# "flat no 302" or "3rd floor" inside an ordinary sentence. The word "shop" alone is not private.
HOUSE_NUMBER = re.compile(
    rf"{ADDRESS_WORD}\s*(?:no\.?|number|नंबर|எண்)?\s*\d[\w/-]*|\b\d+(?:st|nd|rd|th)?\s+{ADDRESS_WORD}|{ADDRESS_SHAPE}",
    re.I)
# Without a number, a piece with one of these is a sentence: "my wife bought it from a shop".
SENTENCE = re.compile(
    r"\b(?:i|we|my|me|you|your|he|she|they|was|were|am|not|don'?t|didn'?t|have|had|from|because|need|want|"
    r"bought|nobody|nahi|nahin|tha|thi|hoon|raha|rahi|liya|maine|mujhe|hum)\b|नहीं|मैं|था|थी|இல்லை|நான்", re.I)
# These alone, with no number, say nothing about where someone lives: "can I pay at the door?"
EVERYDAY = re.compile(r"\b(?:door|shop|house|room|floor|building|bldg|flat|plot)\b", re.I)
LANDMARK = re.compile(
    r"\b(?:near(?:\s+to|\s+by)?|opp(?:osite)?\.?|behind|beside|next to|landmark(?:\s+is|\s*:)?)\s+(?P<a>[^,।]+)"
    r"|(?P<b>[^,।]+?)\s+(?:ke\s+(?:paas|pass|pas|saamne|samne|peeche|bagal mein)|के\s+(?:पास|सामने|पीछे)"
    r"|அருகில்|பக்கத்தில்|எதிரில்)",
    re.I,
)
# Openers that come before the address itself, such as "It is" or "Full address:".
LEAD_IN = re.compile(
    r"^(?:(?:my|the|new|full|correct|complete|sahi|naya|mera|नया|सही|मेरा|என்|புதிய|சரியான)\s+)*"
    r"(?:(?:address|adress|pata|पता|முகவரி)\s*(?:is|hai|है|:|-)?|it is|it's|its|(?:correct |sahi )?one is|"
    r"(?:i live|i stay|i am|i'm) (?:at|in)|"
    r"no,?|nahi,?|नहीं,?|இல்லை,?|and|aur|और)\s+",
    re.I,
)
ORDINARY = re.compile(
    r"\b(?:deliver|come|tomorrow|today|please|bhej|aana|aao|kal|parso|morning|evening|afternoon|"
    r"shaam|subah|dopahar|call|phone|mobile|missing|wrong|galat|after|\d+ ?(?:am|pm|baje))\b|कल|परसों|शाम|सुबह|दोपहर|गलत|நாளை|மாலை|காலை|தவறு",
    re.I,
)


PIN_WAS_HERE = "\0"  # marks where the pincode stood: the words around it are the address


def find_pincode(text):
    """The digits the customer gave as a pincode, right or wrong: "560038", "41102", or None."""
    text = PHONE.sub(" ", text)
    found = LABELLED_PIN.search(text) or BARE_PIN.search(text)
    return found.group(1).replace(" ", "") if found else None


def _tidy_house_no(text):
    """ "H.No 8-2" would be cut at the full stop, so write it as "H No 8-2"."""
    return re.sub(r"\bh\.?\s?no\b\.?", "H No", text, flags=re.I)


def _before_ordinary(landmark):
    """ "City Mall please come tomorrow" is only "City Mall"."""
    ordinary = ORDINARY.search(landmark)
    return (landmark[:ordinary.start()] if ordinary and ordinary.start() else landmark).strip(" -")


def read_address(text):
    """Pick the address pieces out of a message. Only the pieces that are there."""
    found = {}
    pincode = find_pincode(text)
    if pincode:
        found["pincode"] = pincode
    text = _tidy_house_no(PHONE.sub(" ", text))
    text = BARE_PIN.sub(f",{PIN_WAS_HERE},", LABELLED_PIN.sub(f",{PIN_WAS_HERE},", text))
    line1 = []
    for sentence in re.split(r"[.।:;!\n]+", text):
        with_pincode = PIN_WAS_HERE in sentence
        for piece in sentence.replace(PIN_WAS_HERE, "").split(","):
            piece = piece.strip(" -")
            landmark = LANDMARK.search(piece)
            if landmark:
                found["landmark"] = _before_ordinary(landmark["a"] or landmark["b"])
                piece = piece[:landmark.start()].strip(" -")  # "Flat 9 Lake Road near the temple"
            while LEAD_IN.match(piece + " "):
                piece = LEAD_IN.sub("", piece + " ").strip()
            looks_right = ADDRESS_PIECE.search(piece) or (with_pincode and re.search(r"\d", piece))
            if not re.search(r"\d", piece):
                looks_right = ADDRESS_PIECE.search(EVERYDAY.sub("", piece)) and not SENTENCE.search(piece)
            if looks_right and not ORDINARY.search(piece):
                line1.append(piece)
            elif line1 and piece and len(piece.split()) <= 3 and not ORDINARY.search(piece):
                line1.append(piece)  # "Flat 302, Shanti, Sector 21": the middle belongs too
    if line1:
        found["line1"] = ", ".join(line1)
    return found


def mask(text, customer=None):
    """The same message with every personal detail replaced by a tag."""
    address = read_address(text)
    text = _tidy_house_no(text)
    text = EMAIL.sub("[EMAIL]", PHONE.sub("[PHONE]", text))
    text = BARE_PIN.sub("[PINCODE]", LABELLED_PIN.sub("[PINCODE]", text))
    if "landmark" in address:
        text = text.replace(address["landmark"], "[LANDMARK]")
    for piece in address.get("line1", "").split(", "):
        if piece:
            text = text.replace(piece, "[ADDRESS]")
    text = HOUSE_NUMBER.sub("[ADDRESS]", text)
    for name in (customer or {}).get("name", "").split():
        text = re.sub(rf"\b{re.escape(name)}\b", "[NAME]", text, flags=re.I)
    return re.sub(r"\d{4,}", "[NUMBER]", text)
