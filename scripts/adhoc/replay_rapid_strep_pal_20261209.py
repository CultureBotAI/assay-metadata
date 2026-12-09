"""Rebuild #18's one well in the three published JSON snapshots, 2026-12-09.

Inputs: original Git snapshot and an isolated normal extract-metadata canary.
Output: three updated JSON files and an optional coverage record for the same well.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


BASE = "441eeb4d8c16f70300cbb382980852fb79306464"
KIT = "API rID32STR"
CODE = "PAL"
CANARY_SHA256 = {
    "assay_metadata.json": "c3bd667f9372a13278f171fa8c5f40e6fe19e1a53fd8d10bbda3fedb7f9b0cae",
    "assay_kits_simple.json": "3dc990ffe6cace7e8cbad7b853af92ff64129589a8775fd01b12a6124c66e6e6",
    "kits/API_rID32STR.json": "93b33e59f6191d08e9ac7ed05e10c1a4ba9c1758e1c61383bc0a1eaf52f20a4b",
}


def find_one(items, key, value):
    matches = [item for item in items if item[key] == value]
    if len(matches) != 1:
        raise ValueError(f"Expected one {key}={value!r}; found {len(matches)}")
    return matches[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("canary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--coverage-output", type=Path, help="Refresh only this well's published coverage entry")
    args = parser.parse_args()
    simple = "assay_kits_simple.json"
    consolidated = "assay_metadata.json"
    kit_list = "api_kits_list.json"
    snapshots = {
        name: json.loads(subprocess.check_output(["git", "show", f"{BASE}:data/{name}"]))
        for name in (consolidated, kit_list, simple)
    }
    canary = {}
    for name, expected in CANARY_SHA256.items():
        raw = (args.canary / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"Unexpected one-well canary bytes in {name}")
        canary[name] = json.loads(raw)
    [pilot_kit] = canary[simple]["api_kits"]
    [pilot_well] = pilot_kit["wells"]
    split = canary["kits/API_rID32STR.json"]
    complete = canary[consolidated]
    if pilot_kit["kit_name"] != KIT or pilot_well["name"] != CODE:
        raise ValueError("Expected the one-well RAPID ID 32 STREP pilot")
    if pilot_well["ec_number"] != ["3.1.3.1"] or pilot_well["go_terms"] != ["GO:0004035"]:
        raise ValueError("Pilot did not produce the insert-supported enzyme activity")
    if pilot_well["kegg_ko"] or pilot_well["chebi_id"] or pilot_well["pubchem_cid"]:
        raise ValueError("Unexpected gene family or chemical assignment")
    overrides = complete["api_kits"][0]["well_overrides"]
    if split["wells"] != overrides or list(overrides) != [CODE]:
        raise ValueError("Split and consolidated canary definitions disagree")

    for name, key in ((consolidated, "api_kits"), (kit_list, "kits")):
        kit = find_one(snapshots[name][key], "kit_name", KIT)
        if CODE not in kit["wells"] or "well_overrides" in kit:
            raise ValueError("Unexpected original kit definition")
        kit["well_overrides"] = overrides
    snapshots[consolidated]["wells"][CODE]["used_in_kits"].remove(KIT)
    wells = find_one(snapshots[simple]["api_kits"], "kit_name", KIT)["wells"]
    original = find_one(wells, "name", CODE)
    wells[wells.index(original)] = pilot_well
    args.output.mkdir(parents=True, exist_ok=True)
    for name, snapshot in snapshots.items():
        raw = json.dumps(snapshot, indent=2).encode()
        (args.output / name).write_bytes(raw)
        print(hashlib.sha256(raw).hexdigest(), name)
    if args.coverage_output:
        from bacdive_assay_metadata.validate_against_data import DataValidator

        coverage = json.loads(subprocess.check_output(["git", "show", f"{BASE}:data_validation_report.json"]))
        entry = find_one(coverage["kits"][KIT]["mapped_codes"], "code", CODE)
        mapped, location, label = DataValidator(args.output / kit_list).check_code_mapping(CODE, KIT)
        if not mapped or label != pilot_well["label"][0]:
            raise ValueError("Coverage validator disagrees with the published canary")
        entry.update(name=label, location=location)
        args.coverage_output.write_text(json.dumps(coverage, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
