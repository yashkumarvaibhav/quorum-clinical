from quorum.catalog import DIAGNOSES, DRUG_NAMES, LABS, search
from quorum.clean import product


def test_catalog():
    assert search("diabetes", "diagnosis")[0]["term"] == "44054006"
    assert search("Hb A1c", "lab")[0]["unit"] == "%"
    assert set(search("penicillin", "drug")[0]["ingredients"]) == {
        "penicillin g",
        "penicillin v",
    }
    assert search("Humalog")[0]["term"] == "865098"
    assert search("paracetamol")[0]["ingredients"] == ["acetaminophen"]
    assert search("fluticasone", "drug")[0]["ingredients"] == ["fluticasone propionate"]


def test_closed_labels():
    assert "PrivateCanary" not in str((LABS, DIAGNOSES, DRUG_NAMES))
    assert product("999999", "PrivateCanary insulin aspart")[-1] == "insulin aspart"
    assert product("999999", "PrivateCanary insulin pump")[0] == "aside"
    assert not search("PrivateCanary")


def test_common_names_before_single_products():
    for drug in ("metformin", "insulin", "simvastatin"):
        hits = search(drug)
        assert (hits[0]["kind"], hits[0]["term"]) == ("drug", drug)
        assert any(h["kind"] == "product" for h in hits[1:])
    assert search("type 2 diabetes")[0]["term"] == "44054006"
    assert search("hba1c")[0]["term"] == "4548-4"
    assert {h["term"] for h in search("blood pressure")[:2]} == {"8480-6", "8462-4"}
    assert search("860975")[0]["kind"] == "product"


def test_everyday_names():
    assert search("high blood pressure")[0]["term"] == "59621000"
    assert search("heart attack")[0]["term"] == "22298006"
    assert search("sugar", "diagnosis")[0]["term"] == "44054006"
    assert search("blood sugar")[0]["term"] == search("sugar")[0]["term"] == "2339-0"
    assert [x["term"] for x in search("BMI")][:2] == ["39156-5", "59576-9"]
    assert search("total protein")[0]["term"] == "2885-2"
