"""Reviewed concept and operator spellings with a reversible source map.

The planner sees the approved replacement only. Unmatched text still has to
pass the closed outbound vocabulary and the independent personal-data screen.
"""

import re
from dataclasses import dataclass

from .catalog import DRUGS, SPELLINGS, SPOKEN
from .evidence import BY_ID, NAMES

AGE_DIAGNOSES = {name for name, code in NAMES.items() if ("diagnosis", code) in BY_ID}
# Only complete introductions at the start of a question. Never strip
# arbitrary text before a comma, which could include an exclusion.
INTRODUCTION = re.compile(
    r"^(?:for (?:my|a|our) (?:class(?: project)?|homework|assignment|coursework|study|research|project|startup|presentation|report|dashboard)|"
    r"(?:(?:hi|hello|hey)[,!]? )?(?:i'm|i am) a (?:(?:med|medical) )?student|"
    r"our startup wants to know|(?:i'm|i am) curious|for a quick (?:check|estimate|sizing estimate)|quick (?:q|question|check)|doctor here|as a (?:student|founder|doctor)|hey there)"
    r"\s*[,!.:?-]?\s+(?=(?:how|what|count|number|can|could|give|show|patients|people|do|i need|who)\b)",
    re.IGNORECASE,
)

# Each line starts with a canonical phrase followed by complete spellings.
# Do not stem arbitrary words or apply approximate matching to user input.
_TERMS = """
count|cnt|count of
who have|who've
recorded|logged
presented with|came in with
have|suffer from|suffered from|suffering from
count distinct patients|count each patient once|count each person once
/min|beats per minute|bpm
asthma|asma
how many|hw many|how mny|how mnay|how manyy|hw mny
patients have|patients hav|pts hav|patients hv|pts hv|ppl hav|ppl hv
patients|pateints|patinets|ptients|patints
records|occasions
at least|at or above
at most|at or below
at least twice|2+ times
how many patients|how many pt
patients with|pts w/|ppl w/
under|before turning|before they turned|before their age of
Systolic blood pressure|systolic bp|blood pressure systolic|bp systolic
Diastolic blood pressure|diastolic bp|blood pressure diastolic|bp diastolic
number of|no. of|no of|num of|# of
number of patients|# pts|# patients|n pts|n patients|no. pts|no. patients
diagnosis|Dx
patients|patient·e·s|patient·es|patient*innen|patienten/-innen|betroffene|patienton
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
patients|sujets|malades|enfermos|indivíduos|individuos|leute
received|gotten|bekommen|obtenu|obtiveram|recebeu|recibieron
have|presentan|presentaron|presentavam|presentaram|apresentam|apresentaram
records|aufzeichnungen|eintragungen|registros|entradas
high|elevados|elevadas|elevada|elevado|aumentado|hohe|hoch|élevée
currently|en este momento|en cours|im moment|neste momento|ainda|zurzeit
latest|más reciente|mais recente|la dernière mesure de|dernière mesure de|última medição de
female patients|patientes
female patient|patiente
with|w/
without|w/o|w/out|w/ out|w / o|w / out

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
records|enregistrements|diagnósticos|episodios|episódios
before|anteriores a|anteriores ao|preceding
after|posteriores a|posteriores ao|después de la|après la
medication|medicamento|médicament|medikament
taking|usaram|usando|tomando|prenant
received|erhalten|bekamen|paya|milne|mili|diya
age|alter|idade|edad|âge|umar
aged between|between the ages of|between ages
male|hombres de sexo masculino|de sexo masculino
female|de sexo femenino|de sexo feminino
or|o bien
high|alto|alta|haute|haut|élevés|erhöhtem|hohem
latest|más recientes|mais recentes|le dernier|la dernière|plus récente|aktuellste|zuletzt gemessene|zuletzt gemessenen|aakhri|sabse recent
first|primeiros|erste mal|premières|pratham|pehla|pehli baar
mmHg|mm Hg
at least|mínimo|minstens

received|recibió|receberam|ont reçu|ont eu|erhielten|tomaram|tomaron|nahmen|ont pris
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
Hemoglobin|hemoglobina|hémoglobine|hämoglobin|Hb
Glucose|glucosa|glicose|glucemia|glicemia|glycémie|blutzucker|blutzuckerwert|glukose|glukosewert|blood sugar level
Systolic blood pressure|SBP|presión arterial sistólica|tensión arterial sistólica|pressão arterial sistólica|pression artérielle systolique|tension artérielle systolique|systolischer blutdruck|systolischen blutdruck
Diastolic blood pressure|DBP|presión arterial diastólica|pressão arterial diastólica|pression artérielle diastolique|diastolischer blutdruck
LDL|low-density lipoprotein cholesterol|LDL-C|LDL chol|cholestérol LDL|ldl-cholesterinwert
HDL|high-density lipoprotein cholesterol|HDL-C|HDL chol|cholestérol HDL|hdl-cholesterinwert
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
male|gentlemen|guys|männlich|männliche|männlichen|masculino|masculinos|varones|purush
female|ladies|weiblich|weibliche|weiblichen|sexo feminino|feminino|femenino|feminina|femenina
patients|personas|pacientes|patienten|menschen|pessoas|personnes
women|frauen|mujeres|femmes|mulheres|mahilaon|mahilayein|auraton
men|hommes|hombres|homens|männer|purushon|aadmiyon
weighed|weigh|weighs
at least|no fewer than|a minimum of|au moins|mínimo de|no mínimo|al menos|como mínimo|pelo menos|mindestens|kam se kam|mayor o igual a|superior ou igual a|maior ou igual a|supérieure ou égale à|greater than or equal to
at most|no greater than|a maximum of|au plus|como máximo|no máximo|a lo sumo|höchstens|menor o igual a|menor ou igual a|inferior ou igual a|inférieure ou égale à|less than or equal to
below|por debajo de|por debajo del|menor de|menor que|inferior a|inférieur à|inférieure à|en dessous de|unter|menos de|moins de|weniger als|jünger als
above|acima de|por encima de|por encima del|mayor de|mayor que|maior que|superior a|supérieur à|supérieure à|au-dessus de|über|más de|mais de|plus de|mehr als|älter als
or more|o más|ou mais
or less|o menos|ou menos
latest|most recently recorded|le plus récent|la plus récente|dernier|dernière|último|última|letzten|zuletzt|neueste|neuesten|neuester|neuestes|jüngste|jüngsten
never|nunca|jamais|nie|niemals|kabhi nahi|kabhi nahin
without|ohne|sans|sin|bina
first|initial|primera|primer|première|premier|primeira|primeiro|ersten|erste|erstmals|pehli|pehle baar
after|estritamente após|strictement après|después de|después del|após|depois de|après|nach|ke baad
before|antes de|antes del|avant|vor|se pehle
within|no período de|dentro de|dentro dos|innerhalb von|innerhalb|dans les
days|días|dias|jours|tagen|tage|din
years|años|ans|anos|jahren|jahre|saal
high|élevé|erhöht|erhöhte|erhöhten|hohen|hoher
currently|aktuell|derzeit|momentan|actualmente|actuellement|atualmente|abhi
recorded|documented|documentada|registrada|registrado|documentado|dokumentiert|verzeichnet|enregistré|enregistrée
prescribed|verschrieben|recetado|recetada|prescrita|prescrito|prescrit|prescrite
prescriptions|prescrições|prescripciones
prescription|prescripción|prescrição|receta|ordonnance|verordnung|verschreibung
diagnosis|diagnóstico|diagnostic|diagnose
reading|medición|medição|mesure|messung|wert|valor|valeur|resultado|résultat
records|dossiers|einträge|diagnosen|diagnostics
Atrial fibrillation|a fib|a. fib|fibrilación atrial|fibrilação auricular|fibrillation atriale|vorhof-flimmern
Chronic congestive heart failure|chronic congestive heart failure|chf|congestive heart failure|insuficiencia cardiaca congestiva|insuficiencia cardíaca congestiva|insuficiência cardíaca congestiva|insuficiência cardiaca congestiva|insuffisance cardiaque congestive|kongestive herzinsuffizienz|chronische herzinsuffizienz
Clopidogrel|plavix
Warfarin|warfarina|varfarina|warfarine|coumadin
Albuterol|albutérol|salbutamol
Heart attack|infarctus myocardique|infarto agudo de miocardio|ataque al corazón
Stroke|ictus cerebral|derrame
women with Type 2 diabetes|diabéticas
Type 2 diabetes|diabétiques|diabéticos|dm 2
women with Asthma|asmáticas
Asthma|asthmatiker|asthmatiques|asmáticos
Epilepsy|mirgi
heart rate|pulsfrequenz|fréquence cardiaque|frequência cardíaca|frecuencia cardíaca
prescriptions|ordonnances|verordnungen|verschreibungen|recetas|rxs
prescribed|prescribe|recetaron|prescrita a|receitaram|receitado|receitada
diagnosed|diagnosticaron|diagnosticar|diagnostiqué|diagnostiziertem|diagnostizierter|diagnostiziertes|diagnose hui|dx'd
diagnosis|diag|diagnostico|diagnóstica|diagnostik
boys|niños
girls|niñas
children|kids|enfants|crianças|kinder|bachche
patients|ptes|pac|pacs|patientes et patients|patients et patientes|gente
how many patients|wie viele pat.|wie viele pat|wieviele pat.|wieviele patienten|qts pacientes|qtd de pacientes|qtd pacientes|quantos pts|combien de pts|combien de pat.|cuántos pts|cuantos pts
how many|wieviele|wie viel|cuantos|cuantas|cuántos de|cuantas de|qts|qtos|qtas|qtde|combien|kitno|kitney|kitnay|kitne log|kitno ko
count|cuenta|cuentas|contar|compta|conta|contagem|compte|comptes|compter|zählen|anzahl|sankhya
please count|tu comptes|tu peux compter|peux-tu compter|peux tu compter|puedes contar|me cuentas|me conta|conta pra mim|conta para mim|me passa|me diz|tu peux checker|tu peux me dire|tu me dis|tu me sors|tu m'envoies|kannst du zählen|kannst du mir sagen
please|porfa|por favor|s'il te plaît|stp|svp|s'il vous plaît|por gentileza|bitte|pls|plz|yaar|oye|vite fait|rapidinho|sem tempo aqui|oups|me urge|me urgee|se puder|bata do
quick|rápido|rápida|rapido|rapidement|kurz|schnell|mal kurz|kurze frage|pregunta rápida|petite question|dúvida rápida
need|besoin de|besoin du|j'ai besoin de|j'ai besoin du|preciso de|preciso do|necesito|ich brauche
number of|número de|nombre de|total de|nº de|quantidade de|la cantidad de|el número de|o número de|número da|número do
for the study|pour mon tableau|pour une étude|para un estudio|para um estudo|für eine studie
either|entweder|soit|cualquiera de
but|aber|pero|mas|lekin|magar
never|n'ont jamais|n'a jamais|n'ayant jamais|keine|keinen|kein|never ever|nahi hua|nahi hui|nahi mila|nahi mili|nahin mila|nhi mila|nhi mili
without|sem uso de|sem prescrição de
any date|any dates|at any dates|on any dates|regardless of dates|regardless of the dates|regardless of date|no matter when|en cualquier fecha|sin importar la fecha|sin importar las fechas|independientemente de la fecha|em qualquer data|em quaisquer datas|independente da data|independentemente da data|sem importar a data|peu importe les dates|peu importe la date|quelle que soit la date|unabhängig vom datum|egal wann|egal welches datum|irgendwann|kisi bhi date pe|kisi bhi date par
both|los dos|ambos|ambas|tanto|dono|beide|beides
at least|mind.|min. de|kam se kum|atleast|no less than
at most|not above|not over|no higher than|not greater than|no more than|not more than|no mayor de|hasta un máximo de|maximal|au maximum|máximo de
at least|not below|not under|not less than|no lower than|no menor de
under|before the age of|before age|under age|younger than age|less than age|antes de cumplir|avant l'âge de|menores de
older|más años|ältere|plus âgés
or older|o mayores|o mayor|ou mais velhos|ou mais de idade|ou plus âgés|oder älter|ya adhik
years|yr|yrs|jahre alt
months|mos|mths|meses|mois|monate|monaten|mahine|maheene
days|dinon
weeks|semanas|semaines|wochen|hafte
times|veces|fois|vezes|baar|bar
twice|two times|2x|dos veces|deux fois|zweimal|zwei mal|2-mal|duas vezes|do baar|2 baar
at least twice|twice at least
within|dentro de los|en los|nos primeiros|en un plazo de|no prazo de|innerhalb der|within the next
after|strictly after|estrictamente después de|estrictamente posteriores a|strictement après la|suivant strictement|estritamente depois da|estritamente após a|estritamente posteriores à|strikt nach|après le|después de su|tras su|depois da|após a
before|antes de su|antes do|antes da|avant le|avant leur|vor ihrer|vor ihrem|vor seiner|vor seinem
first|1st|pehela|pehle wale|erstem|erstmalig|primeira vez|pela primeira vez|por primera vez|pour la première fois|zum ersten mal
latest|aktuellsten|aktuellster|letztes|jüngster|sabse aakhri
above|maior do que|superior à
below|abaixo de|abaixo do|unterhalb von
at|au moment de|au moment du|en el momento de|al momento de|no momento do|no momento da|zum zeitpunkt der|zum zeitpunkt des|ke time
reading|exame|messwert|testwert
please|kannst du|könntest du|hey there|real quick|quick question|quick q|preciso saber|me fala|só pra saber|dis-moi|dites-moi|tu peux|me puedes decir|puedes decirme|me dices|me pueden decir|zara batao
women|mahila|auratein|weibliche patienten|weibliche patientinnen
diagnosed|diagnostiquée|diagnosticada|diagnosticado
never|nie zuvor|nunca foram|nunca foi|nie bekommen|jamais eu
any date|fecha cualquiera|egal zu welchem zeitpunkt|egal an welchem datum|em qualquer momento|peu importe quand
twice|2 vezes|2 veces|2 fois|2 mal|do bar
prescribed|prescribió|prescreveu
but|porém|però|par kabhi
first|pehli bar
so|that is|i.e.|i.e|that means|equivalent to
only|juste|solamente|apenas|nur|sirf
how many|t'en as combien|y'en a combien|il y en a combien|ça fait combien|combien y a-t-il|ça donne combien|t'en comptes combien|cuántos hay|cuántas hay|quantos são|quantos tem|wie viele davon|wieviel|kitne hai|kitna hai|kitne hain
count|anzahl der|nombre total|le nombre|número total|o total|gesamtzahl
please|désolé|désolée|pardon|sorry|sory|bitte mal|rapidito|vite|rapidin|rapida|pfv|plis|plss|jaldi batao|jaldi|ptit typo|petite faute|q pls
quick|kurz mal|quick check|frage|pregunta|dúvida|duvida
patients|those patients|aise patients|aise pts|aisi patients|aise mareez|ceux|kranke
have|haben wir|tem|hayan|tiveram
were|waren|hue hon
prescribed|prescrire|verschrieben gekriegt|verschrieben worden|reçu une ordonnance de|se sont fait prescrire|auf rezept|rx'd
lab|labo|laboratório|laboratorio|laborwerte|exames
both|les deux|as duas|os dois
and|y también|e também|et aussi|und auch|und zwar|quanto de
above|au dessus de|por cima de|au-dessus du|au dessus du|supérieure au|mais que|mayor a|höher als
at most|até no máximo|como mucho|pas plus de
below|en dessous du|menor a|menor do que|inférieure au|unterhalb
under|vor dem alter von|antes de los
before|bevor|antes de que|avant que|antes que|zuvor
after|estrictamente despues de su|estrictamente después de su|estrictamente despues de|estritamente depois de|despues de|apres|nachdem|posterior a
any date|any dates are fine|any date is fine|either date|any dates ok|any dates fine|any point|at any point|da igual la fecha|indistintamente de la fecha|en cualquier momento|cualquier fecha|toutes dates confondues|egal zu welcher zeit|zu irgendeinem zeitpunkt|em qualquer época|qualquer data|qualquer momento|em qualquer dia|kabhi bhi
in|dans|en el|en la|no exame
a|'ne|'nen
children|child|children|pediatric patients|paediatric patients|bachchon|pediatric|paediatric
minimum|minimum de
for a study|for a paper|for research|for our study|para un informe
at least twice|2 times or more|2 or more times|twice or more times|twice minimum|minimum twice|mindestens zweimal|au moins deux fois|al menos dos veces|pelo menos duas vezes|kam se kam do baar
patients|pt population|patient population|cohort members
how many women|cuántas pacientes|cuantas pacientes|quantas pacientes|cuántas de las pacientes|cuantas de las pacientes|quantas das pacientes
women|las pacientes|as pacientes|celles qui|celles|patientinnen
patients|patient:innen|patientinnen und patienten|patienten und patientinnen
please count|tu me comptes|zähl mal|zaehl mal|zähle|zähl|consegue ver|consegue contar|conta aí|gin do|count bhejo|gin ke batao
please|sem pontuação|foi mal|no celular|correria|jaldi se|batayen|bataye|bataiye|bata dena|bhejo|dis moi|vite stp|quand tu peux
quick|fix bitte|auf die schnelle|kurz bitte|vite svp|bem rápido|rapidão
need|brauch|brauche
for the study|für die auswertung|für eine auswertung|für meine auswertung|pour mon étude|para a pesquisa|para o estudo
after|ausschließlich nach|streng nach|exatamente após
LDL|ldl-cholestérol|ldl de colesterol|colesterol ldl|ldl colesterol|ldl-cholesterin|ldl cholestérol
HDL|hdl-cholestérol|hdl de colesterol|colesterol hdl|hdl colesterol|hdl-cholesterin|hdl cholestérol
Hemoglobin|hämoglobinwert|hämoglobinwerte|taux d'hémoglobine
lab|exame laboratorial|laboratorial|im labor|laborwert|valor laboratorial
latest|sabse naya|sabse nayi|zuletzt gemessener|letztem|letzter|letzte|última leitura|último resultado
at least|igual ou superior a|igual o superior a|mayor o igual que|supérieur ou égal à
at most|igual ou inferior a|igual o inferior a|menor o igual que|inférieur ou égal à
first|primeiríssima|primeiríssimo|première fois|allerersten|allererste|allererster
or more|ya usse zyada|ya usse jyada|ya usse adhik|ya zyada|ya jyada
patients|aise log|jin mareezon|jin marizon
whose|jinka|jinki|jinke
all|alle
their|ihre|ihrem|ihren|ihrer|seinem|seiner|unke
were|hue|huye
was|hatte
have|avoir
any date|koi bhi date ho|dates koi bhi hon
a|uma
which|cual
here|hier
from|aus|vom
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
# Keep longer clinical phrases intact (including strengths and specimen
# type). A partial translation could change a filter or leave a number.
for spelling, selector in SPELLINGS.items():
    if spelling not in NAMES:
        FORMS[spelling] = SPOKEN[selector]
    if selector[0] == "lab" and spelling.startswith("automated "):
        # Accept a matching expansion of an abbreviation only for the
        # same reviewed method. Do not consume another test or qualifier.
        abbr = spelling.removeprefix("automated ")
        if abbr.isalpha() and len(abbr) <= 5:
            for other, target in SPELLINGS.items():
                if (
                    target == selector
                    and other.startswith("automated ")
                    and len(other) > len(spelling)
                ):
                    expansion = other.removeprefix("automated ")
                    FORMS[f"{spelling} ({expansion})"] = SPOKEN[selector]
    # An exact product gloss repeats the reviewed ingredients. Keep its
    # full source span. A partial list, a different drug or an instruction
    # in parentheses must still pass through ordinary screening.
    if selector[0] == "product":
        # Prescription form plurals still specify the same product.
        # In particular a combination tablet is not two prescriptions.
        if spelling.endswith(
            (" tablet", " capsule", " syringe", " vial", " patch", " injection")
        ):
            plural = spelling + ("es" if spelling.endswith("patch") else "s")
            if plural not in SPELLINGS and plural not in NAMES:
                FORMS.setdefault(plural, SPOKEN[selector])
        formula = DRUGS[selector[1]]
        for separator in ("+", " + ", "/", " / "):
            gloss = spelling + " (" + formula.replace("+", separator) + ")"
            FORMS[gloss] = SPOKEN[selector]
for name in NAMES:
    if " " in name:
        FORMS.setdefault(name, name)
# German compound prescriptions retain the ingredient as a separate
# reviewed concept instead of adding every possible concatenation by hand.
for drug in (
    "metformin",
    "warfarin",
    "salbutamol",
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
# German event nouns can be attached to their concept.
for word in (
    "diabetes",
    "hypertonie",
    "asthma",
    "anämie",
    "epilepsie",
    "gicht",
    "schlaganfall",
    "herzinfarkt",
    "vorhofflimmern",
    "prädiabetes",
):
    for sep in ("", "-"):
        FORMS[word + sep + "diagnose"] = FORMS.get(word, word) + " diagnosis"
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
# Match the entire stage designation. Bare numbers and unlisted stages
# are never admitted on the strength of the word "stage".
for stage in (1, 2, 3):
    for name in ("ckd", "chronic kidney disease", "kidney disease"):
        for phrase in (
            f"stage {stage} {name}",
            f"{name} stage {stage}",
            f"{name}, stage {stage}",
        ):
            FORMS[phrase] = f"Chronic kidney disease stage {stage}"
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


def relative_event(match):
    # In "X ke pehle Y", the postposition belongs to X. A free-standing
    # pehle must never turn Y into the anchor on its own.
    term = match[1].lower()
    canonical = FORMS.get(term, term)
    if canonical.lower() not in NAMES:
        return match[0]
    relation = "after" if match[2].lower().endswith("baad") else "before"
    return f"{relation} first {canonical}"


def hindi_event(match):
    relation = "before" if match[3].lower().endswith("pehle") else "after"
    event = FORMS.get(match[1].casefold(), match[1])
    return f"{relation} first {event} {match[2]}"


REORDER = (
    # The component may follow the value. Keep its value, unit and
    # comparison together, with one highlight over the original phrase.
    (
        re.compile(
            r"\b(?:bp|blood pressure) ((?:(?:was|is) )?(?:above|below|over|under|at least|at most|[<>]=?)\s*\d{1,3}(?:\.\d+)?(?: mmHg)?) (systolic|diastolic)\b",
            re.IGNORECASE,
        ),
        lambda m: m[2].lower() + " blood pressure " + m[1],
    ),
    (
        re.compile(
            r"\b(?:pehle|pehli|pehla|first) (\w+) (diagnosis|prescription) (se pehle|ke (?:strictly )?baad)\b",
            re.IGNORECASE,
        ),
        hindi_event,
    ),
    (
        re.compile(
            r"(?<![\w.])(\d+(?:\.\d+)?)(%?) se (kam|zyada|jyada|adhik)\b", re.IGNORECASE
        ),
        lambda m: ("below " if m[3].lower() == "kam" else "above ") + m[1] + m[2],
    ),
    (
        re.compile(r"\b(\d+) (din|days) ke (?:andar|andhar)\b", re.IGNORECASE),
        lambda m: "within " + m[1] + " days",
    ),
    (
        re.compile(r"\baté (\d+) dias\b", re.IGNORECASE),
        lambda m: "within " + m[1] + " days",
    ),
    (
        re.compile(r"\b(\w+) (ke pehle|se pehle|ke baad)\b", re.IGNORECASE),
        relative_event,
    ),
    (
        re.compile(r"\bpehle (?=\w+ (?:diagnosis|prescription)\b)", re.IGNORECASE),
        lambda m: "first ",
    ),
    (
        re.compile(
            r"\bnoch (?:keine|nicht) (\d{1,3})(?=\s*(?:jahre\b|[?.!]|$))", re.IGNORECASE
        ),
        lambda m: "under " + m[1],
    ),
    (
        re.compile(r"\bnos (\d+) dias\b", re.IGNORECASE),
        lambda m: "within " + m[1] + " days",
    ),
    (
        re.compile(r"\baté (\d+(?:\.\d+)?)(?![\d.]| dias\b)", re.IGNORECASE),
        lambda m: "at most " + m[1],
    ),
    (re.compile(r"\b(\d+)[ -]mal\b", re.IGNORECASE), lambda m: m[1] + " times"),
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
    # Postpositions bind to the preceding quantity or event in Hindi.
    # Keep each reordered phrase mapped to its entire source, including
    # the comparison. Numbers are locally preserved, never inferred.
    intro = INTRODUCTION.match(text)
    specials = [(0, intro.end(), "Please ")] if intro else []
    for pattern, replace in REORDER:
        for match in pattern.finditer(text):
            if not any(a < match.end() and match.start() < b for a, b, _ in specials):
                specials.append((match.start(), match.end(), replace(match)))
    # A clipped age belongs to a diagnosis, never a lab, date, duration
    # or identifier. Other shapes still require an explicit age reference.
    for m in re.finditer(
        r"\bbefore ([1-9]\d?)(?=[?!.,]*(?:$|\n)|, (?:how many|count)\b)",
        text,
        re.IGNORECASE,
    ):
        prefix = text[: m.start()].lower().rstrip()
        prefix = re.sub(r" (?:diagnosed|diagnosis|dx)$", "", prefix)
        if any(
            prefix.endswith(" " + name) or prefix == name for name in AGE_DIAGNOSES
        ) and not any(a < m.end() and m.start() < b for a, b, _ in specials):
            specials.append((m.start(), m.end(), "at age under " + m[1]))
    matches = [
        m
        for m in FORM.finditer(text)
        if not any(a < m.end() and m.start() < b for a, b, _ in specials)
    ]
    for m in SHORTHAND.finditer(text):
        if not any(parent.start() <= m.start() < parent.end() for parent in matches):
            matches.append(m)
    for match in matches:
        a, b = match.span()
        if any(x < b and a < y for x, y, _ in specials):
            continue
        value = {"M": "male", "F": "female"}.get(
            match[0], FORMS.get(match[0].casefold(), match[0])
        )
        specials.append((a, b, value))
    for a, b, value in sorted(specials):
        out.append(text[cursor:a])
        offsets.extend((i, i + 1) for i in range(cursor, a))
        out.append(value)
        offsets.extend([(a, b)] * len(value))
        cursor = b
    out.append(text[cursor:])
    offsets.extend((i, i + 1) for i in range(cursor, len(text)))
    return Surface("".join(out), offsets)
