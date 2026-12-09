"""Kit-specific PAL meanings and exported activity identifiers (source issue #18)."""

import json
import sys
from pathlib import Path

import pytest

from bacdive_assay_metadata.main import main
from bacdive_assay_metadata import validate_fast
from bacdive_assay_metadata.mappers import KIT_WELL_DEFINITIONS, ChemicalMapper, EnzymeMapper
from bacdive_assay_metadata.validate_mappings import MappingValidator


KIT = "API rID32STR"
ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_bytes())


@pytest.mark.parametrize("with_other_kit", [False, True])
def test_generator_exports_each_kit_definition(tmp_path, monkeypatch, with_other_kit):
    raw = tmp_path / "raw.json"
    records = [
        {"Physiology and metabolism": {KIT: {}}},
        {"Physiology and metabolism": {KIT: {"PAL": "-"}}},
    ]
    if with_other_kit:
        records.append({"Physiology and metabolism": {"API coryne": {"PAL": "+"}}})
    raw.write_text(json.dumps(records))
    monkeypatch.setattr(EnzymeMapper, "get_rhea_reactions", lambda *_: [])
    monkeypatch.setattr(sys, "argv", ["extract-metadata", "-i", str(raw), "-o", str(tmp_path), "--simple", "--split-kits"])
    main()
    full = load(tmp_path / "assay_metadata.json")
    assert full["statistics"]["total_unique_wells"] == 1
    target = next(kit for kit in full["api_kits"] if kit["kit_name"] == KIT)
    assert target["wells"] == ["PAL"]
    assert target["well_count"] == 1
    definition = target["well_overrides"]["PAL"]
    assert load(tmp_path / "kits/API_rID32STR.json")["wells"]["PAL"] == definition
    assert definition["used_in_kits"] == [KIT]
    simple = {kit["kit_name"]: kit["wells"][0] for kit in load(tmp_path / "assay_kits_simple.json")["api_kits"]}
    target = simple[KIT]
    assert target["label"] == target["enzyme_name"] == ["Alkaline phosphatase"]
    assert target["ec_number"] == ["3.1.3.1"]
    assert target["go_terms"] == ["GO:0004035"]
    assert target["go_names"] == ["alkaline phosphatase activity"]
    assert all(target[key] == [] for key in ("kegg_ko", "kegg_reaction", "chebi_id", "pubchem_cid", "rhea_ids"))
    if with_other_kit:
        assert full["wells"]["PAL"]["used_in_kits"] == ["API coryne"]
        assert simple["API coryne"]["ec_number"] == ["4.3.1.24"]
    else:
        assert "PAL" not in full["wells"]


def test_delivered_files_agree_on_scope():
    data = ROOT / "data"
    full = load(data / "assay_metadata.json")
    kits = load(data / "api_kits_list.json")["kits"]
    assert kits == full["api_kits"]
    definitions = {kit["kit_name"]: kit["well_overrides"] for kit in kits if kit.get("well_overrides")}
    assert set(definitions) == {KIT}
    record = definitions[KIT]["PAL"]
    assert record["used_in_kits"] == [KIT]
    assert record["enzyme_ids"]["ec_number"] == "3.1.3.1"
    assert record["enzyme_ids"]["go_terms"] == ["GO:0004035"]
    other_kits = set(full["wells"]["PAL"]["used_in_kits"])
    assert len(other_kits) == 7 and KIT not in other_kits
    simple = load(data / "assay_kits_simple.json")["api_kits"]
    pal = {kit["kit_name"]: well for kit in simple for well in kit["wells"] if well["name"] == "PAL"}
    assert set(pal) == other_kits | {KIT}
    assert pal[KIT]["ec_number"] == ["3.1.3.1"] and pal[KIT]["kegg_ko"] == []
    assert all(pal[name]["ec_number"] == ["4.3.1.24"] for name in other_kits)


@pytest.mark.parametrize("ec_id", ["EC:3.1.3.1", "3.1.3.1"])
def test_ec_index_supports_current_and_legacy_identifiers(tmp_path, ec_id):
    (tmp_path / "ec_nodes.tsv").write_text(f"id\tname\n{ec_id}\talkaline phosphatase\n")
    validator = MappingValidator(tmp_path)
    assert validator.validate_ec("3.1.3.1")
    assert validator.validate_ec("EC:3.1.3.1")
    assert validator.validate_ec("3.1.3.-")
    assert not validator.validate_ec("9.9.9.999")


@pytest.mark.parametrize("offline", [True, False])
def test_validators_report_kit_scoped_missing_ids(tmp_path, monkeypatch, offline):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(EnzymeMapper, "ENZYME_ANNOTATIONS", {})
    monkeypatch.setattr(ChemicalMapper, "SUBSTRATE_MAPPINGS", {})
    target = KIT_WELL_DEFINITIONS[KIT]["PAL"].model_copy(deep=True)
    target.enzyme_ids.ec_number = "9.9.9.999"
    target.enzyme_ids.go_terms = ["GO:9999999"]
    monkeypatch.setitem(KIT_WELL_DEFINITIONS, KIT, {"PAL": target})
    if offline:
        with pytest.raises(SystemExit) as exit_result:
            validate_fast.main(tmp_path)
        assert exit_result.value.code == 1
        errors = load(tmp_path / "validation_report.json")["errors"]
    else:
        validator = MappingValidator(tmp_path)
        validator.validate_enzyme_mappings()
        errors = validator.errors
    assert errors == [
        "API rID32STR / PAL: EC number not found: 9.9.9.999",
        "API rID32STR / PAL: GO term not found: GO:9999999",
    ]
