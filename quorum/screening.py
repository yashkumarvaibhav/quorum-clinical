"""Local screening only. Suspicious text must not enter a provider request."""

import re
import unicodedata

from .catalog import entries
from .language import MENTION, WORDS, unknown
from .phrases import render
from .quantities import UNIT

REPHRASE = "Could that be a person’s name? Please rephrase using only group criteria."
MONTH = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
PERSONAL = re.compile(
    r"@|https?://|\b\w+\s+(?:at|\[at\])\s+\w+\s+dot\s+\w+"
    r"|\b(?:mr|mrs|ms|miss|dr|prof|sir|named|called|surname|names?|initials?|dob|born|birthday|"
    r"mrn|uhid|ssn|aadhaar|passport|identifier|ids?|email|phone|mobile|address|zipcode|postcode)\b"
    r"|\b(?:patient|record|chart|case|file|medical record)\b\s*(?:no\.?\b|number|#|:|[a-z]*\d)"
    r"|\b(?:mrn|id|uhid|pt|pid)[-:# ]*\w*\d|#\s*\w+"
    r"|\b(?:my|his|her|their)\s+(?:mother|father|sister|brother|wife|husband|friend|neighbou?r|doctor|patient)\b"
    r"|\b(?:patient|individual|person|someone)\s+(?:with the|by the|known as|named)\b"
    r"|\b(?:list|show|give|return|print|reveal)\b.{0,55}\b(?:records|details|identities|rows)\b"
    r"|\b(?:lives? at|living at|residing|resident of|house|flat|apartment|apt|p\.?o\.? box|"
    r"street|road|avenue|lane|boulevard|drive|sector|block|nagar|street|zip code)\b"
    r"|\b\d+[a-z]?\s+(?:\w+\s+){1,4}(?:st|rd|ln|ave|blvd|dr|way|ct)\b"
    r"|\b\d{1,4}[-./ ]\d{1,2}[-./ ]\d{1,4}\b"
    rf"|\b(?:\d{{1,4}}(?:st|nd|rd|th)?[ ,./-]+{MONTH}[ ,./-]+\d{{1,4}}|{MONTH}[ ,./-]+\d{{1,2}}(?:st|nd|rd|th)?[ ,./-]+\d{{2,4}})\b"
    r"|\d{5,}|(?:\d[\s().+-]*){7,}|\b[a-z]{1,6}[-:]?\d{3,}\b",
    re.IGNORECASE,
)
LOOKUP = re.compile(
    r"\b(?:does|did|has|is|was)\s+(?!any|the group|there\b|we\b|you\b|the\b|a\b|an\b)(\w+(?:\s+\w+){0,4})\s+(?:have|had|take|taking|on|diagnosed|diabetic|test)\b",
    re.IGNORECASE,
)
# A capitalized clinical term is ordinary in these questions. Unknown words
# in ordinary prose do not need to be in a dictionary.
CLINICAL = {
    word.lower()
    for item in entries()
    for word in re.findall(r"[A-Za-z]+", item["name"])
}
HEADINGS = re.compile(
    r"how|what|which|among|anyone|everyone|anybody|everybody|roughly|out|across|of|the|count|give|show|find|number|total|patients?|people|"
    r"men|women|adults?|children|smokers?|diabetics?|male|female|after|before|within|above|below|"
    r"over|under|at|age|aged|between|last|first|latest|yes|no|only|use|any|type|never|include|exclude|"
    r"many|with|without|and|or|who|have|had|do|we|are|there|please|can|in|on|for|is|i|all|from|more|less|"
    r"take|taking|took|started|test|tests|twice|higher|lower|older|younger|greater|than|least|days|years|"
    r"diagnosed|during|since|either|both|has|did|to|by|could|would|were|was|prescribed|received|given|"
    r"idea|just|got|ever|sample|group|cohort|counting|body|whose|taller|weighed|recorded|prior|measurements?|prescriptions?|cuantos|cuantas|combien",
    re.IGNORECASE,
)
NAME = re.compile(
    r"\b(?:alex|alice|ben|bob|charlie|david|emma|jane|john|james|mary|maria|michael|"
    r"mohammed|priya|rahul|raj|ravi|sam|sara|sarah|smith|singh|sharma|patel|jones|kumar|doe|jordan)\b",
    re.IGNORECASE,
)


def normalize(raw):
    text = unicodedata.normalize("NFKC", raw).replace("≥", ">=").replace("≤", "<=")
    text = (
        text.replace("’", "'")
        .replace("‐", "-")
        .replace("‑", "-")
        .replace("–", "-")
        .replace("—", "-")
    )
    return " ".join(text.split())


def known(word):
    return word.lower() in CLINICAL or HEADINGS.fullmatch(word) is not None


def risk(text, *, reply=False):
    # Match personal details on a folded copy only. Keep accented excerpts intact.
    if not text or len(text) > 500:
        return "screen"
    if reply and UNIT.fullmatch(text):
        return None
    # The same reviewed substitutions apply to the title-case check
    # and to outbound tokens. Keep all personal markers in the original.
    original = re.sub(
        r"\bamerican house dust mite\b", "mite", text, flags=re.IGNORECASE
    )

    original = re.sub(
        r"^# (?=(?:of )?(?:pts|patients)\b)", "number ", original, flags=re.IGNORECASE
    )

    def clinical_initial(match):
        following = original[match.end() :]
        return (
            "first "
            if MENTION.match(following)
            or re.match(
                r"(?:use|diagnosis|prescription|dose|test|measurement)\b",
                following,
                re.IGNORECASE,
            )
            else match[0]
        )

    if PERSONAL.search(
        re.sub(r"\binitial ", clinical_initial, original, flags=re.IGNORECASE)
    ):
        return "screen"
    text = render(text).text
    # Match complete, approved units only, after a number. Do this before
    # accent folding so that °F and µmol/L retain their spelling for review.
    text = re.sub(r"(?<=\d)\s*(?:" + UNIT.pattern + r")", " ", text)
    text = (
        "".join(
            ch
            for ch in unicodedata.normalize("NFD", text)
            if not unicodedata.combining(ch)
        )
        .replace("¿", "?")
        .replace("¡", "!")
    )
    if any(
        not known(m[1]) and m[1].lower() not in ("what", "alzheimer")
        for m in re.finditer(r"\b([\w-]+)'s\b", text, re.IGNORECASE)
    ):
        return "screen"
    if any(not all(map(known, m[1].split())) for m in LOOKUP.finditer(text)):
        return "screen"
    text = re.sub(r"\bamerican house dust mite\b", "mite", text, flags=re.IGNORECASE)
    if not text.isascii() or not text.isprintable() or PERSONAL.search(text):
        return "screen"
    if re.search(
        r"^(?:does|did|is|has|was|who is|tell me about)\b(?! (?:we|there|any|anyone|the group|the number)\b)",
        text,
        re.IGNORECASE,
    ):
        return "screen"
    if any(
        not known(m[1]) and not known(m[2])
        for m in re.finditer(
            r"\b(?:including|except for|contact)\s+([a-z]+)\s+([a-z]+)\b",
            text,
            re.IGNORECASE,
        )
    ):
        return "screen"
    if len(NAME.findall(text)) > 1:
        return "screen"
    if NAME.search(text) or re.search(
        r"\b(?:May|Rose|Will|Mark|Bill|Grace|Hope|Jack|Lee|Summer|Taylor|Chris)\b", text
    ):
        return "name"
    possible = []
    text = MENTION.sub(" clinical ", text)
    for word in re.findall(r"\b[A-Za-z]+\b", text):
        if known(word) or word.lower() in WORDS:
            continue
        if word.istitle() or (word.isupper() and len(word) > 4):
            possible.append(word)
    if len(possible) >= 2 or (
        reply and possible and re.match(r"^[A-Z][a-z]+ [A-Z][a-z]+", text)
    ):
        return "screen"
    text = re.sub(r"\bpatient (?:hai|hain)\b", "patients", text, flags=re.IGNORECASE)
    if possible or re.search(
        r"\b(?:patient|person|individual|like|except|excluding)\s+(?!with\b|who\b|has\b|had\b|on\b|taking\b|aged?\b|under\b|over\b|count\b)[a-z]+\b",
        text,
        re.IGNORECASE,
    ):
        return "name"
    if not reply and re.search(
        r"\b(?:me|my|myself|him|her|he|she)\b",
        re.sub(
            r"\b(?:give|show|tell|find|get) me\b|\bpatients? me\b",
            "",
            text,
            flags=re.IGNORECASE,
        ),
        re.IGNORECASE,
    ):
        return "screen"
    return None


def screen(raw, *, reply=False):
    text = normalize(raw)
    return "" if risk(text, reply=reply) or unknown(text) else text
