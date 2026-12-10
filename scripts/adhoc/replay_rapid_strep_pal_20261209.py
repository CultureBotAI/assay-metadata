"""Rebuild one reviewed PAL well in the three published JSON snapshots (#18, #27, #29).

Inputs: original Git snapshot and an isolated normal extract-metadata canary.
Output: three updated JSON files and an optional coverage record for the same well.
"""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess


CODE = "PAL"
REPLAYS = {
    "API NH": (
        "1a9e3b212ea22a309c450b42fd8e9ba09aefc015",
        {
            "assay_metadata.json": "b46d9dae95f128b1d3c557ee51dacccc25ad46ebb16d9ae668b266c06b39eda4",
            "assay_kits_simple.json": "519ec947ca9477c5c5a985eab21c605b02a8a6b0a14255341d2ac31805b1f049",
            "kits/API_NH.json": "a8b3f8c0fdbd3fcab660c14d1e1053b2dfc5ab29fc54077bc863ecdddce94df4",
        },
    ),
    "API rID32STR": (
        "441eeb4d8c16f70300cbb382980852fb79306464",
        {
            "assay_metadata.json": "c3bd667f9372a13278f171fa8c5f40e6fe19e1a53fd8d10bbda3fedb7f9b0cae",
            "assay_kits_simple.json": "3dc990ffe6cace7e8cbad7b853af92ff64129589a8775fd01b12a6124c66e6e6",
            "kits/API_rID32STR.json": "93b33e59f6191d08e9ac7ed05e10c1a4ba9c1758e1c61383bc0a1eaf52f20a4b",
        },
    ),
    "API coryne": (
        "aa142c5779303514726eb31a7ec0d529c7ece5e7",
        {
            "assay_metadata.json": "ec674f9b80c43aefd0646694f44acbb658077fa57b4a62491bf137aff7d3b7f6",
            "assay_kits_simple.json": "5f0c82433e3b14b5a57983de52a60617c173d5873ba153e676fc2e2a63863076",
            "kits/API_coryne.json": "31537ca96fb53d9d18359d6a5cdda53391356fd260bece84939884505c50d321",
        },
    ),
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
    parser.add_argument("--kit", choices=REPLAYS, default="API rID32STR")
    parser.add_argument("--coverage-output", type=Path, help="Refresh only this well's published coverage entry")
    args = parser.parse_args()
    kit_name = args.kit
    base, canary_sha256 = REPLAYS[kit_name]
    simple = "assay_kits_simple.json"
    consolidated = "assay_metadata.json"
    kit_list = "api_kits_list.json"
    snapshots = {
        name: json.loads(subprocess.check_output(["git", "show", f"{base}:data/{name}"]))
        for name in (consolidated, kit_list, simple)
    }
    canary = {}
    for name, expected in canary_sha256.items():
        raw = (args.canary / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != expected:
            raise ValueError(f"Unexpected one-well canary bytes in {name}")
        canary[name] = json.loads(raw)
    [pilot_kit] = canary[simple]["api_kits"]
    [pilot_well] = pilot_kit["wells"]
    split = canary[f"kits/{kit_name.replace(' ', '_')}.json"]
    complete = canary[consolidated]
    if pilot_kit["kit_name"] != kit_name or pilot_well["name"] != CODE:
        raise ValueError(f"Expected the one-well {kit_name} pilot")
    if pilot_well["ec_number"] != ["3.1.3.1"] or pilot_well["go_terms"] != ["GO:0004035"]:
        raise ValueError("Pilot did not produce the insert-supported enzyme activity")
    if pilot_well["kegg_ko"] or pilot_well["chebi_id"] or pilot_well["pubchem_cid"]:
        raise ValueError("Unexpected gene family or chemical assignment")
    overrides = complete["api_kits"][0]["well_overrides"]
    if split["wells"] != overrides or list(overrides) != [CODE]:
        raise ValueError("Split and consolidated canary definitions disagree")

    for name, key in ((consolidated, "api_kits"), (kit_list, "kits")):
        kit = find_one(snapshots[name][key], "kit_name", kit_name)
        if CODE not in kit["wells"] or "well_overrides" in kit:
            raise ValueError("Unexpected original kit definition")
        kit["well_overrides"] = overrides
    snapshots[consolidated]["wells"][CODE]["used_in_kits"].remove(kit_name)
    wells = find_one(snapshots[simple]["api_kits"], "kit_name", kit_name)["wells"]
    original = find_one(wells, "name", CODE)
    wells[wells.index(original)] = pilot_well
    args.output.mkdir(parents=True, exist_ok=True)
    for name, snapshot in snapshots.items():
        raw = json.dumps(snapshot, indent=2).encode()
        (args.output / name).write_bytes(raw)
        print(hashlib.sha256(raw).hexdigest(), name)
    if args.coverage_output:
        from bacdive_assay_metadata.validate_against_data import DataValidator

        coverage = json.loads(subprocess.check_output(["git", "show", f"{base}:data_validation_report.json"]))
        entry = find_one(coverage["kits"][kit_name]["mapped_codes"], "code", CODE)
        mapped, location, label = DataValidator(args.output / kit_list).check_code_mapping(CODE, kit_name)
        if not mapped or label != pilot_well["label"][0]:
            raise ValueError("Coverage validator disagrees with the published canary")
        entry.update(name=label, location=location)
        args.coverage_output.write_text(json.dumps(coverage, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
