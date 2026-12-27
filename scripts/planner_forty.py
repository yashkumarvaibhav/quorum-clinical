"""Independent synthetic questions and exact answers fixed before baseline."""

from scripts.planner_eval import A1C, ASTHMA, BP, HB, INS, MET, Case, lab, required

STROKE = {"diagnosis": "230690007"}
EPILEPSY = {"diagnosis": "84757009"}
PRE = {"diagnosis": "15777000"}
GOUT = {"diagnosis": "90560007"}
DIABETES = {"diagnosis": "44054006"}
AMOX = {"drug": "amoxicillin"}
ATOR = {"drug": "atorvastatin"}
ASP = {"drug": "aspirin"}
LIS = {"drug": "lisinopril"}
ALB = {"drug": "albuterol"}
LDL = "18262-6"
BMI = "39156-5"

CASES = [
    # Everyday introductions, spelling and capitalization.
    Case("Could you tell me how many people have epilepsy?", required(EPILEPSY)),
    Case("ANY IDEA HOW MANY WERE GIVEN AMOXICILLIN?", required(AMOX)),
    Case("In this group, how many men have prediabetes?", required(PRE, sex="M")),
    Case("What’s the count for women who had a stroke?", required(STROKE, sex="F")),
    Case("¿Cuántos pacientes tienen diabetes?", required(DIABETES)),
    Case("How Many People Were Prescribed Atorvastatin?", required(ATOR)),
    Case("Do we know how many had their height checked?", required({"lab": "8302-2"})),
    Case("How many patients in the study have high blood pressure?", required(BP)),
    # Combinations, alternatives and exclusions.
    Case(
        "How many women with gout also have diabetes?",
        required(GOUT, DIABETES, sex="F"),
    ),
    Case(
        "Count everyone with a stroke but no hypertension.",
        required(STROKE, {**BP, "exclude": True}),
    ),
    Case("How many have either epilepsy or asthma?", {"any": [EPILEPSY, ASTHMA]}),
    Case(
        "Among women with asthma, how many got albuterol or amoxicillin?",
        required(ASTHMA, any=[ALB, AMOX], sex="F"),
    ),
    Case(
        "How many men have taken both aspirin and atorvastatin?",
        required(ASP, ATOR, sex="M"),
    ),
    Case(
        "How many people with diabetes were never given insulin?",
        required(DIABETES, {**INS, "exclude": True}),
    ),
    Case(
        "Count people with prediabetes who took metformin but not lisinopril.",
        required(PRE, MET, {**LIS, "exclude": True}),
    ),
    Case(
        "How many people got amoxicillin at least twice?",
        required({**AMOX, "min_count": 2}),
    ),
    # Labs and repetition.
    Case("How many had a BMI over 32?", required(lab(BMI, ">", 32))),
    Case(
        "For how many men was the last LDL below 100 mg/dL?",
        required(lab(LDL, "<", 100, latest=True), sex="M"),
    ),
    Case(
        "How many people had a blood sugar reading of at least 150 mg/dL?",
        required(lab("2339-0", ">=", 150)),
    ),
    Case(
        "How many women had an A1c of 7.5% or more?",
        required(lab(A1C, ">=", 7.5), sex="F"),
    ),
    Case(
        "Count people whose hemoglobin was exactly 13 g/dL.", required(lab(HB, "=", 13))
    ),
    Case(
        "How many had a diastolic blood pressure above 90 mmHg?",
        required(lab("8462-4", ">", 90)),
    ),
    Case(
        "How many have HDL below 50 and LDL above 120?",
        required(lab("2085-9", "<", 50), lab(LDL, ">", 120)),
    ),
    Case(
        "How many had at least two triglycerides tests?",
        required({"lab": "2571-8", "min_count": 2}),
    ),
    Case(
        "How many had HbA1c above 8% at least three times?",
        required(lab(A1C, ">", 8, min_count=3)),
    ),
    Case(
        "How many women with hypertension had a most recent weight under 70 kg?",
        required(BP, lab("29463-7", "<", 70, latest=True), sex="F"),
    ),
    # Age is measured at the first event.
    Case(
        "How many men were under 40 when they started atorvastatin?",
        {"anchor": ATOR, "sex": "M", "max_age": 39},
    ),
    Case(
        "Count anyone who was first diagnosed with epilepsy under 18.",
        {"anchor": EPILEPSY, "max_age": 17},
    ),
    Case(
        "How many people were 50 or older at their first stroke?",
        {"anchor": STROKE, "min_age": 50},
    ),
    Case(
        "How many were over 60 when first given lisinopril?",
        {"anchor": LIS, "min_age": 61},
    ),
    Case(
        "How many women were aged 25 to 44 at their first asthma diagnosis?",
        {"anchor": ASTHMA, "min_age": 25, "max_age": 44, "sex": "F"},
    ),
    Case(
        "How many were adults when they first took aspirin and also had gout?",
        required(GOUT, anchor=ASP, min_age=18),
    ),
    Case(
        "Count people younger than 35 at their first BMI test.",
        {"anchor": {"lab": BMI}, "max_age": 34},
    ),
    # Timing and combined criteria.
    Case(
        "How many had hypertension before their first stroke?",
        required({**BP, "when": "before"}, anchor=STROKE),
    ),
    Case(
        "How many people started on metformin and later took lisinopril?",
        required({**LIS, "when": "after"}, anchor=MET),
    ),
    Case(
        "Count men who had an HbA1c test the same day they started insulin.",
        required({"lab": A1C, "when": "same"}, anchor=INS, sex="M"),
    ),
    Case(
        "How many had LDL checked within 4 weeks after starting atorvastatin?",
        required({"lab": LDL, "when": "after", "within_days": 28}, anchor=ATOR),
    ),
    Case(
        "How many women had a stroke on or before their first aspirin prescription?",
        required({**STROKE, "when": "on_or_before"}, anchor=ASP, sex="F"),
    ),
    Case(
        "How many had a BMI above 30 in the 90 days before first taking metformin?",
        required(lab(BMI, ">", 30, when="before", within_days=90), anchor=MET),
    ),
    Case(
        "How many women over 45 at their first diabetes diagnosis had an A1c above 7% within 60 days after that?",
        required(
            lab(A1C, ">", 7, when="after", within_days=60),
            anchor=DIABETES,
            sex="F",
            min_age=46,
        ),
    ),
]
