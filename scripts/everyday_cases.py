"""Forty fresh synthetic count requests. Freeze the answer key before live trials."""

from scripts.planner_eval import A1C, ASTHMA, BP, HB, INS, MET, Case, lab, required

GOUT = {"diagnosis": "90560007"}
PNEUMONIA = {"diagnosis": "233604007"}
BONES = {"diagnosis": "64859006"}
ASPIRIN = {"drug": "aspirin"}
IBU = {"drug": "ibuprofen"}
WARFARIN = {"drug": "warfarin"}
AMLO = {"drug": "amlodipine"}
SIM = {"drug": "simvastatin"}

CASES = [
    # Everyday vocabulary, capitals and accented language
    Case("Roughly how many people in our sample have gout?", required(GOUT)),
    Case(
        "Has anyone ever been given amlodipine? Just the count please.", required(AMLO)
    ),
    Case("COUNT PATIENTS WITH PNEUMONIA", required(PNEUMONIA)),
    Case("¿Cuántas mujeres tienen asma?", required(ASTHMA, sex="F")),
    Case("Combien de patients ont reçu de la metformine ?", required(MET)),
    Case(
        "Among men, how many had a heart attack?",
        required({"diagnosis": "22298006"}, sex="M"),
    ),
    Case(
        "How many have a body height measurement on file?", required({"lab": "8302-2"})
    ),
    Case(
        "Please count everyone diagnosed with osteoporosis who took aspirin.",
        required(BONES, ASPIRIN),
    ),
    # Groups and exclusions
    Case(
        "How many women got ibuprofen but never naproxen?",
        required(IBU, {"drug": "naproxen", "exclude": True}, sex="F"),
    ),
    Case(
        "Any records of people with either gout or asthma? Count patients only.",
        {"any": [GOUT, ASTHMA]},
    ),
    Case(
        "How many men took aspirin or warfarin?",
        {"sex": "M", "any": [ASPIRIN, WARFARIN]},
    ),
    Case(
        "Count people with hypertension who received either lisinopril or amlodipine.",
        required(BP, any=[{"drug": "lisinopril"}, AMLO]),
    ),
    Case(
        "How many people had pneumonia without ever having asthma?",
        required(PNEUMONIA, {**ASTHMA, "exclude": True}),
    ),
    Case(
        "Of those on simvastatin, how many also took metformin and insulin?",
        required(SIM, MET, INS),
    ),
    Case(
        "How many patients were prescribed warfarin at least three times?",
        required({**WARFARIN, "min_count": 3}),
    ),
    Case(
        "Count women who have at least two diagnoses of pneumonia.",
        required({**PNEUMONIA, "min_count": 2}, sex="F"),
    ),
    # Measurements
    Case("How many people weighed more than 85 kg?", required(lab("29463-7", ">", 85))),
    Case(
        "How many men have a BMI of 30 or higher?",
        required(lab("39156-5", ">=", 30), sex="M"),
    ),
    Case(
        "Count patients whose most recent HbA1c was below 6.5%.",
        required(lab(A1C, "<", 6.5, latest=True)),
    ),
    Case(
        "How many women had hemoglobin at or below 10.5 g/dL?",
        required(lab(HB, "<=", 10.5), sex="F"),
    ),
    Case(
        "Count people with systolic blood pressure over 145 mmHg.",
        required(lab("8480-6", ">", 145)),
    ),
    Case(
        "How many people had a creatinine reading above 1.3 mg/dL?",
        required(lab("38483-4", ">", 1.3)),
    ),
    Case(
        "How many had triglycerides of at least 180 and HDL under 45?",
        required(lab("2571-8", ">=", 180), lab("2085-9", "<", 45)),
    ),
    Case(
        "How many had glucose above 125 mg/dL on at least two tests?",
        required(lab("2339-0", ">", 125, min_count=2)),
    ),
    Case(
        "How many patients with asthma had oxygen saturation below 94%?",
        required(ASTHMA, lab("2708-6", "<", 94)),
    ),
    Case(
        "How many had a latest total cholesterol no higher than 190?",
        required(lab("2093-3", "<=", 190, latest=True)),
    ),
    # Age at a dated event
    Case(
        "How many were under 40 when first prescribed warfarin?",
        {"anchor": WARFARIN, "max_age": 39},
    ),
    Case(
        "Count men over 55 at their first aspirin prescription.",
        {"anchor": ASPIRIN, "sex": "M", "min_age": 56},
    ),
    Case(
        "How many women were 65 or older when first diagnosed with osteoporosis?",
        {"anchor": BONES, "min_age": 65, "sex": "F"},
    ),
    Case(
        "Count everyone who was first diagnosed with asthma before age 25.",
        {"anchor": ASTHMA, "max_age": 24},
    ),
    Case(
        "How many people were between 30 and 49 years old inclusive when they started amlodipine?",
        {"anchor": AMLO, "min_age": 30, "max_age": 49},
    ),
    Case(
        "How many adults at first insulin use also had gout?",
        required(GOUT, anchor=INS, min_age=18),
    ),
    Case(
        "Count women aged 50 and up at first simvastatin use who never took aspirin.",
        required({**ASPIRIN, "exclude": True}, sex="F", anchor=SIM, min_age=50),
    ),
    # Timing and combined filters
    Case(
        "How many got pneumonia before their first dose of ibuprofen?",
        required({**PNEUMONIA, "when": "before"}, anchor=IBU),
    ),
    Case(
        "Count patients given aspirin on the same day they first got warfarin.",
        required({**ASPIRIN, "when": "same"}, anchor=WARFARIN),
    ),
    Case(
        "How many had a glucose test in the two weeks after starting metformin?",
        required({"lab": "2339-0", "when": "after", "within_days": 14}, anchor=MET),
    ),
    Case(
        "How many men received insulin on or after their first diagnosis of type 2 diabetes?",
        required(
            {**INS, "when": "on_or_after"}, anchor={"diagnosis": "44054006"}, sex="M"
        ),
    ),
    Case(
        "How many women had an LDL over 140 in the 30 days before first taking simvastatin?",
        required(
            lab("18262-6", ">", 140, when="before", within_days=30), sex="F", anchor=SIM
        ),
    ),
    Case(
        "Count patients with hypertension whose weight was at least 80 kg after starting amlodipine.",
        required(BP, lab("29463-7", ">=", 80, when="after"), anchor=AMLO),
    ),
    Case(
        "How many men under 60 at first metformin use had at least two HbA1c tests above 8% within 90 days after that?",
        required(
            lab(A1C, ">", 8, min_count=2, when="after", within_days=90),
            sex="M",
            max_age=59,
            anchor=MET,
        ),
    ),
]
