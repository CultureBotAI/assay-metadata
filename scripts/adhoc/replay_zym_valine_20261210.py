"""Replay the reviewed API ZYM wells for #22 and #24 and update two released JSON views.

prepare authenticates the retained BacDive release and projects only the one signed
field for extract-metadata. snapshots takes the baseline and corrected CLI exports,
checks all three well views and writes two full JSON files in a fresh directory.
"""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import NamedTuple


RAW_SHA = "57344e55e5683d168b735b6f186fd239d5637820d0c1559a210945bca883cea2"
KIT = "API zym"
CONSOLIDATED, SIMPLE = "assay_metadata.json", "assay_kits_simple.json"


class Case(NamedTuple):
    well: str
    base: str
    start: int
    length: int
    bacdive_id: int
    reference: int
    sign: str
    old_links: dict


VALINE = Case(
    "Valine arylamidase", "441eeb4d8c16f70300cbb382980852fb79306464",
    204417156, 71623, 14702, 120528, "-",  # Raw array index 14645
    {"ec_number": "3.4.11.6", "go_terms": ["GO:0070006"],
     "go_names": ["metalloaminopeptidase activity"], "kegg_ko": "K01255"},
)
NAPHTHOL = Case(
    "Naphthol-AS-BI-phosphohydrolase", "e23ada9874cc11ed6d015f261b91c6d32f5ec14a",
    104576098, 21915, 6810, 121401, "+",  # Raw array index 6776
    {"ec_number": "3.1.3.1", "go_terms": ["GO:0004035"],
     "go_names": ["alkaline phosphatase activity"], "kegg_ko": "K01077"},
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def prepare(path, output, case=VALINE):
    digest = hashlib.sha256()
    record_bytes = bytearray()
    pos = 0
    stop = case.start + case.length
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
            end = pos + len(chunk)
            if end > case.start and pos < stop:
                record_bytes.extend(chunk[max(0, case.start - pos):min(stop, end) - pos])
            pos = end
    require(digest.hexdigest() == RAW_SHA, "Different BacDive source snapshot")
    record = json.loads(record_bytes)
    assay = record["Physiology and metabolism"][KIT]
    field = {"@ref": assay["@ref"], case.well: assay[case.well]}
    require(record["General"]["BacDive-ID"] == case.bacdive_id
            and field == {"@ref": case.reference, case.well: case.sign},
            "Different owner, source or signed well")
    if case == NAPHTHOL:
        # The sibling well controls and their separate derived enzyme entries
        # remain source evidence; only the selected well goes to the CLI canary.
        require(assay["Alkaline phosphatase"] == "-" and assay["Acid phosphatase"] == "+",
                "Different neighboring kit observations")
        enzymes = record["Physiology and metabolism"]["enzymes"]
        names = [("naphthol-AS-BI-phosphohydrolase", "+", None),
                 ("acid phosphatase", "+", "3.1.3.2"), ("alkaline phosphatase", "-", "3.1.3.1")]
        for index, (name, sign, ec) in zip((6, 8, 14), names):
            entry = enzymes[index]
            require((entry["value"], entry["activity"], entry.get("ec"), entry["@ref"])
                    == (name, sign, ec, 68382), "Different derived enzyme observation")
    output.mkdir(mode=0o700)
    single = [{"General": {"BacDive-ID": case.bacdive_id}, "Physiology and metabolism": {KIT: field}}]
    (output / "one-field.json").write_text(json.dumps(single))
    # Replay the baseline's published empty Rhea list without any network call.
    old = baseline(CONSOLIDATED, case)["wells"][case.well]["enzyme_ids"]
    cache = {old["ec_number"]: old["rhea_ids"]}
    (output / "rhea_cache.json").write_text(json.dumps(cache))


def baseline(name, case=VALINE):
    return json.loads(subprocess.check_output(["git", "show", f"{case.base}:data/{name}"]))


def simple_well(doc, case=VALINE):
    [kit] = [k for k in doc["api_kits"] if k["kit_name"] == KIT]
    [well] = [w for w in kit["wells"] if w["name"] == case.well]
    return kit, well


def emitted(directory, case=VALINE):
    def get(name):
        return json.loads((directory / name).read_bytes())

    consolidated = get(CONSOLIDATED)
    split = get("kits/API_zym.json")
    kit, well = simple_well(get(SIMPLE), case)
    require(kit["well_count"] == kit["occurrence_count"] == 1 and
            split["kit"]["kit_name"] == KIT and split["wells"] == consolidated["wells"] and
            list(split["wells"]) == [case.well], "Expected one API ZYM well in every export")
    return consolidated["wells"][case.well], well, kit["metpo_predicates"]


def snapshots(before, after, output, case=VALINE):
    old, old_simple, signs = emitted(before, case)
    corrected, corrected_simple, new_signs = emitted(after, case)
    docs = {name: baseline(name, case) for name in (CONSOLIDATED, SIMPLE)}
    full_well = docs[CONSOLIDATED]["wells"][case.well]
    kit, full_simple = simple_well(docs[SIMPLE], case)
    require((old, old_simple, signs) == (full_well, full_simple, kit["metpo_predicates"])
            and signs == new_signs and full_well["used_in_kits"] == [KIT],
            "Baseline canary differs from the published well or the sign predicates differ")
    # Enforce the exact allowed change before updating either entire snapshot.
    for key, original in case.old_links.items():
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
    parser.add_argument("--case", choices=("valine", "naphthol"), default="valine")
    commands = parser.add_subparsers(dest="command", required=True)
    pilot = commands.add_parser("prepare")
    pilot.add_argument("raw", type=Path)
    pilot.add_argument("output", type=Path)
    publish = commands.add_parser("snapshots")
    publish.add_argument("before", type=Path)
    publish.add_argument("after", type=Path)
    publish.add_argument("output", type=Path)
    args = parser.parse_args()
    case = NAPHTHOL if args.case == "naphthol" else VALINE
    if args.command == "prepare":
        prepare(args.raw, args.output, case)
    else:
        snapshots(args.before, args.after, args.output, case)


if __name__ == "__main__":
    main()
