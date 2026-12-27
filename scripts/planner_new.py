"""Forty more synthetic, directly answerable questions. No expected answers in prompts."""

from scripts.planner_eval import A1C, ASTHMA, BP, HB, INS, MET, Case, lab, required
from scripts.planner_forty import (
    ALB,
    AMOX,
    ASP,
    ATOR,
    BMI,
    DIABETES,
    GOUT,
    LDL,
    LIS,
    STROKE,
)

PNEUMONIA = {"diagnosis": "233604007"}
NAP = {"drug": "naproxen"}
HEIGHT = "8302-2"
WEIGHT = "29463-7"
CASES = [
    Case("How many people are taking metformin?", required(MET)),
    Case("Any idea how many patients were prescribed naproxen?", required(NAP)),
    Case("Count women with pneumonia on record.", required(PNEUMONIA, sex="F")),
    Case(
        "Count patients diagnosed with abnormal gait.",
        required({"diagnosis": "22325002"}),
    ),
    Case(
        "How many have chronic intractable migraine without aura?",
        required({"diagnosis": "124171000119105"}),
    ),
    Case(
        "How many have a platelet mean volume test on file?",
        required({"lab": "32623-1"}),
    ),
    Case("How many were given Humalog?", required({"product": "865098"})),
    Case(
        "Count everyone who got ibuprofen and prednisone.",
        required({"drug": "ibuprofen"}, {"drug": "prednisone"}),
    ),
    Case(
        "How many patients were taller than 6 feet?",
        required(lab(HEIGHT, ">", "182.88")),
    ),
    Case(
        "Count women with height at least 64 inches.",
        required(lab(HEIGHT, ">=", "162.56"), sex="F"),
    ),
    Case(
        "How many had a recorded height below 1.65 m?", required(lab(HEIGHT, "<", 165))
    ),
    Case(
        "Count men who weighed over 160 pounds.",
        required(lab(WEIGHT, ">", "72.5747792"), sex="M"),
    ),
    Case("Count patients with hemoglobin below 120 g/L.", required(lab(HB, "<", 12))),
    Case("How many had a temperature above 104 °F?", required(lab("8310-5", ">", 40))),
    Case(
        "How many had glucose at least 1110 mg/L?", required(lab("2339-0", ">=", 111))
    ),
    Case(
        "How many people had an HbA1c above 48 mmol/mol?",
        required(lab(A1C, ">", "6.54304")),
    ),
    Case(
        "How many had a systolic BP of 140 mmHg or higher?",
        required(lab("8480-6", ">=", 140)),
    ),
    Case(
        "Count patients with triglycerides under 150 mg/dL and HDL over 40 mg/dL.",
        required(lab("2571-8", "<", 150), lab("2085-9", ">", 40)),
    ),
    Case("How many have an LDL of 130 mg/dL or less?", required(lab(LDL, "<=", 130))),
    Case(
        "Count people whose most recent BMI was at least 27.5.",
        required(lab(BMI, ">=", "27.5", latest=True)),
    ),
    Case(
        "Count anyone with asthma or gout who was also prescribed aspirin.",
        required(ASP, any=[ASTHMA, GOUT]),
    ),
    Case(
        "Count men without asthma who have hypertension.",
        required({**ASTHMA, "exclude": True}, BP, sex="M"),
    ),
    Case(
        "How many patients diagnosed with pneumonia had no recorded amoxicillin?",
        required(PNEUMONIA, {**AMOX, "exclude": True}),
    ),
    Case(
        "How many women took lisinopril but never metformin?",
        required(LIS, {**MET, "exclude": True}, sex="F"),
    ),
    Case(
        "Count patients with diabetes who received either aspirin or naproxen.",
        required(DIABETES, any=[ASP, NAP]),
    ),
    Case(
        "Count anyone with at least three insulin prescriptions.",
        required({**INS, "min_count": 3}),
    ),
    Case(
        "How many patients had a BMI over 30 at least twice?",
        required(lab(BMI, ">", 30, min_count=2)),
    ),
    Case(
        "How many women had both an HbA1c and a hemoglobin test?",
        required({"lab": A1C}, {"lab": HB}, sex="F"),
    ),
    Case(
        "How many were at least 65 years old at first diagnosis of pneumonia?",
        {"anchor": PNEUMONIA, "min_age": 65},
    ),
    Case(
        "Count men aged 30 to 55 at their first metformin prescription.",
        {"anchor": MET, "min_age": 30, "max_age": 55, "sex": "M"},
    ),
    Case(
        "Count people over 18 at their first height measurement.",
        {"anchor": {"lab": HEIGHT}, "min_age": 19},
    ),
    Case(
        "Count women under 50 at first stroke who also had gout.",
        required(GOUT, anchor=STROKE, sex="F", max_age=49),
    ),
    Case(
        "How many had asthma prior to their first albuterol prescription?",
        required({**ASTHMA, "when": "before"}, anchor=ALB),
    ),
    Case(
        "How many had pneumonia on the same day as their first amoxicillin prescription?",
        required({**PNEUMONIA, "when": "same"}, anchor=AMOX),
    ),
    Case(
        "Count men who got insulin on or after their first metformin prescription.",
        required({**INS, "when": "on_or_after"}, sex="M", anchor=MET),
    ),
    Case(
        "How many received aspirin within two weeks after their first stroke?",
        required({**ASP, "when": "after", "within_days": 14}, anchor=STROKE),
    ),
    Case(
        "Count patients with glucose above 140 mg/dL in the 7 days before starting insulin.",
        required(lab("2339-0", ">", 140, when="before", within_days=7), anchor=INS),
    ),
    Case(
        "How many women had their latest LDL after first taking atorvastatin below 100 mg/dL?",
        required(lab(LDL, "<", 100, latest=True, when="after"), anchor=ATOR, sex="F"),
    ),
    Case(
        "How many had at least two HbA1c tests above 7% within 90 days after starting metformin?",
        required(
            lab(A1C, ">", 7, min_count=2, when="after", within_days=90), anchor=MET
        ),
    ),
    Case(
        "Count patients who were adults when they first started metformin, had type 2 diabetes at any time and had HbA1c above 5.7% on a later day.",
        required(DIABETES, lab(A1C, ">", "5.7", when="after"), anchor=MET, min_age=18),
    ),
]
