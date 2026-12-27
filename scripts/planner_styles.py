"""Synthetic questions for conversational style, ambiguity boundaries and language coverage."""

from scripts.planner_eval import A1C, ANEMIA, ASTHMA, BP, INS, MET, Case, lab, required
from scripts.planner_forty import ASP, BMI, DIABETES, GOUT, LDL, STROKE

CASES = [
    Case(
        "How many patients heavier than 250 pounds have type 2 diabetes?",
        required(lab("29463-7", ">", "113.3980925"), DIABETES),
    ),
    Case(
        "How many people got their first hypertension diagnosis before they turned 45?",
        {"anchor": BP, "max_age": 44},
    ),
    Case(
        "How many patients were 80+ at their first Alzheimer's diagnosis?",
        {"anchor": {"diagnosis": "26929004"}, "min_age": 80},
    ),
    Case(
        "Count the men with a neoplasm of the prostate whose PSA was above 4 at any time.",
        required({"diagnosis": "126906006"}, lab("2857-1", ">", 4), sex="M"),
    ),
    Case("Wie viele Männer haben Gicht?", required(GOUT, sex="M")),
    Case("Quantos pacientes tomaram metformina e insulina?", required(MET, INS)),
    Case(
        "¿Cuántas mujeres tienen diabetes sin hipertensión?",
        required(DIABETES, dict(BP, exclude=True), sex="F"),
    ),
    Case("Combien de femmes ont pris de la metformine ?", required(MET, sex="F")),
    Case("Kitne logon ko diabetes hai?", required(DIABETES)),
    Case("Kitni mahilaon ne insulin liya?", required(INS, sex="F")),
    Case("PSA > 4, men only. Count?", required(lab("2857-1", ">", 4), sex="M")),
    Case("Women on metformin — how many?", required(MET, sex="F")),
    Case(
        "Glucose reached or exceeded 126 mg/dL. How many women?",
        required(lab("2339-0", ">=", 126), sex="F"),
    ),
    Case(
        "Of those with gout, how many were never prescribed insulin or metformin?",
        required(GOUT, dict(INS, exclude=True), dict(MET, exclude=True)),
    ),
    Case("How many had an HbA1c equal to or below 7%?", required(lab(A1C, "<=", 7))),
    Case(
        "Tally people who had a stroke following their first aspirin prescription.",
        required(dict(STROKE, when="after"), anchor=ASP),
    ),
    Case("At first stroke, how many were 65+?", {"anchor": STROKE, "min_age": 65}),
    Case("T2DM and metformin. Patient count please.", required(DIABETES, MET)),
    Case("How many were treated with insulin?", required(INS)),
    Case(
        "Among people with anemia, how many also had asthma?", required(ANEMIA, ASTHMA)
    ),
    Case(
        "No gout, no asthma. How many people?",
        required(dict(GOUT, exclude=True), dict(ASTHMA, exclude=True)),
    ),
    Case(
        "How many took aspirin before their first stroke?",
        required(dict(ASP, when="before"), anchor=STROKE),
    ),
    Case(
        "Count people whose LDL was over 110 mg/dL and glucose under 110 mg/dL.",
        required(lab(LDL, ">", 110), lab("2339-0", "<", 110)),
    ),
    Case("Men with BMI at or above 30?", required(lab(BMI, ">=", 30), sex="M")),
    Case("Wie viele Frauen haben Asthma?", required(ASTHMA, sex="F")),
    Case("Wie viele Patienten nehmen Metformin?", required(MET)),
    Case("Quantos homens tomaram insulina?", required(INS, sex="M")),
    Case("Quantas mulheres têm diabetes?", required(DIABETES, sex="F")),
    Case("¿Cuántos hombres tienen gota?", required(GOUT, sex="M")),
    Case("¿Cuántos pacientes tomaron insulina y metformina?", required(INS, MET)),
    Case("Combien de patients ont de l'asthme ?", required(ASTHMA)),
    Case("Combien d'hommes ont pris de l'insuline ?", required(INS, sex="M")),
    Case("Kitne purushon ko asthma hai?", required(ASTHMA, sex="M")),
    Case("Kitne logon ne metformin aur insulin li?", required(MET, INS)),
    Case(
        "Count patients with glucose at or above 105 mg/dL.",
        required(lab("2339-0", ">=", 105)),
    ),
    Case(
        "First insulin use before turning 21 — how many people?",
        {"anchor": INS, "max_age": 20},
    ),
    Case(
        "Among the women, who had either asthma or gout? Count only.",
        {"any": [ASTHMA, GOUT], "sex": "F"},
    ),
    Case(
        "Count those weighing less than 90 kilograms.",
        required(lab("29463-7", "<", 90)),
    ),
    Case("Patients with a history of cerebrovascular accident?", required(STROKE)),
    Case(
        "How many took insulin at least twice within two months after first taking metformin?",
        required(dict(INS, min_count=2, when="after", within_days=60), anchor=MET),
    ),
]
