"""Local search only. An index hit never permits text to leave the server."""

import re
from collections import defaultdict
from functools import cache
from itertools import product
from math import log
from pathlib import Path

from .catalog import ALTERNATIVES, BRANDS, DRUGS, LABS, SPELLINGS, SPOKEN, UNITS
from .evidence import BY_ID, MENTION, NAMES
from .phrases import render
from .quantities import UNIT
from .screening import NAME, PERSONAL, normalize, noun_slots, personal_role, screen

# No string from the search index is used in a proposed question. Only
# catalog labels, closed grammatical choices and verified quantities are used.
CONTEXT = """
victims victim survivor survivors develops developed suffered presenting classified
pathology note noted per script scripts it went go gets going documented charts fit cover deal examined
a administered after all already also among an and any anyone anyones appears are as
associated at attributable available be been before being both but by can carrying case
cases caused chart charted charting charts check checked checking checks coded collected
come comes confirmed containing could count counted data database dataset described
diagnosed diagnoses diagnosis did different dispensed distinct do docs documentation
documented done drug drugs due each entries entry ever everybody everyone evidence
female females file finding findings first flagged folks following for found from gave
generic get gets getting give given got gotten guys had happen happened has have having
history how identified in include included includes including indicate indicated
indicates indicating individual individuals info initial intake into involving is known
lab labeled labelled laboratory labs ladies later level levels linked list listed male
males many marked me measured measurement measurements medicated medication medications
medicine meds men need needed noted number occurrence of on once ones or our
participants patient patients people performed person persons please plus population
prescribed prescription prescriptions presence presented prior product products pts
reading readings received receiving record recorded records regimen registered related
report reported reports respondent result results rx said sample samples saw saying says
see seems seen services show showed showing shown shows someone specimen specimens
spelled stats study subjects suffer suffered suffering suffers take taken takes taking
tally tell test tested testing tests that the their then there thereof these they those
to together told took total treated tried undergoing underwent unique us use used user
users using value values via was we were what whats where who whoever whom whose with
women wondering would written you
"""
FILLER = set(CONTEXT.split())
# Inflection, not edit distance. This normalization is only for retrieval.
INFLECT = {
    "antigen": "ag",
    "antigens": "ag",
    "antibody": "ab",
    "antibodies": "ab",
    "immunostaining": "stain",
    "immunostain": "stain",
    "staining": "stain",
    "immunohistochemistry": "stain",
    "ihc": "stain",
    "carcinoma": "cancer",
    "tumour": "tumor",
    "malignancy": "cancer",
    "fetus": "fetal",
    "foetus": "fetal",
    "foetal": "fetal",
    "metastases": "metastasis",
    "micrometastases": "micrometastasis",
    "suspicion": "suspected",
    "suspect": "suspected",
    "oddly": "abnormal",
    "walking": "gait",
    "walk": "gait",
    "walks": "gait",
    "walked": "gait",
    "smoke": "smoking",
    "smoked": "smoking",
    "smokes": "smoking",
    "cigarette": "tobacco",
    "cigarettes": "tobacco",
    "broke": "fracture",
    "break": "fracture",
    "broken": "fracture",
    "fractured": "fracture",
    "breaks": "fracture",
    "fractures": "fracture",
    "tore": "tear",
    "torn": "tear",
    "ripped": "tear",
    "tears": "tear",
    "injured": "injury",
    "injuries": "injury",
    "alcoholics": "alcoholism",
    "alcoholic": "alcoholism",
    "sprained": "sprain",
    "overdosed": "overdose",
    "overdosing": "overdose",
    "overdoses": "overdose",
    "pills": "tablet",
    "pill": "tablet",
    "tabs": "tablet",
    "tab": "tablet",
    "injected": "injection",
    "jab": "injection",
    "shots": "shot",
    "shot": "injection",
    "sprains": "sprain",
    "ruptured": "rupture",
    "bleeding": "bleed",
    "bleeds": "bleed",
    "cancers": "cancer",
    "tumours": "tumor",
    "combo": "combination",
    "combined": "combination",
    "accidental": "accident",
    "swollen": "swelling",
    "swelled": "swelling",
}
TOKEN = re.compile(r"[a-z]+[0-9]*|[0-9]+(?:\.\d+)?")


def features(text):
    text = re.sub(r"\btype ii\b", "type 2", text.lower())
    text = re.sub(r"\bnon[- ]proliferative\b", "nonproliferative", text)
    for word in TOKEN.findall(text):
        if word in FILLER:
            continue
        if word in INFLECT:
            yield INFLECT[word]
        elif (
            len(word) > 4
            and word.endswith("s")
            and not word.endswith(("is", "us", "ss", "es"))
        ):
            yield word[:-1]
        else:
            yield word


@cache
def index():
    """Token postings retain the individual synonym sets and their specificity."""
    docs = defaultdict(set)
    postings = defaultdict(set)
    trusted = defaultdict(set)

    def add(item, text, public=True):
        words = frozenset(features(text))
        if words:
            docs[item].add(words)
            if public:
                trusted[item].update(words)
            for w in words:
                postings[w].add(item)

    for item, row in BY_ID.items():
        if item[0] == "product" and item not in SPOKEN:
            continue
        add(item, row["name"])
        if item[0] == "lab":
            add(item, LABS[item[1]])
        if item[0] in {"lab", "diagnosis"}:
            # Initialisms are only a search hint. Multiple diagnoses can
            # share initials, and a person's initials must never be sent.
            tokens = re.findall("[a-z]+", row["name"].lower())
            letters = "".join(
                w[0]
                for w in tokens
                if w not in {"of", "in", "the", "by", "and", "or", "with"}
            )
            if 2 <= len(letters) <= 5:
                add(item, letters, False)
        if item[0] == "product":
            add(item, DRUGS[item[1]])
            if "+" in DRUGS[item[1]]:
                add(item, "combination " + row["name"])
            add(item, BRANDS.get(item[1], ""))
    for spelling, item in SPELLINGS.items():
        add(item, spelling)
    for spelling, terms in ALTERNATIVES.items():
        for term in terms:
            for item in BY_ID:
                if item[1] == term:
                    add(item, spelling)
    for line in (
        Path(__file__)
        .with_name("search_terms.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    ):
        kind, term, *variants = line.split("|")
        if (kind, term) not in BY_ID:
            raise ValueError("Unknown search target")
        for variant in variants:
            add((kind, term), variant, False)
    # Distinguish a shooting from an injection, and everyday descriptions
    # from narrower diagnoses. These still require explicit selection.
    add(("diagnosis", "262574004"), "gunshot", False)
    add(("diagnosis", "62106007"), "nonblackout concussion", False)
    add(("diagnosis", "124171000119105"), "auraless migraine", False)
    add(("lab", "10230-1"), "ef left ventricle", False)
    add(("lab", "77606-2"), "weight for height", False)
    add(("lab", "777-3"), "platelet count per volume", False)
    add(("lab", "32207-3"), "platelet distribution width analyzer", False)
    add(("lab", "57905-2"), "stool immunology", False)
    add(("diagnosis", "127295002"), "brain injury accident", False)
    weights = {w: log(1 + len(docs) / len(items)) for w, items in postings.items()}
    return docs, postings, trusted, weights


def ranked(text, measurement=False):
    docs, postings, trusted, weights = index()
    words = set(features(text))
    numbers = {w for w in words if w[0].isdigit()}
    known = {w for w in words - numbers if w in postings}
    residual = words - numbers - known
    # A descriptive modifier may be outside the index. A name alone,
    # an unknown conjunct or a number can never supply a match.
    if not known or len(residual) > min(2, len(known)):
        return []
    if residual and any(
        re.search(
            r"\b" + re.escape(w) + r" (?:and|or|has|had|takes|uses|was|who|with|on)\b",
            text,
        )
        or re.search(
            r"\b(?:and|or|except|from|for|like|excluding|with|including|near|in|at) "
            + re.escape(w)
            + r"\s*[.?!]*$",
            text,
        )
        for w in residual
    ):
        return []
    # A lone ingredient cannot specify a strength or formulation.
    ingredient = any(("drug", word) in docs for word in known) and len(words) == 1
    # Preserve distinguishing terms (for example the ingredient, not
    # merely a matching tablet strength). Never use a diagnosis alone as
    # evidence for its treatment.
    specific = {
        w
        for w in known
        if len(postings[w]) <= 8 and any(w in trusted[t] for t in postings[w])
    }
    clinical = any(k in {"lab", "diagnosis"} for w in known for k, _ in postings[w])
    rx = bool(
        re.search(
            r"\b(?:prescribed|medications?|medicines?|meds?|drug|taking|took|pill|tablets?|injections?|shots?|capsules?|rx|mg|pack)\b",
            text,
        )
    )
    possible = set()
    for w in known:
        possible.update(postings.get(w, ()))

    def weight(tokens):
        return sum(weights.get(w, 3) for w in sorted(tokens))

    scores = []
    total = weight(words)
    for item in possible:
        kind = item[0]
        if (
            ingredient
            and kind == "product"
            and not re.search(
                r"\b(?:product|brand|formulation|tablet|injection|pill)\b", text
            )
        ):
            continue
        if (words & {"proliferative", "nonproliferative"}) - trusted[item]:
            continue
        if measurement and kind != "lab":
            continue
        if residual and not known & trusted[item]:
            continue
        if "combination" in words and kind == "product" and "+" not in DRUGS[item[1]]:
            continue
        if not numbers <= trusted[item] or any(
            item not in postings[w] for w in specific
        ):
            continue
        if (
            kind in {"drug", "product"}
            and clinical
            and not rx
            and not (words - numbers) & trusted[item]
        ):
            continue
        best = 0
        for tokens in docs[item]:
            common = words & tokens
            if not common - numbers:
                continue
            matched = weight(common)
            score = 2 * matched / (total + weight(tokens))
            score += 0.1 * weight(words & trusted[item]) / total
            best = max(best, score)
        if best >= 0.42:
            scores.append((best, item))
    if not scores:
        return []
    best = max(score for score, _ in scores)
    return sorted(
        (s for s in scores if s[0] >= 0.68 * best), key=lambda x: (-x[0], x[1])
    )[:6]


PROTECTED = re.compile(
    r"\b(?:partners?|spouses?|wives|husbands?|families|family|parents?|relatives?|address|called|named|living(?! with\b)|located|near|residents?|email|phone|your|my|his|her|mr|ms|mrs|dr|hey|hello|hi|dear|"
    r"never|not|excluding|without|exclude|except|neither|nor|no|negative|positive|"
    r"average|mean|median|percentages?|proportion|died|death|deaths|deathrate|"
    r"between|exactly|last|latest|earliest|times|twice|thrice|once|daily|every|within|during|since|days?|weeks?|years?(?![- ]round)|months?|"
    r"stopped|changed|recent|currently|current|active|regularly|repeated|multiple|consecutive|only|"
    r"young|youngsters?|old|older|younger|children|child|pediatric|paediatric|infants?|adolescents?|teens?|kids?|boys?|girls?|adults?|teenagers?|seniors?|elderly|pregnant women)\b|n't\b|@|#",
    re.IGNORECASE,
)
COMPARISON = re.compile(
    r"(?<!\w)(>=|<=|>|<|above|over|greater than|more than|at least|at most|less than|below|under|higher than|lower than)\s*"
    r"(\d{1,4}(?:\.\d{1,4})?)(?![\d.])",
    re.IGNORECASE,
)
TIME_LINK = re.compile(
    r"\b(?:after|following|before|prior to|(?:and )?(?:then|later))\b"
)
LINK = re.compile(
    r"\b(?:and|plus|or|with|who|whose|that|given|received|got|prescribed|taking|had|have|has|having|diagnosed|on)\b"
)

SUBJECT = {"M": "men", "F": "women", None: "patients"}


def predicate(item, limit):
    kind = item[0]
    label = SPOKEN.get(item, BY_ID[item]["name"])
    if kind == "lab":
        if limit and limit[-1].isdigit() and item[1] in UNITS:
            limit += " " + ("°C" if UNITS[item[1]] == "Cel" else UNITS[item[1]])
        return f"had {label}" + (f" {limit}" if limit else " on file")
    if kind == "diagnosis":
        return "had a diagnosis of " + label
    return "were prescribed " + label


def catalog_request(question):
    """Recognize only the complete positive count templates we can reproduce.

    No ranking, fuzzy words, model-generated vocabulary, or client-held
    identifiers participate. A typed copy must pass the same exact check.
    Leave comparisons, timing and any extra wording to the usual planner.
    """
    match = re.fullmatch(r"How many (patients|men|women) (.+)\?", question)
    if not match:
        return None
    group, body = match.groups()
    mentions = list(MENTION.finditer(body))
    if len(mentions) not in (1, 2):
        return None
    items = []
    events = []
    for name in mentions:
        term = NAMES[name[0].lower()]
        rows = [key for key in BY_ID if key[1] == term]
        if len(rows) != 1 or rows[0] in items:
            return None
        item = rows[0]
        items.append(item)
        events.append({item[0]: BY_ID[item]["name"], "words": [name[0]]})
    # Phrase rendering can lowercase a catalog acronym such as ACL.
    # Keep the whole predicate match and the original evidence offsets.
    expected = " and ".join(predicate(item, "") for item in items)
    if body.casefold() != expected.casefold():
        return None
    raw = {"all": events}
    if group != "patients":
        raw.update(sex="F" if group == "women" else "M", sex_words=[group])
    return raw


def options(text, limit, subject):
    """Combine at most two named events. Keep a cutoff in its own clause."""

    def matches(part):
        return ranked(part, "~" in part)

    def event(item, part):
        return predicate(item, limit if "~" in part else "")

    def add(score, phrase, *items):
        question = f"How many {subject} {phrase}?"
        if question not in choices or choices[question][0] < score:
            choices[question] = (score, items)

    choices = {}
    text = text.replace("insurance or care plan", "insurance care plan")
    text = re.sub(
        r"\b(?:keep getting|had|have) (.+?) again and again\b", r"recurrent \1", text
    )
    # Preserve the direction, treating a first-time event as a reference.
    text = re.sub(r"\bfirst[- ]time\b", "first", text)
    text = re.sub(r"\bpost[- ]first\b", "after first", text)
    text = re.sub(r"\bpre[- ]first\b", "before first", text)
    text = re.sub(
        r"\b(after|before|following) (?:starting|beginning|initiating)\b",
        r"\1 first",
        text,
    )
    text = re.sub(r"\bshow(?:s|ed|ing)? up\b", "presence", text)
    text = text.replace("intrauterine device", "device")
    text = re.sub(r"\b(?:patients|people) (?:whose|who have|with)\b", " who ", text)
    text = re.sub(r"\b(\d+)[ -]day (?=pack\b)", r"\1 ", text)
    text = re.sub(r"\b(?:blood |serum )?serum or plasma\b", "serum", text)
    # Leading and infix time clauses attach to opposite events. Avoid
    # guessing the boundary if the leading clause has no delimiter.
    leading = re.fullmatch(r"(after|following|before|prior to) ([^,]+), (.+)", text)
    if leading:
        main_clause = leading[3]
        if leading[1] in ("after", "following"):
            main_clause = re.sub(r"\blater\b", "", main_clause)
        text = f"{main_clause} {leading[1]} {leading[2]}"
    temporal = list(TIME_LINK.finditer(text))
    if len(temporal) > 1:
        return []
    for link in temporal or LINK.finditer(text):
        before, after = text[: link.start()], text[link.end() :]
        if not any(features(before)) or not any(features(after)):
            continue
        left, right = matches(before), matches(after)
        if not left or not right:
            continue
        # A specimen or method can belong to one test, e.g. "in
        # serum" or "on a urine strip", not a second diagnosis.
        if link[0] == "on" and re.search(r"\b(?:test|strip|sample|specimen)\b", after):
            continue
        for (a, x), (b, y) in product(left[:4], right[:4]):
            if x == y:
                continue
            cue = link[0]
            if temporal:
                if cue.endswith(("later", "then")):
                    x, y, before_event, anchor = y, x, after, before
                else:
                    before_event, anchor = before, after
                if "~" in anchor:
                    continue
                direction = "before" if cue in {"before", "prior to"} else "after"
                phrase = f"{event(x, before_event)} {direction} their first {SPOKEN.get(y, BY_ID[y]['name'])}"
            else:
                join = "or" if cue == "or" else "and"
                phrase = f"{event(x, before)} {join} {event(y, after)}"
            add((a + b) / 2, phrase, x, y)
    if not temporal and not re.search(
        r"\b(?:first(?![- ](?:degree|trimester)\b)|initial)\b", text
    ):
        for score, item in matches(text):
            if (
                choices
                and re.search(r"\b(?:and|or|plus)\b", text)
                and not (item[0] == "product" and "+" in DRUGS[item[1]])
            ):
                continue
            if (
                item[0] == "product"
                and "+" in DRUGS[item[1]]
                and re.search(
                    r"\b(?:plus|product|combination|combo|tablet|pack|pill)\b", text
                )
            ):
                score += 0.25
            add(score, event(item, text), item)
    return sorted(choices.items(), key=lambda row: -row[1][0])


# Only numbers attached to an explicit comparison are eligible. A brand,
# isolated number, or age cannot authorize an arbitrary numeric token.
SMALL = [
    "zero",
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
    "eleven",
    "twelve",
    "thirteen",
    "fourteen",
    "fifteen",
    "sixteen",
    "seventeen",
    "eighteen",
    "nineteen",
]
TENS = ["twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety"]
SPOKEN_NUMBERS = {word: str(i) for i, word in enumerate(SMALL)}
for n, tens in enumerate(TENS, 2):
    SPOKEN_NUMBERS[tens] = str(10 * n)
    for m, ones in enumerate(SMALL[1:10], 1):
        SPOKEN_NUMBERS[tens + " " + ones] = str(10 * n + m)
SPOKEN_NUMBER = re.compile(
    r"\b(?:" + "|".join(sorted(SPOKEN_NUMBERS, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
SPOKEN_UNITS = {
    "grams per deciliter": "g/dL",
    "milligrams per deciliter": "mg/dL",
    "micrograms per deciliter": "ug/dL",
    "millimoles per liter": "mmol/L",
    "percent": "%",
    "degrees celsius": "°C",
    "degrees fahrenheit": "°F",
}
SPOKEN_UNIT = re.compile(r"\b(?:" + "|".join(SPOKEN_UNITS) + r")\b", re.IGNORECASE)


def spoken_limit(question):
    question = re.sub(r"[μµ]g/(?=dL|L)", "ug/", question)
    question = re.sub(
        r"(?<=\d) (?:beats |breaths )?per minute\b",
        " /min",
        question,
        flags=re.IGNORECASE,
    )
    question = SPOKEN_UNIT.sub(lambda m: SPOKEN_UNITS[m[0].lower()], question)
    question = SPOKEN_NUMBER.sub(lambda m: SPOKEN_NUMBERS[m[0].lower()], question)

    def flip(m):
        direction = {
            "less": "at most",
            "below": "at most",
            "lower": "at most",
            "more": "at least",
            "higher": "at least",
            "above": "at least",
        }
        return direction[m[2].lower()] + " " + m[1]

    return re.sub(
        r"\b(?:of |at |was |is )?(\d+(?:\.\d+)?(?: *(?:"
        + UNIT.pattern
        + r"))?) or (less|below|lower|more|higher|above)\b",
        flip,
        question,
    )


SEARCH_PHRASES = [
    (re.compile(pattern, re.IGNORECASE), label)
    for pattern, label in (
        (
            r"\b(?:age[- ]and[- ](?:gender|sex)[- ]specific )?(?:bmi|body mass index) percentile\b",
            "BMI percentile",
        ),
        (
            r"\b(?:concussion (?:and|with) (?:loc|loss of consciousness|a blackout))\b",
            "concussion with blackout",
        ),
        (r"\bmigraine(?:s)? without aura\b", "auraless migraine"),
        (
            r"\bmacular (?:edema|oedema) and retinopathy\b",
            "macular edema with retinopathy",
        ),
        (r"\bdaily (?:tobacco |cigarette )?smokers?\b", "daily tobacco smoking"),
        (
            r"\bweight (?:change|changed|difference) (?:after|following) dialysis\b",
            "dialysis weight difference",
        ),
        (r"\bfirst[- ]trimester\b", "first trimester"),
    )
]


def suggest(question):
    """Return explicit, fully screened alternatives. Never infer a ready plan."""
    # Do not let a subject, salutation or location double as a symptom,
    # even in local hints. In particular "Normal has ..." isn't a lab.
    grammar = re.sub(
        r"\b(records|charts|files|reports) show\b",
        r"\1 record",
        question,
        flags=re.IGNORECASE,
    )
    if personal_role(noun_slots(grammar)) or re.match(
        r"^(?!(?:people|patients|individuals|women|men|anyone|everyone|who|how|what|count)\b)[a-z]+ (?:has|takes|took|uses|is on|was prescribed|was diagnosed)\b",
        question,
        re.IGNORECASE,
    ):
        return None
    question = re.sub(
        r"\bchild attention deficit disorder\b",
        "childhood attention deficit disorder",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(
        r"\bweight[- ]for[- ]length (?:measured )?(?:per|for|by) age and sex\b",
        "weight for length",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(r"\btype ii\b", "type 2", question, flags=re.IGNORECASE)
    question = re.sub(
        r"\b(how many (?:patients|people|men|women) (?:got|received|had)) one(?=[?.!]*$)",
        r"\1 a prescription",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(r"\bwho've\b", "who have", question, flags=re.IGNORECASE)
    question = re.sub(r"\b(?:just )?one arm\b", "arm", question, flags=re.IGNORECASE)
    question = spoken_limit(question)
    question = re.sub(
        r"\bconcussion \((no blackout|no loss of consciousness|no loc)\)",
        r"concussion with \1",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(
        r"\b(?:predicted |estimated )?(?:e?gfr|glomerular filtration rate) \(ml/min/1\.73 ?m2\)",
        "eGFR",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(
        r"\bby cap (?:cancer )?protocols?\b", "by CAP", question, flags=re.IGNORECASE
    )
    # A bracketed lab unit without a comparison identifies a test.
    # Require exact agreement with the selected observation's stored unit.
    unit_note = re.search(r"\((" + UNIT.pattern + r")\)", question)
    if unit_note:
        if COMPARISON.search(question):
            return None
        question = question[: unit_note.start()] + question[unit_note.end() :]
    question = re.sub(
        r"\b(?:blood|serum) or plasma\b", "serum", question, flags=re.IGNORECASE
    )
    question = re.sub(
        r"(?<= )#/(?=volume\b)", "count per ", question, flags=re.IGNORECASE
    )
    # An adjective or a connector inside a named observation/diagnosis
    # may otherwise be mistaken for a new filter, an exclusion or a date.
    for pattern, label in SEARCH_PHRASES:
        question = pattern.sub(label, question)
    question = re.sub(
        r"\bcause of death(?: recorded)? (?:on|from) (?:a |the )?(?:us |u\.s\. )?(?:standard )?death certificate\b",
        "cause of death record",
        question,
        flags=re.IGNORECASE,
    )
    # These phrases name a recorded observation or product. The guard
    # below still rejects unrelated ranges, dosage and timing clauses.
    question = re.sub(
        r"\bbetween pre[- ]dialysis and post[- ]dialysis\b",
        "from dialysis",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(
        r"\blow[- ]dose (?=\d+(?:\.\d+)? ?mg\b)", "", question, flags=re.IGNORECASE
    )
    question = re.sub(r"\bliving with\b", "with", question, flags=re.IGNORECASE)
    question = re.sub(
        r"\b(?:lymph )?nodes? (?:with )?[^#\[\]]{0,30}\[#[\]]",
        lambda m: m[0][:-3],
        question,
        flags=re.IGNORECASE,
    )
    # Only a complete condition can absorb a negation. Do not drop an
    # independent exclusion on a second condition.
    question = re.sub(
        r"\bconcussion (?:but|and) (?:no (?:loc|loss of consciousness)|never lost consciousness|did not pass out)\b",
        "concussion with no blackout",
        question,
        flags=re.IGNORECASE,
    )
    question = re.sub(
        r"\bconcussion (?:with no (?:blackout|loss of consciousness|loc)|without (?:losing consciousness|loss of consciousness|passing out|blackout|loc))\b",
        "nonblackout concussion",
        question,
        flags=re.IGNORECASE,
    )
    protected = re.sub(
        r"\b(?:smok(?:e|es|ed|ing) (?:cigarettes? |tobacco )?(?:every day|daily)|daily (?:cigarette |tobacco )?smoking)\b",
        "tobacco smoker",
        question,
        flags=re.IGNORECASE,
    )
    # The presence of a named observation is distinct from inferring
    # a death from other events.
    protected = re.sub(
        r"\bcause of death record\b", "clinicalterm", protected, flags=re.IGNORECASE
    )
    if (
        len(question) > 500
        or not question.replace("°", "").isascii()
        or NAME.search(question)
        or PROTECTED.search(
            re.sub(r"\b(\d+)[ -]day (?=pack\b)", r"\1 ", protected, flags=re.IGNORECASE)
        )
    ):
        return None
    if PERSONAL.search(
        re.sub(
            r"\binitial (?=\w)|\bhouse (?=dust mite\b)",
            "",
            question,
            flags=re.IGNORECASE,
        )
    ):
        return None
    text = re.sub(r"\b(?:were|was|got|been) shot\b", "gunshot", question.lower())
    if re.search(r"\bever (?:had|have)\b", text):
        text = re.sub(r"\bbefore[?.!]*$", "", text)
    text = re.sub(r"\b(?:right|immediately) (after|before)\b", r"\1", text)
    text = re.sub(r"\b(?:being )?treated for cancer\b", "cancer treatment status", text)
    text = re.sub(
        r"\bsmok(?:e|es|ed|ing) (?:cigarettes? |tobacco )?(?:every day|daily)\b",
        "daily tobacco smoking",
        text,
    )
    if (
        re.search(
            r"\b(?:while|new|increased|decreased|above average|currently|except|ongoing|medication change|stopped|stopping|concurrently|same time|simultaneously|nearby|started taking|positive for)\b",
            text,
        )
        or "~" in text
    ):
        return None
    if re.search(
        r"\b(?:index|bmi|age[d]?|weigh(?:s|ed|t)?|height|pressure|level) (?:is |of )?\d",
        text,
    ):
        return None
    if re.search(r"\b(?:in|from|near|at) (?:reading|normal|maine|leiden)\b", text):
        return None
    if (
        len(
            re.findall(r"\b(?:and|or|plus)\b", text.replace("serum or plasma", "serum"))
        )
        > 1
    ):
        return None
    if "unknown" in text and not re.search(r"\b(?:fetal|foetal|fetus|foetus)\b", text):
        return None
    if len(list(LINK.finditer(text))) > 10:
        return None
    female = bool(re.search(r"\b(?:women|females?|ladies)\b", text))
    male = bool(re.search(r"\b(?:men|males?|guys)\b", text))
    if female and male:
        return None
    subject = SUBJECT["F" if female else "M" if male else None]
    limits = list(COMPARISON.finditer(question))
    limit = ""
    if len(limits) > 1:
        return None
    if limits:
        m = limits[0]
        prefix = question[: m.start()].lower()
        if re.search(r"\b(?:age|aged|men|women|patients|people) $", prefix):
            return None
        suffix = question[m.end() :].lstrip()
        unit = UNIT.match(suffix)
        if not any(features(prefix)) and not (
            unit and re.match(r" of [a-z]", suffix[unit.end() :], re.IGNORECASE)
        ):
            return None
        if unit:
            suffix = suffix[unit.end() :]
        limit = normalize(f"{m[1].lower()} {m[2]} {unit[0] if unit else ''}")
        if not unit and re.match(
            r"^(?!and\b|or\b|after\b|before\b|in\b|with\b|on\b|of\b)[a-zA-Z]", suffix
        ):
            return None
        text = prefix + " ~ " + suffix.lower()
    if re.search(r"[<>=]|\b(?:over|above|below|under|than|at least|at most)\b", text):
        return None
    if (
        not limit
        and re.search(r"\b(?:high|low|elevated|abnormal|normal)\b", text)
        and not re.search(
            r"\b(?:(?:high|low)[- ]density|high[- ]sensitivity|abnormal gait)\b", text
        )
    ):
        return None
    if len(re.findall(r"\b(?:and|or|before|following|after)\b", text)) > 2:
        return None
    choices = []
    for q, (_, items) in options(text, limit, subject):
        if unit_note and not any(
            k == "lab" and UNITS.get(t) == unit_note[1] for k, t in items
        ):
            continue
        if "cause of death record" in text and ("lab", "69453-9") not in items:
            continue
        if "auraless" in text and ("diagnosis", "124171000119105") not in items:
            continue
        if "nonblackout" in text and ("diagnosis", "62106007") not in items:
            continue
        if not screen(q) or q == question:
            continue
        rendered = render(q).text
        found = [NAMES[m[0].lower()] for m in MENTION.finditer(rendered)]
        if found != [item[1] for item in items]:
            continue
        choices.append(q)
        if (
            limit
            and limit[-1].isdigit()
            and q.endswith(" °C?")
            and screen(q[:-2] + "F?")
        ):
            choices.append(q[:-2] + "F?")
        if len(choices) >= 5:
            break
    if choices:
        prompt = "Possible catalog matches only. Choose a replacement only if it states every filter you meant. Otherwise revise your question. Nothing was sent."
        if re.search(
            r"\b(?:right|immediately) (after|before)\b", question, re.IGNORECASE
        ):
            prompt = "I can check the order of events, but not an immediate change. Count any matching day in that direction?"
        if "together" in text:
            prompt = "Concurrent use cannot be checked. Count prescriptions at any time instead?"
        return {
            "prompt": prompt,
            "choices": choices,
        }
    return None
