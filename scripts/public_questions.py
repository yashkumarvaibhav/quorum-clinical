"""Fifty visitor questions against the local TLS fixture. No model calls."""

import ssl
import time
from collections import Counter

import httpx

from quorum.plan import BRIEF


def questions():
    diabetes, pre, pressure, lipid, obesity, asthma, thyroid, anemia = [
        {"diagnosis": c}
        for c in [
            "44054006",
            "15777000",
            "59621000",
            "55822004",
            "162864005",
            "195967001",
            "83664006",
            "271737000",
        ]
    ]
    met, insulin, lis, statin, alb, lev = [
        {"drug": name}
        for name in [
            "metformin",
            "insulin",
            "lisinopril",
            "atorvastatin",
            "albuterol",
            "levothyroxine",
        ]
    ]
    a1c = {"lab": "4548-4"}
    sys = {"lab": "8480-6"}
    glucose = {"lab": "2339-0"}
    bmi = {"lab": "39156-5"}
    cholesterol = {"lab": "2093-3"}

    def above(value):
        return dict(a1c, op=">", value=value, unit="%")

    def standard(value):
        return dict(BRIEF, all=[diabetes, dict(above(value), when="after")])

    def both(*events, **filters):
        return dict(all=list(events), **filters)

    return {
        "Type 2 diabetes": both(diabetes),
        "Prediabetes": both(pre),
        "Hypertension": both(pressure),
        "Hyperlipidemia": both(lipid),
        "Obesity diagnosis": both(obesity),
        "Asthma": both(asthma),
        "Atrophic hypothyroidism": both(thyroid),
        "Anemia": both(anemia),
        "Women": {"sex": "F"},
        "Men with asthma": both(asthma, sex="M"),
        "Metformin": both(met),
        "Insulin": both(insulin),
        "Lisinopril": both(lis),
        "Atorvastatin": both(statin),
        "Albuterol": both(alb),
        "Levothyroxine": both(lev),
        "A recorded HbA1c": both(a1c),
        "Glucose above 120": both(dict(glucose, op=">", value=120, unit="mg/dL")),
        "BMI at least 30": both(dict(bmi, op=">=", value=30, unit="kg/m2")),
        "Systolic over 140": both(dict(sys, op=">", value=140, unit="mm[Hg]")),
        "Diastolic at least 90": both(
            {"lab": "8462-4", "op": ">=", "value": 90, "unit": "mm[Hg]"}
        ),
        "Cholesterol over 200": both(
            dict(cholesterol, op=">", value=200, unit="mg/dL")
        ),
        "HbA1c over 6.5%": both(above("6.5")),
        "HbA1c over 7%": both(above(7)),
        "HbA1c over 8%": both(above(8)),
        "HbA1c between 5.7 and 6.4%": both(
            dict(above("5.7"), op=">=", upper_op="<=", upper_value="6.4")
        ),
        "At least two HbA1c days": both(dict(a1c, min_count=2, distinct_days=True)),
        "At least three metformin prescriptions": both(dict(met, min_count=3)),
        "Diabetes with hypertension": both(diabetes, pressure),
        "Diabetes and obesity": both(diabetes, obesity),
        "Asthma and albuterol": both(asthma, alb),
        "Hypertension with lisinopril": both(pressure, lis),
        "Hypertension without lisinopril": both(pressure, dict(lis, exclude=True)),
        "Diabetes without insulin": both(diabetes, dict(insulin, exclude=True)),
        "Diabetes without metformin": both(diabetes, dict(met, exclude=True)),
        "Insulin or metformin": {"any": [insulin, met]},
        "Hypertension or high lipids": {"any": [pressure, lipid]},
        "Both insulin and metformin": both(insulin, met),
        "Women on metformin": both(met, sex="F"),
        "Men on lisinopril": both(lis, sex="M"),
        "Adults at first insulin": {"anchor": insulin, "min_age": 18},
        "Under 50 at first metformin": {"anchor": met, "max_age": 49},
        "65 or older at first hypertension diagnosis": {
            "anchor": pressure,
            "min_age": 65,
        },
        "HbA1c after first metformin": both(dict(a1c, when="after"), anchor=met),
        "Glucose within 180 days after first metformin": both(
            dict(glucose, when="after", within_days=180), anchor=met
        ),
        "First systolic after lisinopril below 140": both(
            dict(sys, when="after", first=True, op="<", value=140, unit="mm[Hg]"),
            anchor=lis,
        ),
        "Latest HbA1c above 7%": both(dict(above(7), latest=True)),
        "Adults at first metformin with diabetes and later HbA1c above 5.7%": BRIEF,
        "Same at 5.8%": standard("5.8"),
        "Same at 9%": standard(9),
    }


def fixture():
    ca = ssl.create_default_context(cafile=".quorum/server-test/test-ca.crt")
    return httpx.Client(
        base_url="https://127.0.0.1:44483",
        headers={"Origin": "https://tour.test", "Host": "tour.test"},
        event_hooks={
            "request": [lambda r: r.extensions.update(sni_hostname="tour.test")]
        },
        timeout=35,
        verify=ca,
        trust_env=False,
    )


def check_refusal(result):
    assert set(result) == {"status", "reason"} and result["status"] == "refused"
    assert result["reason"] in {
        "Privacy rules prevent release.",
        "Too close to another group.",
    }


def run(order):
    answers = {}
    with fixture() as client:
        client.post("/demo", json={"role": "researcher"}).raise_for_status()
        assert client.get("/history").raise_for_status().json()["items"] == []
        for name, plan in order:
            r = client.post("/questions", json=plan).raise_for_status().json()
            if r["status"] == "released":
                assert r["verified"] and r["count"] == r["recount"] >= 10
            else:
                check_refusal(r)
            answers[name] = r
        assert len(client.get("/history").raise_for_status().json()["items"]) == 50
        client.post("/logout", json={}).raise_for_status()
    return answers


if __name__ == "__main__":
    cases = questions()
    assert len(cases) == 50
    start = time.monotonic()
    first = run(cases.items())
    assert first == run(reversed(cases.items()))
    print(
        Counter(r["status"] for r in first.values()),
        "same in reverse order",
        round(time.monotonic() - start, 2),
        "s",
    )
    for name, result in first.items():
        if result["status"] == "refused":
            print("Withheld", name)
