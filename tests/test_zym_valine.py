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
