"""Closed outbound vocabulary. No open-ended strings, unknown tokens or repair history."""

import re

from .evidence import EQUIVALENT_WINDOW, MENTION, NAMES, REVIEWED
from .phrases import render
from .quantities import UNIT

# Function words, ordinary count vocabulary and explicit qualifiers. A clinical
# name is authorized as a whole phrase, never as its individual component words.
VOCABULARY = """
children please wondering just trying could tell us give provide show need want looking search tally
head headcount how many patients people individuals got received episodes study someone anyone times
total count number person patient group listed booking overall population quick curious what's
how's me stats pull exactly find calculate determine know has found charts records notes
reports file data database system register log lists history been recorded registered entry
reported track occurrences separate occurrence documented diagnosed diagnosis diagnoses dx
instances noted confirmed suffered encountered counted experiencing ever any positive affected
presented had complaints issued taking prescribed use using used given started meds medication
drug drugs treatments therapy prescriptions prescription script scripts rx courses doses
regularly treated fill fills dispensed start begun receiving tablets took currently still only
once twice events taken known recurring case lab labs measurements readings test levels level
last latest recent most check results result tests measured value values reached reading hit
higher threshold above exceed larger smaller heavier weigh weight weights tall taller over
surpassing repeated least more inclusive strictly upward upwards plus fewer exceeded ago
initial starting date initiation began after before then following subsequent later prior past
days period within weeks months years time second afterwards earlier since first baseline
previously old turned birthday aged ages younger older including also as well long along
additionally but never neither nor without either lacking anytime exclude except both
separately multiple different combined possible is there you would here's question do we i'm
i'd we'd they've who've haven't hasn't didn't don't see counts get can quantify record set
match meet criteria frequency anybody adults male female women men males females ladies guys
historia tienen están antes primer registrado registros recibieron recetó quienes consta
recetas prescrito historial alguna vez al menos dos tres ningún ninguna entre tomaron su sus
tras durante uso tratamiento elevada elevado recuento valor diagnostico tuvo registrados
pacientes personnes nombre ayant été reçu bénéficié fait eu prise prennent dont on lors
première moins moment depuis durant déjà diagnostic diagnostics taux élevé anzahl patienten
personen wie viele wurde bei denen eine ein einer eines des im hatten innerhalb seit haben
sich auf die dem einnahme verschreibung verordnet homens mulheres receberam recebem
diagnóstico diagnosticados com tomam tomaram em tratamento kabhi koi baar dafa hua gaya diye
di lekar li rahe the hai hain kitne kitni kab some sometime point lifetime historical previous
back those we've who's there's let's i like interested persons participants subjects pts much
gets seen finding run return list if kindly roughly around approximately our dataset study
cohort sample chart files distinct unique appear appears appearing shows showing shown
documentation min max minimum maximum no greater exceeding exceeds reaches weighs weighed
kilograms pounds lbs suffer suffering experienced incidence cases episodes entries Rx
medications medicine takes users treatment beginning initiated earliest subsequently final
recently one all none each did does versus nothing than regardless at numbers proportion ratio
per counting repeatedly recurrent additional now actively right during concurrent same ongoing
overlap often every whose which their when turning age decade year reach by have was were day
preceding span end under below cutoff equal lower exact across for throughout or less from
include mention excluding charted alone resultado registrada mediciones pruebas resultados
valores reciente tuvieron tiene algún cuales cuál registro primera varios cuando por con sobre
un una otra otro paciente personas persona habían se les ha tomado recetaron usan tomando está
usando cualquier nunca han parte solo sólo y de del las los ya último este momento en bajo
dentro siguientes días veces medicamento tener si tú número conteo gustaría saber edad hombres
mujeres diagnósticos âgés âgé âgées quand quando quel quelle avaient avez présence prendre
prend traitement avec sous patientes combien une du pour dans au premier et le la par leurs
ont chez étaient a jamais quelques fois après avant ce que qui ou à sur sans supérieur
inférieure vielen sind mit einen der das von für auch sowohl als oder nach vor beim ersten
behandelt nehmen einnahmen erhielten bekamen bekommen davon jemals mindestens mehr oft
messwert gemessen erfasst sie am zum mal schon sexo da algum tinham teve têm estão usa usam
prescrição qual é apresentam alguma vezes sem especificar um limite qualquer primeira na e o
foram dias tem ao para tomou foi kin wali wale unko unmein kya pehli waqt raha ho aise unka
dono kisi liye bhi pehle bar gayi kitno kitnon logon logo mahilayen mahilao purusho aadmiyon
liya rahi tak din andar kam zyada adhik upar neeche tha thi mili diya dekha jinhe jinmein jin
inme ki ka ko ke mein aur kiya pichle baad bimari dawa chalu shuru hui mila unki umar naïve
ferritin arthritis aktuel aktuell actualmente atualmente actuellement abhi what manner beta
blocker antibiotics rescue inhaler among everyone everybody out of in this idea are who with
an and to that these they them it followed post week month fortnight thrice two three four
five six seven eight nine ten newest initially take medicines dose measurement checked
condition conditions other daily smoking smokers smoker status equals weighing shorter stand
height high low elevated abnormal dangerously very limit already adult boys girls not free
absence current active together simultaneously concurrently overlapping while always
consistently consecutive visits visit common frequently yes relation between range drop change
decreased increased down up single new onset another again effective today present normal whom
where average mean share percentage died live city stopped dates interval directly aren't
isn't about through until beforehand alongside otherwise having ingest required units majority
entire detail cuántos cuántas cuantos cuantas toman sin el fueron después más mayor menor años
reciben varones usaron femmes hommes pris l d ans sont männer frauen menschen nahmen und ohne
älter jünger jahren wurden quantos quantas pessoas tiveram depois mais anos ne lete leti
mahila mahilaon purush purushon aadmi mahilayein saal size saw being occurred came few
identical same-day apart starts compare stood actually raised family suspected remission
atteintes homme femme leur est mujer hombre hay tenido medicación tenían son war verschrieben
ab hat unter über gegen leiden já fizeram não jinko thii jinhen auraton aurat dawai pahle bina
kitna identified developed develops developing identify encounter encounters incident episode
newly sick specified specifying unspecified specify defined define undefined clearly explicit
stated provided numerical cut off cutoffs defining considered meaning specific laboratory
written pls plz hey hi hello thanks help possibly report typical usual here w gender included
sex generally selection besides simple hx h/o term presentan tanto como ambas ambos
enfermedades afecciones casos solamente acumulan cuentan diagnósticados muestra fue clínico
clínica diagnosticadas prueba alta baja tomó recibió cada última desde presentar dieron
recibir además cuánta cantidad favor siguiente umbral especificado anteriormente sufrido
padecen dada coucou vite salut rapide svp yo hé bonjour bonsoir merci noté quelque part
dossier dossiers enregistrements prescrit prescrite antécédents chaque demandé cas reçoivent
mesure analyses bilan prises élevée maladie tant jours pendant cours dernière valeur résultat
résultats demande aussi deux trois seuil précisé précisée préciser égale égal waren alt gabe
welchen dessen gibt es stehen festgestellt ermittelt diagnose finden wieviel patientenzahl
zahl insgesamt deren verzeichnet tabletten verabreichung beginn erste erster erkrankung
erhalten messung messungen erstmaligen letzten letzter datum bzw grenzwert angabe terem
medicação atual tomada medicamentos usou preciso exame exames dosagem dados seja após marizon
mareezon mareez ja mile darj beech dino star jyada maheene pata state random ask hii heyya
heya hiya lol u ur q thx tysm btw fast available answer asking appreciate mind checking
summarize info breakdown altogether approximate pt amount cluster occur occurring especially
registraron acumularon presentaron registran registró constan figuran diagnosticó tomaban toma
presentaban recuentos diagnosticada prescritas corte definido alto referencia cumplidos
superior inferior igual iguala primeros mostraron cuenta hasta salud alguno incluse non
spécifié spécifiée alors ils elles n qu stp petite j aimerais savoir présentent compris inclus
soit malades numération mesuré mesurée au-dessus inférieur suivant ordonnance médicament âge
âgée aucun reçoit entweder inklusiv überschneidend weisen zeigen liegen welcher beide leute
aufgenommen diagnostiziert bereits vorliegen einem eintrag dokumentiert aufgetreten jahre hoch
wert werte hoher konkreten angegebenen oi olá gente aí são registraram apresentaram também
caso idade dia primeiro receita mas indicaram usaram contagem quantidade kul wala maine batao
bataiye likha aaya paaye paya gaye mil chuka paas nahi iska laga
"""
WORDS = frozenset(VOCABULARY.split())

# Safe clinical wording for a question, but insufficient to select a
# reviewed event on its own. Match only outside complete catalog names.
UNRESOLVED_CLINICAL = re.compile(
    r"\b(?:arthritis|ferritin|antibiotics|(?:rescue )?inhaler|beta blocker)\b",
    re.IGNORECASE,
)


# Bare short numbers can be local identifiers. Require a quantitative role,
# even in follow-ups. This runs independently of the provider.
BEFORE_NUMBER = re.compile(
    r"(?:[<>=]|\b(?:above|below|under|over|than|exceeded|least|most|exactly|equals?|equal to|within|age|aged|turned|turning|between|über|unter|als|mehr als|menos de|más de|plus de|moins de))\s*$",
    re.IGNORECASE,
)
AFTER_NUMBER = re.compile(
    r"\s*(?:\+|(?:or (?:older|younger|more|less|over|under|higher|lower)|days?|weeks?|years?|months?|times?|tests?|prescriptions?|results?|readings?|occasions?|records?|diagnoses|strokes?|ans|años|anos|saal|jahre)\b)",
    re.IGNORECASE,
)


def quantitative(text, start, end):
    before, after = text[:start], text[end:]
    return bool(
        BEFORE_NUMBER.search(before)
        or re.search(r"\bbetween \d{1,4}(?:\.\d{1,4})?%? and $", before, re.IGNORECASE)
        or re.search(r"\b(?:age[d]? |between )?\d{1,3} to $", before, re.IGNORECASE)
        or AFTER_NUMBER.match(after)
        or UNIT.match(after.lstrip())
    )


TOKEN = re.compile(
    r"\d{1,4}(?:\.\d{1,4})?(?!\w)|[^\W\d_]+(?:'(?:s|t))?\b|[¿¡?!,.;:()<>%=+/&'-]",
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
            # Only a connector between two written intervals. Never
            # authorize an isolated surname as a new function word.
            or (
                token.lower() == "so"
                and any(
                    m.end(1) <= i < m.start(2) for m in EQUIVALENT_WINDOW.finditer(text)
                )
            )
            or (token[0].isdigit() and quantitative(text, i, m.end()))
            or not token[0].isalnum(),
        )
        i = m.end()


def unknown_spans(text):
    surface = render(text)
    i = 0
    for word, ok in tokens(surface.text):
        if not ok:
            yield surface.source(i, i + len(word))
        i += len(word)


def unknown(text):
    return [text[a:b] for a, b in unknown_spans(text)]


def one_edit(left, right):
    """Allow a single insertion, deletion, substitution or adjacent swap."""
    if len(left) > len(right):
        left, right = right, left
    if len(right) - len(left) > 1:
        return False
    i = next((i for i, (a, b) in enumerate(zip(left, right)) if a != b), len(left))
    if len(left) < len(right):
        return left[i:] == right[i + 1 :]
    return left[i + 1 :] == right[i + 1 :] or (
        left[i : i + 2] == right[i : i + 2][::-1] and left[i + 2 :] == right[i + 2 :]
    )


# These group and event words can be proposed for a typo. A one-edit
# match never grants permission to send the original spelling.
EDIT_WORDS = [
    "patients",
    "patient",
    "people",
    "individuals",
    "persons",
    "participants",
    "pacientes",
    "personas",
    "personnes",
    "patientes",
    "patienten",
    "menschen",
    "mareezon",
    "prescriptions",
    "prescription",
    "diagnosis",
    "diagnoses",
    "diagnosticados",
    "diagnostiqués",
    "diagnóstico",
    "prescribed",
    "taking",
]


def suggestion(text):
    spans = list(unknown_spans(text))
    if len(spans) != 1:
        return None
    start, end = spans[0]
    word = text[start:end].lower()
    if len(word) < 4 or not word.isalpha():
        return None
    # Never turn arbitrary near names into diseases, drugs or brands.
    # Only offer an explicit edit for a repeated final key or an adjacent
    # swap in a long word in a clinical slot. Never auto-apply an edit.
    terms = set()
    if text[start:end].islower() and re.search(
        r"\b(?:with|have|had|on|taking|prescribed|diagnosed with) $",
        text[:start],
        re.IGNORECASE,
    ):
        for row in REVIEWED:
            name = row["name"].lower()
            if (
                row["kind"] not in {"diagnosis", "drug", "lab"}
                or not name.isalpha()
                or len(name) < 4
            ):
                continue
            repeated = word == name + name[-1]
            swapped = (
                len(word) >= 8 and sorted(name) == sorted(word) and one_edit(word, name)
            )
            if repeated or swapped:
                terms.add(name)
    if not terms and len(word) >= 6:
        matches = {candidate for candidate in EDIT_WORDS if one_edit(word, candidate)}
        if len(matches) == 1:
            replacement = matches.pop()
            return replacement, text[:start] + replacement + text[end:]
    if len(terms) != 1:
        return None
    label = terms.pop()
    return label, text[:start] + label + text[end:]


def outbound(question):
    lines = []
    for line in render(question).text.split("\n"):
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


# Proposed rewrites are local and must be re-submitted as fresh input.
REWORDS = {
    "for a grant application": "for a study",
    "for a grant": "for a study",
    "folks": "people",
    "how many ppl": "how many people",
    "hw many": "how many",
    "patients hve": "patients have",
    "pts hve": "patients have",
    "ppl": "people",
    "bouts": "episodes",
    "pulse": "heart rate",
    "faster than": "above",
    "beats per minute": "/min",
    "grant application": "study",
    "patients who've": "patients who have",
    "guys": "men",
    "kids": "children",
    "went past": "above",
    "asthmatics": "people with asthma",
    "individuals who've": "people who have",
    "put on": "prescribed",
    "tally up": "count",
    "diagnosed cases of": "diagnoses of",
}
REWRITE = re.compile(
    r"\b(?:"
    + "|".join(map(re.escape, sorted(REWORDS, key=len, reverse=True)))
    + r")\b",
    re.IGNORECASE,
)


def alternative(text, reply=False):
    from .screening import normalize, screen

    proposed = REWRITE.sub(lambda m: REWORDS[m[0].lower()], text)
    # "btw" also means "by the way". Offer a rewrite only in a
    # two-number range, and never send the shorthand on that basis.
    proposed = re.sub(
        r"\bbtw(?= \d+(?:\.\d+)? and \d+(?:\.\d+)?\b)",
        "between",
        proposed,
        flags=re.IGNORECASE,
    )
    typo = suggestion(proposed)
    if typo:
        proposed = typo[1]
    if proposed != text and screen(proposed, reply=reply):
        return proposed, False
    spans = list(unknown_spans(proposed))
    # Only optional courtesy words may be removed. Never truncate a
    # reply to a known prefix and silently lose the rest of its criteria.
    if not spans or any(
        proposed[a:b].lower()
        not in {
            "kindly",
            "pls",
            "plss",
            "pleasee",
            "thx",
            "thankyou",
            "cheers",
            "hey",
            "hello",
            "plsss",
            "quickly",
        }
        for a, b in spans
    ):
        return None
    # Never suggest dropping a word from inside a criterion. An unknown
    # modifier could mean "latest", an exclusion or a different comparison.
    if any(proposed[:a].strip() and proposed[b:].strip(" ?.!,") for a, b in spans):
        return None
    for a, b in reversed(spans):
        proposed = proposed[:a] + proposed[b:]
    proposed = normalize(re.sub(r"\s+([,.?!])", r"\1", proposed))
    if not (reply or MENTION.search(proposed)) or re.search(
        r"\b(?:a|an|the|their|first|last|latest|to|within|from|and|or|with|without|except|for|on|than|over|under|above|below|no|not|after|before|at|in|by|of)\W*$",
        proposed,
        re.IGNORECASE,
    ):
        return None
    if screen(proposed, reply=reply):
        return proposed, True
    return None
