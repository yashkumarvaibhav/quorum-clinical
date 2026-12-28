"""Local screening only. Suspicious text must not enter a provider request."""

import re
import unicodedata

from .catalog import entries
from .evidence import NAMES, REVIEWED
from .language import MENTION, UNRESOLVED_CLINICAL, WORDS, unknown
from .phrases import INTRODUCTION, render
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


PRODUCTS = {row["term"] for row in REVIEWED if row["kind"] == "product"}
GROUP = re.compile(
    r"women|men|ladies|people|patients|adults|children|individuals|everyone|anyone|anybody|everybody|those|males?|females?|diabetics|smokers|persons|participants|kids|all|both|many|others|older|younger|any|our|the|each|other|more|fewer|these|such|total|only",
    re.IGNORECASE,
)
ANSWERS = r"yes|no|latest|first|before|after|never|twice|above|below|anytime|percent"
TAILS = (
    ANSWERS
    + r"|please|count|thanks|either|over|older|more|under|higher|younger|less|lower|later|earlier|equal|last|fewer"
)
INTRO = (
    ANSWERS
    + r"|count|number|how|which|whose|who|show|among|find|for|did|what|does|have|give|any|without|with|sick|diagnosed|aged|were|are|also"
)
MODIFIERS = r"how|what|which|under|over|with|without|any|both|one|two|three|every|each|male|female|aged|older|younger|our|this|that|their|such|a|an|the|either|high|low|known|current|first|latest|recent|treatment|medication|blood|heart|type|daily|diagnosed|more|less|above|below|taller|heavier|only|total|taking|using"
ENDINGS = (
    TAILS
    + r"|dx|diagnos[ie]s|prescriptions?|treatment|measured|recorded|checked|once|records|times|readings|tests?|results?|medications?|levels?|status|measurements?|use|users|together|diagnosed|currently|prescribed|given|cases|history|daily|group|cohort|onset|only|too|now|today|documented|start|date|drugs?|occurrences|episodes|doses|days"
)


# Dictionary words also occur as places. Only accept a location-like
# preposition when it introduces a reviewed group, time or comparison.
LOCATION = re.compile(
    r"\b(?:(?<!in this )city|county|town|resident|residents|near|located|living|based)\b|"
    r"\b(?:in|from|at|around)\s+(?:(?:the|our|this|their) )?+"
    r"(?!(?:city|some point|twenties|thirties|forties|fifties|sixties|seventies|eighties|nineties|least|most|or|age[d]?|first|last|earliest|latest|any|same|start|time|"
    r"diagnosis|prescription|baseline|onset|between|past|under|over|all|both|"
    r"sample|cohort|group|study|data(?:set|base)?|records|chart|history|"
    r"naïve|naive|patients|participants|people|individuals|adults|children|men|women|"
    r"males?|females?|diabetics|asthmatics|smokers|whom|those|one|two|three|four|five|six|seven|eight|nine|ten)\b)"
    r"[a-z]+\b",
    re.IGNORECASE,
)
# These brand labels are also given names. Keep them in the manual
# catalog. Spelling or capitalization cannot establish the user's intent.
AMBIGUOUS_PRODUCT = re.compile(
    r"\b(?:camila|mirena|kyleena|errin|yaz|levora|liletta|natazia|jolivette|trinessa)\b",
    re.IGNORECASE,
)


def isolated_person(line):
    # Require a population or applicable clinical noun in a subject,
    # salutation or aside. An ordinary dictionary word is not enough.
    def suspicious(word, allowed):
        word = word.lower()
        concept = MENTION.fullmatch(word)
        if not concept and word not in WORDS:
            return False  # unknown-word handling will keep it local
        return not (
            GROUP.fullmatch(word)
            or (concept and NAMES.get(word) not in PRODUCTS)
            or re.fullmatch(allowed, word)
        )

    if re.fullmatch(r"[a-z]+[.?!]*", line, re.IGNORECASE):
        return suspicious(line.rstrip(".?!"), ANSWERS)
    # Test every clause, including punctuation and introductions. Clinical
    # phrases such as "high blood pressure" must be matched as a whole.
    line = re.sub(
        r"\b(?:please|thanks|only|pls|plz|thx)\b[.!? ]*$", "", line, flags=re.IGNORECASE
    ).strip()
    for match in re.finditer(
        r"(?:^|[.?!;,]\s*)(?:count |how many |number of )?([a-z]+)(?=\s+(?:with|has|takes|had|got|took|uses|is|on|was prescribed|was diagnosed|has been|and others|patients?|above|below|over|under)\b|:)",
        line,
        re.IGNORECASE,
    ):
        # Require the complete population phrase on both original and
        # rendered text. "Unique has ..." remains a person-like subject.
        if re.match(
            r"(?:unique|distinct|different) (?:patients|people|individuals)\b",
            line[match.start(1) :],
            re.IGNORECASE,
        ):
            continue
        if match[1].lower() in {"pt", "pts"} and re.match(
            r" (?:with|on|who|taking|aged|under|over)\b",
            line[match.end(1) :],
            re.IGNORECASE,
        ):
            continue
        # A clinical alias can double as a person's name. It cannot
        # be the individual taking a drug or receiving a diagnosis.
        if MENTION.fullmatch(match[1]) and re.match(
            r" (?:has|takes|took|uses|was prescribed|was diagnosed|has been)\b",
            line[match.end(1) :],
            re.IGNORECASE,
        ):
            return True
        if suspicious(match[1], INTRO):
            return True
    # A single token inserted between two criteria can be a name even
    # if it is a function word in another language. Check the role on
    # both sides and include asides separated by chat punctuation.
    for slot in re.finditer(
        r"(?:^|[,;:!?+&]|(?<!\w)/(?!min\b)| - |\b(?:with|and|or|people|patients?) )\s*([a-z]+)"
        r"(?=\s+(?:and|or|on|has|have|who|with|too|also|prescribed|takes|uses|was)\b|\s*[:-])",
        line,
        re.IGNORECASE,
    ):
        if suspicious(
            slot[1],
            INTRO
            + "|"
            + ENDINGS
            + "|one|two|three|four|five|six|seven|eight|nine|ten|both|also|then|not|never|ever|just|started|treated|put|died",
        ):
            return True
    for aside in re.finditer(r"\(\s*([a-z]+)\s*\)", line, re.IGNORECASE):
        if suspicious(aside[1], ANSWERS):
            return True
    for slot in re.finditer(
        r"\b(?:for|about|like|besides|including|except(?: for)?|excluding|ask)\s+([a-z]+)\b",
        line,
        re.IGNORECASE,
    ):
        clinical = MENTION.match(line, slot.start(1))
        if clinical and clinical.end() > slot.end(1):
            continue
        if re.match(
            r"\s+(?:with|has|had|takes|taking|on|is|only|who|and)\b",
            line[slot.end() :],
            re.IGNORECASE,
        ) and suspicious(slot[1], ANSWERS):
            return True
        if suspicious(slot[1], MODIFIERS):
            return True
    tail = re.search(
        r"(?:[,;:!?+&-]|(?<!\w)/(?!min\b)|(?<!\d)\.|\b(?:for|about|like|besides|including|except(?: for)?|excluding|ask|please|thanks|pls|thx|in|and|or|with|on(?! (?:record|file)\b))\s+)\s*([a-z]+)[.?!]*$",
        line,
        re.IGNORECASE,
    )
    if (
        tail
        and not UNRESOLVED_CLINICAL.fullmatch(tail[1])
        and suspicious(tail[1], TAILS)
    ):
        return True
    final = re.search(r"\s+([a-z]+)[.?!]*$", line, re.IGNORECASE)
    endings = ENDINGS
    if re.search(
        r"\b(?:kitn[aei]|ko|hai|ne|mein|kya|ka|ke|ki|aur|wali|wale|liya|hui|tha|se|logon)\b",
        line[: final.start()] if final else line,
        re.IGNORECASE,
    ):
        endings += "|hai|hain|liya|li|le|the|tha"
    if final and suspicious(final[1], endings):
        return any(m.end() == final.start() for m in MENTION.finditer(line))
    return False


def risk(text, *, reply=False):
    # Match personal details on a folded copy only. Keep accented excerpts intact.
    if not text or len(text) > 500:
        return "screen"
    if reply and UNIT.fullmatch(text) and text not in WORDS:
        return None
    # The same reviewed substitutions apply to the title-case check
    # and to outbound tokens. Keep all personal markers in the original.
    original = re.sub(
        r"\bamerican house dust mite\b", "mite", text, flags=re.IGNORECASE
    )

    original = re.sub(
        r"^# (?=(?:of )?(?:pts|patients)\b)", "number ", original, flags=re.IGNORECASE
    )

    original = INTRODUCTION.sub("Please ", original)
    if AMBIGUOUS_PRODUCT.search(original) or LOCATION.search(original):
        return "name"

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
    if LOCATION.search(text) or AMBIGUOUS_PRODUCT.search(text):
        return "name"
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
    # Reject person-like grammar even for lowercase dictionary words.
    # Compare before alias substitution as well (a name can be a clinical alias).
    for line in (original, text):
        if re.search(
            r"\b(?:mark|rose|bill|grace|hope|jack|lee|summer|taylor|chris|grant(?! application\b)|will|may|joy|pat|faith|dawn|frank|june|chase|ivy|pearl|dean|brook|cliff|ray|sky|clay|page|reed)\b",
            line,
            re.IGNORECASE,
        ):
            return "name"
        if isolated_person(line):
            return "name"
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
        r"\b(?:(?:except|excluding) (?!for |patients |men\b|women\b|males?\b|females?\b|ladies\b)|(?:patient|person|individual|like)\s+)(?!with\b|who\b|whose\b|has\b|had\b|on\b|taking\b|aged?\b|under\b|over\b|count\b)[a-z]+\b",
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
