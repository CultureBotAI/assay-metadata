"""Kit-specific PAL meanings and exported activity identifiers (issues #18, #27 and #29)."""

import json
import sys
from pathlib import Path

import pytest

from bacdive_assay_metadata.main import main
from bacdive_assay_metadata import validate_fast
from bacdive_assay_metadata.mappers import KIT_WELL_DEFINITIONS, ChemicalMapper, EnzymeMapper
from bacdive_assay_metadata.validate_mappings import MappingValidator


KIT = "API rID32STR"
PAL_KITS = {KIT, "API coryne", "API NH"}
ROOT = Path(__file__).resolve().parents[1]


def load(path):
    return json.loads(path.read_bytes())


@pytest.mark.parametrize("with_other_kit", [False, True])
@pytest.mark.parametrize("kit_name", sorted(PAL_KITS))
def test_generator_exports_each_kit_definition(tmp_path, monkeypatch, with_other_kit, kit_name):
    raw = tmp_path / "raw.json"
    records = [
        {"Physiology and metabolism": {kit_name: {}}},
        {"Physiology and metabolism": {kit_name: {"PAL": "-"}}},
    ]
    if with_other_kit:
        records.append({"Physiology and metabolism": {"API CAM": {"PAL": "+"}}})
    raw.write_text(json.dumps(records))
    monkeypatch.setattr(EnzymeMapper, "get_rhea_reactions", lambda *_: [])
    monkeypatch.setattr(sys, "argv", ["extract-metadata", "-i", str(raw), "-o", str(tmp_path), "--simple", "--split-kits"])
    main()
    full = load(tmp_path / "assay_metadata.json")
    assert full["statistics"]["total_unique_wells"] == 1
    target = next(kit for kit in full["api_kits"] if kit["kit_name"] == kit_name)
    assert target["wells"] == ["PAL"]
    assert target["well_count"] == 1
    definition = target["well_overrides"]["PAL"]
    split_path = tmp_path / "kits" / f"{kit_name.replace(' ', '_')}.json"
    assert load(split_path)["wells"]["PAL"] == definition
    assert definition["used_in_kits"] == [kit_name]
    simple = {kit["kit_name"]: kit["wells"][0] for kit in load(tmp_path / "assay_kits_simple.json")["api_kits"]}
    target = simple[kit_name]
    assert target["label"] == target["enzyme_name"] == ["Alkaline phosphatase"]
    assert target["ec_number"] == ["3.1.3.1"]
    assert target["go_terms"] == ["GO:0004035"]
    assert target["go_names"] == ["alkaline phosphatase activity"]
    assert all(target[key] == [] for key in ("kegg_ko", "kegg_reaction", "chebi_id", "pubchem_cid", "rhea_ids"))
    if with_other_kit:
        assert full["wells"]["PAL"]["used_in_kits"] == ["API CAM"]
        assert simple["API CAM"]["ec_number"] == ["4.3.1.24"]
    else:
        assert "PAL" not in full["wells"]


def test_delivered_files_agree_on_scope():
    data = ROOT / "data"
    full = load(data / "assay_metadata.json")
    kits = load(data / "api_kits_list.json")["kits"]
    assert kits == full["api_kits"]
    definitions = {kit["kit_name"]: kit["well_overrides"] for kit in kits if kit.get("well_overrides")}
    assert set(definitions) == PAL_KITS
    for name, overrides in definitions.items():
        record = overrides["PAL"]
        assert record["used_in_kits"] == [name]
        assert record["enzyme_ids"]["ec_number"] == "3.1.3.1"
        assert record["enzyme_ids"]["go_terms"] == ["GO:0004035"]
    other_kits = set(full["wells"]["PAL"]["used_in_kits"])
    assert other_kits == {"API 20STR", "API CAM", "API ID32STA", "API STA", "API rID32A"}
    simple = load(data / "assay_kits_simple.json")["api_kits"]
    pal = {kit["kit_name"]: well for kit in simple for well in kit["wells"] if well["name"] == "PAL"}
    assert set(pal) == other_kits | PAL_KITS
    for name in PAL_KITS:
        assert pal[name]["ec_number"] == ["3.1.3.1"] and pal[name]["kegg_ko"] == []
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
@pytest.mark.parametrize("kit_name", sorted(PAL_KITS))
def test_validators_report_kit_scoped_missing_ids(tmp_path, monkeypatch, offline, kit_name):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(EnzymeMapper, "ENZYME_ANNOTATIONS", {})
    monkeypatch.setattr(ChemicalMapper, "SUBSTRATE_MAPPINGS", {})
    for other in PAL_KITS - {kit_name}:
        monkeypatch.delitem(KIT_WELL_DEFINITIONS, other)
    target = KIT_WELL_DEFINITIONS[kit_name]["PAL"].model_copy(deep=True)
    target.enzyme_ids.ec_number = "9.9.9.999"
    target.enzyme_ids.go_terms = ["GO:9999999"]
    monkeypatch.setitem(KIT_WELL_DEFINITIONS, kit_name, {"PAL": target})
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
        f"{kit_name} / PAL: EC number not found: 9.9.9.999",
        f"{kit_name} / PAL: GO term not found: GO:9999999",
    ]
