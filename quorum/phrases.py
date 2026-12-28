"""Reviewed concept and operator spellings with a reversible source map.

The planner sees the approved replacement only. Unmatched text still has to
pass the closed outbound vocabulary and the independent personal-data screen.
"""

import re
from dataclasses import dataclass

from .evidence import NAMES

# Each line starts with a canonical phrase followed by complete spellings.
# Do not stem arbitrary words or apply approximate matching to user input.
_TERMS = """
number of|no. of|no of|num of|# of
number of patients|# pts|# patients|n pts|n patients|no. pts|no. patients
diagnosis|Dx
patients|patient·e·s|patient·es|patient*innen|patient:innen|patientInnen|patienten/-innen|betroffene|patienton
female|sexe féminin|de sexe féminin|sexo femenino|feminin|feminine|weiblichen geschlechts
male|sexe masculin|de sexe masculin|sexo masculino|masculin|männlichen geschlechts
weighed|wiegen|wiegt|pèsent|pesan|pesam
first|erstmaliger|erstmaligen|erstmalige|erster|erstes|primera vez|premier épisode
two|dos|deux|zwei|duas|dois
three|tres|trois|drei|três
above|superior al|supérieur au|superiore a|superior ao
below|inferior al|inférieur au|inferior ao
or less|o inferior|ou inferior|ou moins|oder weniger
or more|o superior|ou superior|ou plus|oder mehr
before|previos a|anteriores al
Systolic blood pressure|pressão sistólica|presión sistólica|pression systolique|systolische blutdruckwerte
Diastolic blood pressure|pressão diastólica|presión diastólica|pression diastolique
prediabetes|prédiabétiques|prediabéticos
insulin prescription|insulinverordnung|insulinverschreibung
diagnosed|diagnostiqués|diagnostiquées|diagnosticados|diagnosticadas|diagnostiziert
patients|sujets|malades|enfermos|indivíduos|individuos|leute|patientinnen und patienten
received|gotten|bekommen|obtenu|obtiveram|recebeu|recibieron
have|presentan|presentaron|presentavam|presentaram|apresentam|apresentaram
records|aufzeichnungen|eintragungen|registros|entradas
high|elevados|elevadas|elevada|elevado|aumentado|hohe|hoch|élevée
currently|en este momento|en cours|im moment|neste momento|ainda|zurzeit
latest|más reciente|mais recente|la dernière mesure de|dernière mesure de|última medição de
female patients|patientes
female patient|patiente
with|w/
without|w/o

prescription|Rx
patients|pts
glucose|blood sugar levels
high|raised|elevated
within|in the space of|in a period of
without|free from|no history of
first|first-ever
at least|at a minimum of
at most|at a maximum of
before|prior to
after|subsequent to
how many|patientenzahl|wie viele der|wie viele|bei wie vielen|combien de|cuántas|cuántos|quantos|quantas|kitne|kitni|qual é o número de|quel est le nombre de|quel nombre de
patients|logon|log|logo|mareezon|mareez|marizon|mariz|marij|marijon|rogiyon|rogi|pt|pats
prescribed|prescritos|prescritas|prescrits|prescrites|recetados|recetadas|verordnet
records|enregistrements|diagnósticos|episodios|episódios|verordnungen
before|anteriores a|anteriores ao|previos a|preceding
after|posteriores a|posteriores ao|después de la|après la
medication|medicamento|médicament|medikament
taking|usaram|usando|tomando|prenant
received|erhalten|bekamen|paya|milne|mili|diya
age|alter|idade|edad|âge|umar
aged between|between the ages of|between ages
male|hombres de sexo masculino|de sexo masculino
female|de sexo femenino|de sexo feminino
or|o bien
high|elevada|elevado|alto|alta|haute|haut|élevés|erhöhtem|hohem
latest|más recientes|mais recentes|le dernier|la dernière|plus récente|aktuellste|letztem|zuletzt gemessene|zuletzt gemessenen|aakhri|sabse recent
first|primeiros|erste mal|premières|pratham|pehla|pehli baar
mmHg|mm Hg
at least|mínimo|minstens

received|recibieron|recibió|receberam|ont reçu|ont eu|erhielten|tomaram|tomaron|nahmen|ont pris
have|haben|têm|tienen|ont
had|tenían|tinham|hatten|avaient
with|con|com|mit|avec
or|oder|ou|ya
and|und|et|aur
in first|no primeiro|na primeira
both|sowohl
and|als auch
ago|auparavant
Type 2 diabetes|T2DM|T2D|type two diabetes|type-2 diabetes|diabetes mellitus type 2|diabetes tipo 2|diabetes de tipo 2|diabetes mellitus tipo 2|diabète de type 2|diabète type 2|typ-2-diabetes|diabetes typ 2|typ 2 diabetes|tipo 2 diabetes|DM2
Prediabetes|pré-diabetes|prédiabète|pré-diabète|prädiabetes|pre-diabetes
Hypertension|HTN|hipertensão arterial|hipertensión arterial|hypertension artérielle|arterielle hypertonie|hypertonie|high BP
Asthma|asthma bronchiale
Alzheimer's disease|Alzheimer disease|enfermedad de Alzheimer|doença de Alzheimer|maladie d'Alzheimer|alzheimer-krankheit|alzheimer-erkrankung
Anemia|anaemia|anémie|anämie|anémies|anemias
Osteoporosis|osteoporose|ostéoporose
Epilepsy|epilepsia|épilepsie|epilepsie
Atrial fibrillation|a-fib|afib|fibrilación auricular|fibrilação atrial|fibrillation auriculaire|vorhofflimmern
Hyperlipidemia|hyperlipidaemia|hyperlipidémie|hiperlipidemia|hyperlipidämie
Chronic pain|dor crônica|dor crónica|dolor crónico|douleur chronique|douleurs chroniques|chronische schmerzen|chronischen schmerzen
Acute bronchitis|bronchite aiguë|bronquitis aguda|bronquite aguda|akute bronchitis|akuten bronchitis
Pneumonia|neumonía|pneumonie|lungenentzündung|pneumonias
Appendicitis|apendicitis|apendicite|appendicite|appendizitis|blinddarmentzündung
Stroke|strokes|CVA|CVAs|AVC|accident vasculaire cérébral|ictus|accidente cerebrovascular|derrame cerebral|acidente vascular cerebral|schlaganfall|schlaganfälle|schlaganfalls
Heart attack|myocardial infarctions|myocardial infarct|infarctus du myocarde|infarctus|infarto|infarto de miocardio|infarto do miocárdio|herzinfarkt
Gout|goutte|gicht|gota
Body weight|peso corporal|peso|poids corporel|poids|körpergewicht|gewicht|wazan|vajan
Height|body height|altura|taille|estatura|körpergröße|größe
BMI|IMC|body-mass index|body-mass-index|body mass index|bodymassindex
HbA1c|Hb A1c|hemoglobina glicada|hemoglobina glicosilada|hémoglobine glyquée|hba1c-wert
Hemoglobin|hemoglobina|hémoglobine|hämoglobin|hämoglobinwert|Hb
Glucose|glucosa|glicose|glucemia|glicemia|glycémie|blutzucker|blutzuckerwert|glukose|glukosewert|blood sugar level
Systolic blood pressure|SBP|presión arterial sistólica|tensión arterial sistólica|pressão arterial sistólica|pression artérielle systolique|tension artérielle systolique|systolischer blutdruck|systolischen blutdruck
Diastolic blood pressure|DBP|presión arterial diastólica|pressão arterial diastólica|pression artérielle diastolique|diastolischer blutdruck
LDL|LDL-C|LDL chol|colesterol LDL|cholestérol LDL|ldl-cholesterin|ldl-cholesterinwert
HDL|HDL-C|HDL chol|colesterol HDL|cholestérol HDL|hdl-cholesterin|hdl-cholesterinwert
Triglycerides|triglyceride|TG|triglycérides|triglicéridos|triglicerídeos|trigliceridos|triglyzeride|triglyceridwert
Aspirin|aspirine|aspirina
Metformin|metformina|metformine
Insulin|insuline|insulina
Letrozole|letrozol|létrozole
Amoxicillin|amoxicilina|amoxicilline
Furosemide|furosémide|furosemida|furosemid
Amlodipine|amlodipino|amlodipina|anlodipino|amlodipin
Atorvastatin|atorvastatina|atorvastatine
Simvastatin|simvastatina|sinvastatina|simvastatine
Ibuprofen|ibuprofène|ibuprofeno
Naproxen|naproxeno|naproxène
Omeprazole|omeprazol|oméprazole
Prednisone|prednisona|prednison
Allopurinol|alopurinol
Clopidogrel|clopidogrelum
male|gentlemen|guys|männlich|männliche|männlichen|sexo masculino|masculino|masculinos|varones|purush
female|ladies|weiblich|weibliche|weiblichen|sexo feminino|feminino|femenino|feminina|femenina
patients|patientinnen und patienten|patienten und patientinnen|personas|pacientes|patienten|menschen|pessoas|personnes
women|patientinnen|frauen|mujeres|femmes|mulheres|mahilaon|mahilayein|auraton
men|hommes|hombres|homens|männer|purushon|aadmiyon
weighed|weigh|weighs
at least|no fewer than|a minimum of|au moins|mínimo de|no mínimo|al menos|como mínimo|pelo menos|mindestens|kam se kam|mayor o igual a|superior ou igual a|maior ou igual a|supérieur ou égal à|supérieure ou égale à|greater than or equal to
at most|no greater than|a maximum of|au plus|como máximo|no máximo|a lo sumo|höchstens|menor o igual a|menor ou igual a|inferior ou igual a|inférieur ou égal à|inférieure ou égale à|less than or equal to
below|por debajo de|por debajo del|menor de|menor que|inferior a|inférieur à|inférieure à|en dessous de|unter|menos de|moins de|weniger als|jünger als
above|acima de|por encima de|por encima del|mayor de|mayor que|maior que|superior a|supérieur à|supérieure à|au-dessus de|über|más de|mais de|plus de|mehr als|älter als
or more|o más|ou mais|ou plus|oder mehr|oder älter
or less|o menos|ou menos|ou moins|oder weniger
latest|most recently recorded|más reciente|mais recente|le plus récent|la plus récente|dernier|dernière|último|última|letzte|letzten|letzter|zuletzt|neueste|neuesten|neuester|neuestes|jüngste|jüngsten
never|nunca|jamais|nie|niemals|kabhi nahi|kabhi nahin
without|ohne|sans|sin|bina
first|initial|primera|primer|première|premier|première fois|primeira|primeiro|ersten|erste|erster|erstmals|pehli|pehle baar
after|estritamente após|strictement après|después de|después del|após|depois de|après|nach|ke baad
before|antes de|antes del|avant|vor|se pehle
within|no período de|dentro de|dentro dos|innerhalb von|innerhalb|dans les
days|días|dias|jours|tagen|tage|din
years|años|ans|anos|jahren|jahre|saal
high|alto|alta|élevé|élevée|erhöht|erhöhte|erhöhten|hoch|hohen|hoher
currently|aktuell|derzeit|momentan|actualmente|actuellement|atualmente|abhi
recorded|documented|documentada|registrada|registrado|documentado|dokumentiert|verzeichnet|enregistré|enregistrée
prescribed|verschrieben|recetado|recetada|prescrita|prescrito|prescrit|prescrite
prescriptions|prescrições|prescripciones
prescription|prescripción|prescrição|receta|ordonnance|verordnung|verschreibung
diagnosis|diagnóstico|diagnostic|diagnose
reading|laborwert|medición|medição|mesure|messung|wert|valor|valeur|resultado|résultat
records|registros|dossiers|einträge|diagnosen|diagnostics
"""
# Ranges denote completed decades of age, never a laboratory range.
DECADES = [
    "twenties",
    "thirties",
    "forties",
    "fifties",
    "sixties",
    "seventies",
    "eighties",
    "nineties",
]
FORMS = {}
for line in _TERMS.strip().splitlines():
    canonical, *variants = line.split("|")
    for variant in variants:
        FORMS[variant.casefold()] = canonical
# German compound prescriptions retain the ingredient as a separate
# reviewed concept instead of adding every possible concatenation by hand.
for drug in (
    "metformin",
    "insulin",
    "amlodipin",
    "simvastatin",
    "atorvastatin",
    "lisinopril",
    "ibuprofen",
    "aspirin",
    "allopurinol",
    "albuterol",
    "furosemid",
    "amoxicillin",
    "naproxen",
    "clopidogrel",
):
    for suffix in ("verordnung", "verschreibung", "gabe", "einnahme"):
        for sep in ("", "-"):
            FORMS[drug + sep + suffix] = FORMS.get(drug, drug) + " prescription"
# Productive plurals from reviewed clinical nouns. Only use a plural
# if it is not itself another catalog name.
for name in NAMES:
    if name.endswith(
        (
            "stroke",
            "attack",
            "seizure",
            "fracture",
            "infection",
            "disorder",
            "episode",
            "tumor",
            "cancer",
            "test",
            "procedure",
            "injury",
        )
    ):
        plural = name[:-1] + "ies" if name.endswith("y") else name + "s"
        if plural not in NAMES:
            FORMS.setdefault(plural, name)
for i, name in enumerate(DECADES, 2):
    for form in (name, f"{i}0s", f"{i}0's"):
        FORMS["in their " + form] = f"aged {i}0 to {i}9"
# Sex suffixes are recognized only as upper-case shorthand, never the
# lower-case SI unit for metres. Protect the initial of a temperature unit.
SHORTHAND = re.compile(r"(?<![\w°])(?:M|F)(?!\w)")
FORM = re.compile(
    r"(?<!\w)(?:"
    + "|".join(map(re.escape, sorted(FORMS, key=len, reverse=True)))
    + r")(?!\w)",
    re.IGNORECASE,
)


@dataclass
class Surface:
    text: str
    offsets: list[tuple[int, int]]

    def source(self, a, b):
        return [self.offsets[a][0], self.offsets[b - 1][1]]


def render(text):
    """Expand whole reviewed phrases and keep original offsets for every character."""
    out = []
    offsets = []
    cursor = 0
    matches = list(FORM.finditer(text))
    for m in SHORTHAND.finditer(text):
        if not any(parent.start() <= m.start() < parent.end() for parent in matches):
            matches.append(m)
    for match in sorted(matches, key=lambda m: m.start()):
        a, b = match.span()
        out.append(text[cursor:a])
        offsets.extend((i, i + 1) for i in range(cursor, a))
        value = {"M": "male", "F": "female"}.get(
            match[0], FORMS.get(match[0].casefold(), match[0])
        )
        out.append(value)
        offsets.extend([(a, b)] * len(value))
        cursor = b
    out.append(text[cursor:])
    offsets.extend((i, i + 1) for i in range(cursor, len(text)))
    return Surface("".join(out), offsets)
