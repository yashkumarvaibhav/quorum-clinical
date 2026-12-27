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
