"""Replay assay-metadata #22 on a real API ZYM field and update two released JSON views.

prepare authenticates the retained BacDive release and projects only the one signed
field for extract-metadata. snapshots takes the baseline and corrected CLI exports,
checks all three well views and writes two full JSON files in a fresh directory.
"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path


BASE = "441eeb4d8c16f70300cbb382980852fb79306464"
RAW_SHA = "57344e55e5683d168b735b6f186fd239d5637820d0c1559a210945bca883cea2"
START, STOP = 204417156, 204417156 + 71623  # JSON record at zero-based index 14645
KIT, WELL = "API zym", "Valine arylamidase"
CONSOLIDATED, SIMPLE = "assay_metadata.json", "assay_kits_simple.json"
OLD_LINKS = {
    "ec_number": "3.4.11.6",
    "go_terms": ["GO:0070006"],
    "go_names": ["metalloaminopeptidase activity"],
    "kegg_ko": "K01255",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare(path, output):
    digest = hashlib.sha256()
    record_bytes = bytearray()
    pos = 0
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            end = pos + len(chunk)
            if end > START and pos < STOP:
                record_bytes.extend(chunk[max(0, START - pos):min(STOP, end) - pos])
            pos = end
    require(digest.hexdigest() == RAW_SHA, "Different BacDive source snapshot")
    record = json.loads(record_bytes)
    assay = record["Physiology and metabolism"][KIT]
    field = {"@ref": assay["@ref"], WELL: assay[WELL]}
    require(record["General"]["BacDive-ID"] == 14702 and field == {"@ref": 120528, WELL: "-"},
            "Different owner, source or signed well")
    output.mkdir(mode=0o700)
    single = [{"General": {"BacDive-ID": 14702}, "Physiology and metabolism": {KIT: field}}]
    (output / "one-field.json").write_text(json.dumps(single))
    # Replay the baseline's published empty Rhea list without any network call.
    old = baseline(CONSOLIDATED)["wells"][WELL]["enzyme_ids"]
    cache = {old["ec_number"]: old["rhea_ids"]}
    (output / "rhea_cache.json").write_text(json.dumps(cache))


def baseline(name):
    return json.loads(subprocess.check_output(["git", "show", f"{BASE}:data/{name}"]))


def simple_well(doc):
    [kit] = [k for k in doc["api_kits"] if k["kit_name"] == KIT]
    [well] = [w for w in kit["wells"] if w["name"] == WELL]
    return kit, well


def emitted(directory):
    def get(name):
        return json.loads((directory / name).read_bytes())

    consolidated = get(CONSOLIDATED)
    split = get("kits/API_zym.json")
    kit, well = simple_well(get(SIMPLE))
    require(kit["well_count"] == kit["occurrence_count"] == 1 and
            split["kit"]["kit_name"] == KIT and split["wells"] == consolidated["wells"] and
            list(split["wells"]) == [WELL], "Expected one API ZYM well in every export")
    return consolidated["wells"][WELL], well, kit["metpo_predicates"]


def snapshots(before, after, output):
    old, old_simple, signs = emitted(before)
    corrected, corrected_simple, new_signs = emitted(after)
    docs = {name: baseline(name) for name in (CONSOLIDATED, SIMPLE)}
    full_well = docs[CONSOLIDATED]["wells"][WELL]
    kit, full_simple = simple_well(docs[SIMPLE])
    require((old, old_simple, signs) == (full_well, full_simple, kit["metpo_predicates"])
            and signs == new_signs and full_well["used_in_kits"] == [KIT],
            "Baseline canary differs from the published well or the sign predicates differ")
    # Enforce the exact allowed change before updating either entire snapshot.
    for key, original in OLD_LINKS.items():
        require(full_well["enzyme_ids"][key] == original, f"Unexpected baseline {key}")
        expected_list = original if isinstance(original, list) else [original]
        require(full_simple[key] == expected_list, f"Unexpected simple baseline {key}")
        full_simple[key] = []
        if isinstance(original, list):
            full_well["enzyme_ids"][key] = []
        else:
            del full_well["enzyme_ids"][key]
    require(full_well == corrected and full_simple == corrected_simple,
            "Corrected exports differ beyond the four reviewed fields")
    output.mkdir(mode=0o700)
    for name, doc in docs.items():
        raw = json.dumps(doc, indent=2).encode()
        file = output / name
        file.write_bytes(raw)
        require(file.read_bytes() == raw, "Snapshot readback differs")
        print(hashlib.sha256(raw).hexdigest(), name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    pilot = commands.add_parser("prepare")
    pilot.add_argument("raw", type=Path)
    pilot.add_argument("output", type=Path)
    publish = commands.add_parser("snapshots")
    publish.add_argument("before", type=Path)
    publish.add_argument("after", type=Path)
    publish.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.raw, args.output)
    else:
        snapshots(args.before, args.after, args.output)


if __name__ == "__main__":
    main()
