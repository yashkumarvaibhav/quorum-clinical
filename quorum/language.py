"""Closed outbound vocabulary. No open-ended strings, unknown tokens or repair history."""

import re
from difflib import get_close_matches

from .evidence import MENTION, NAMES, REVIEWED
from .quantities import UNIT

# Function words, ordinary count vocabulary and explicit qualifiers. A clinical
# name is authorized as a whole phrase, never as its individual component words.
VOCABULARY = """
how naïve ferritin arthritis aktuel aktuell actualmente atualmente actuellement abhi you what
which manner beta blocker antibiotics rescue inhaler among anyone everyone anybody everybody
roughly out across of the count counts counting tally give show find number total patients
patient people person individuals subjects folks population group cohort sample study in this
our we do know please could would can tell me just any idea there are is who with without
whose have had has did were was an a for by and or but either both also all each one on to
from than that these those their they them it as well only ever at when during earlier later
since prior following followed after before same then subsequently post within day days week
weeks month months year years fortnight time times once twice thrice two three four five six
seven eight nine ten first last most recent latest newest final starting start started initial
initially use used users using take takes taking took taken given prescribed received got get
treated prescription prescriptions medicine medicines medication medications drug drugs dose
doses record records recorded result results reading readings test tests measured measurements
measurement checked file history diagnosis diagnoses diagnosed condition conditions other lab
labs treatment daily smoking smokers smoker status above below over under equal equals less
more least exactly reached exceeded higher lower greater heavier weighed weighing taller
shorter tall stand weight height high low elevated abnormal dangerously very limit cutoff
level levels old age ages aged older younger turned turning already adults adult men women
males females male female boys girls no not never none neither nor free excluding exclude
absence include including except still currently right now current active together
simultaneously concurrently overlapping while every always consistently consecutive different
distinct separate visits visit ongoing common many often frequency frequently does yes
relation between range drop change decreased increased down up single new onset another again
repeated multiple per maximum minimum effective past today present normal whom where average
mean share percentage died live city stopped overall date dates second interval directly us
what's aren't didn't don't isn't hasn't haven't about regardless through subsequent until
beforehand afterwards been alongside otherwise having check ingest required value values
threshold units majority previously case reports entire detail cuántos cuántas cuantos cuantas
pacientes personas hombres mujeres tienen tuvieron tomaron toman han tomado con sin y o de la
el los las que fueron después antes más menos mayor menor años reciben recibieron diagnóstico
diagnosticados varones usaron combien personnes femmes hommes ont pris prennent des un une l d
le les et ou sans avec avant après plus moins ans eu reçu sont ayant sous wie viele männer
frauen patienten menschen haben hatten nehmen nahmen und oder mit ohne vor nach mehr als älter
jünger jahren bei der ersten einnahme wurden quantos quantas homens mulheres pessoas têm tem
tiveram tomaram tomam receberam com sem e da depois mais anos foram kitne kitni log logon ko
ne hai hain tha thi li liya lete leti rahe mein se aur ya mahila mahilaon purush purushon
aadmi mahilayein logo jinhe mila mili baad pehle ke ki ka saal zyada kam par dawa alone
possible interested looking size saw being occurred suffered seen back came showing few
identical same-day if point apart fewer much starts long compare reported stood around
actually versus raised receiving family suspected remission nombre atteintes déjà homme femme
leur première prise traitement depuis est chez pour étaient été dans mujer hombre hay tenido
medicación vez alguna al del por número tenían son tras primera anzahl personen war
verschrieben ein einer ab dem im von hat unter über schon jemals gegen leiden já usam está
estão fizeram alguma não medicamento jinko hua thii gaya kabhi bhi jinhen aadmiyon auraton
aurat dawai di pahle bina kitna kya wale liye
"""
WORDS = frozenset(VOCABULARY.split())


# Bare short numbers can be local identifiers. Require a quantitative role,
# even in follow-ups. This runs independently of the provider.
BEFORE_NUMBER = re.compile(
    r"(?:[<>=]|\b(?:above|below|under|over|than|exceeded|least|most|exactly|equals?|equal to|within|age|aged|turned|turning|between|über|unter|als|mehr als|menos de|más de|plus de|moins de))\s*$",
    re.IGNORECASE,
)
AFTER_NUMBER = re.compile(
    r"\s*(?:\+|(?:or (?:older|younger|more|less|over|under|higher|lower)|days?|weeks?|years?|months?|times?|tests?|prescriptions?|results?|readings?|occasions?|ans|años|anos|saal|jahre)\b)",
    re.IGNORECASE,
)


def quantitative(text, start, end):
    before, after = text[:start], text[end:]
    return bool(
        BEFORE_NUMBER.search(before)
        or re.search(r"\b(?:age[d]? |between )?\d{1,3} to $", before, re.IGNORECASE)
        or AFTER_NUMBER.match(after)
        or UNIT.match(after.lstrip())
    )


TOKEN = re.compile(
    r"\d{1,4}(?:\.\d{1,4})?(?!\w)|[^\W\d_]+(?:'(?:s|t))?\b|[¿¡?!,.;:()<>%=+/'-]",
    re.UNICODE,
)


def tokens(text):
    i = 0
    while i < len(text):
        if text[i] == " ":
            yield " ", True
            i += 1
            continue
        m = MENTION.match(text, i)
        if m:
            yield m[0], True
            i = m.end()
            continue
        if not text[:i].strip() or text[:i].rstrip()[-1:].isdigit():
            m = UNIT.match(text, i)
            if m:
                yield m[0], True
                i = m.end()
                continue
        m = TOKEN.match(text, i)
        if not m:
            yield text[i:], False
            return
        token = m[0]
        yield (
            token,
            token.lower() in WORDS
            or (token[0].isdigit() and quantitative(text, i, m.end()))
            or not token[0].isalnum(),
        )
        i = m.end()


def unknown(text):
    return [word for word, ok in tokens(text) if not ok]


def suggestion(text):
    missing = unknown(text)
    if len(missing) != 1 or not missing[0].isalpha():
        return None
    name = get_close_matches(missing[0].lower(), NAMES, n=1, cutoff=0.74)
    if name:
        term = NAMES[name[0]]
        label = next(
            (r["name"].lower() for r in REVIEWED if r["term"] == term), name[0]
        )
        return label, re.sub(
            r"\b" + re.escape(missing[0]) + r"\b", lambda _: label, text, count=1
        )


def outbound(question):
    lines = []
    for line in question.split("\n"):
        parts = []
        for word, ok in tokens(line):
            if not ok:
                raise ValueError("unrecognized wording")
            parts.append(word)
        lines.append("".join(parts))
    return "\n".join(lines)


def shortlist(question):
    terms = {NAMES[m[0].lower()] for m in MENTION.finditer(question)}
    return "\n".join(
        dict.fromkeys(
            r["kind"] + ": " + r["name"] for r in REVIEWED if r["term"] in terms
        )
    )
