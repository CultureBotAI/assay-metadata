"""Check the API ZYM well metadata and its three serialized views (issue #22)."""

import json
import sys
from pathlib import Path

import pytest

from bacdive_assay_metadata.main import main
from bacdive_assay_metadata.mappers import EnzymeMapper


WELL = "Valine arylamidase"
DATA = Path(__file__).resolve().parents[1] / "data"


def simple_well(doc, name):
    [kit] = [k for k in doc["api_kits"] if k["kit_name"] == "API zym"]
    [well] = [w for w in kit["wells"] if w["name"] == name]
    return kit, well


@pytest.mark.parametrize("sign", ["+", "-"])
def test_normal_export_retains_activity_only_and_matches_shipped_views(tmp_path, monkeypatch, sign):
    monkeypatch.chdir(tmp_path)
    # The neighboring leucine well has an independent curated mapping.
    simple = json.loads((DATA / "assay_kits_simple.json").read_text())
    neighbor = "Leucine arylamidase"
    _, neighbor_well = simple_well(simple, neighbor)
    Path("rhea_cache.json").write_text(json.dumps({"3.4.11.1": neighbor_well["rhea_ids"]}))
    monkeypatch.setattr(EnzymeMapper, "_query_rhea_api", lambda *args: pytest.fail("network lookup"))
    raw = [{"Physiology and metabolism": {"API zym": {WELL: sign, neighbor: "+"}}}]
    Path("input.json").write_text(json.dumps(raw))
    monkeypatch.setattr(sys, "argv", ["extract-metadata", "-i", "input.json", "-o", "out", "--simple", "--split-kits"])
    main()
    assert json.loads(Path("input.json").read_text()) == raw

    def result(name):
        return json.loads((Path("out") / name).read_text())

    kit, well = simple_well(result("assay_kits_simple.json"), WELL)
    assert {k: v["id"] for k, v in kit["metpo_predicates"].items()} == {
        "positive": "METPO:2000302", "negative": "METPO:2000303",
    }
    assert well["label"] == well["enzyme_name"] == [WELL]
    assert well["type"] == ["enzyme"]
    assert all(well[k] == [] for k in ("ec_number", "go_terms", "go_names", "kegg_ko", "rhea_ids"))
    assert well == simple_well(simple, WELL)[1]
    assert simple_well(result("assay_kits_simple.json"), neighbor)[1] == neighbor_well
    complete = json.loads((DATA / "assay_metadata.json").read_text())
    assert result("assay_metadata.json")["wells"][WELL] == complete["wells"][WELL]
    assert result("kits/API_zym.json")["wells"][WELL] == complete["wells"][WELL]


def test_independently_supplied_enzyme_ec_is_preserved(tmp_path):
    cache = tmp_path / "empty-rhea-list.json"
    cache.write_text(json.dumps({"3.4.11.1": []}))
    mapper = EnzymeMapper(str(cache))
    result = mapper.get_enzyme_info(WELL, "3.4.11.1")
    assert result["ec_number"] == "3.4.11.1"
    assert result["go_terms"] == [] and result["kegg_ko"] is None


def test_signed_phosphatase_wells_remain_distinct_in_normal_exports(tmp_path, monkeypatch):
    """Reproduce the well 2, 11 and 12 pattern in BacDive 6810, issue #24."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(EnzymeMapper, "_query_rhea_api", lambda *args: pytest.fail("network lookup"))
    Path("rhea_cache.json").write_text(json.dumps({"3.1.3.1": [], "3.1.3.2": []}))
    target = "Naphthol-AS-BI-phosphohydrolase"
    signed = {"@ref": 121401, "Alkaline phosphatase": "-", "Acid phosphatase": "+", target: "+"}
    raw = [{"Physiology and metabolism": {"API zym": signed}}]
    Path("input.json").write_text(json.dumps(raw))
    monkeypatch.setattr(sys, "argv", ["extract-metadata", "-i", "input.json", "-o", "out", "--simple", "--split-kits"])
    main()
    assert json.loads(Path("input.json").read_text()) == raw
    simple = json.loads(Path("out/assay_kits_simple.json").read_text())
    shipped = json.loads((DATA / "assay_kits_simple.json").read_text())
    complete = json.loads(Path("out/assay_metadata.json").read_text())["wells"]
    split = json.loads(Path("out/kits/API_zym.json").read_text())["wells"]
    shipped_complete = json.loads((DATA / "assay_metadata.json").read_text())["wells"]
    for name, ec, go, ko in (
        ("Alkaline phosphatase", ["3.1.3.1"], ["GO:0004035"], ["K01077"]),
        ("Acid phosphatase", ["3.1.3.2"], ["GO:0003993"], ["K01078"]),
        (target, [], [], []),
    ):
        kit, well = simple_well(simple, name)
        assert kit["metpo_predicates"] == simple_well(shipped, name)[0]["metpo_predicates"]
        assert well == simple_well(shipped, name)[1]
        assert complete[name] == split[name] == shipped_complete[name]
        assert well["name"] == name and well["type"] == ["enzyme"]
        assert (well["ec_number"], well["go_terms"], well["kegg_ko"]) == (ec, go, ko)
