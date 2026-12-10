# API ZYM well 12 and the alkaline phosphatase assignment

The manufacturer's English reading table names three individual wells. Well 2 measures alkaline phosphatase, well 11 acid phosphatase, and well 12 Naphthol-AS-BI-phosphohydrolase with Naphthol-AS-BI-phosphate. The alkaline and acid wells share a substrate and differ in conditions. Well 12 uses a different substrate and reports activity under the same condition as well 11. A result in well 12 does not identify an enzyme's pH optimum or its encoding gene. The manufacturer provides no exact EC, GO or orthology assignment for that well. [bioMérieux IFU 07883E, English reading table, PDF p. 6](https://labware.saccosystem.com/download-pdf/10729/l020673.pdf?typepdf=4&typeprod=sku#page=6)

EC 3.1.3.1 and GO:0004035 describe alkaline phosphatase with an alkaline optimum. K01077 groups alkaline phosphatases. The activity named by well 12 remains supported as an assay observation. The published authorities examined here provide no direct identification of its catalyst with these exact entries. [IUBMB](https://iubmb.qmul.ac.uk/enzyme/EC3/1/3/1.html) · [Gene Ontology](https://amigo.geneontology.org/amigo/term/GO%3A0004035) · [KEGG](https://www.kegg.jp/entry/K01077)

For BacDive 6810, the parent API ZYM field cites the CIP catalogue as reference 121401. It gives minus, plus and plus for wells 2, 11 and 12. The separate automatically derived enzyme array (reference 68382) gives EC 3.1.3.1 on the negative alkaline record, EC 3.1.3.2 on the positive acid record and no EC on the positive naphthol record. Thus the lower-case free-enzyme mapping to acid phosphatase in `map_bacdive_enzymes.py` and `data/bacdive_enzyme_ec_mappings.tsv` also supplies no independent source evidence for an exact well-12 identity. The kit-validation table carries the partial class 3.1.3.-. [BacDive 6810](https://bacdive.dsmz.de/strain/6810) · [Source issue #24](https://github.com/CultureBotAI/assay-metadata/issues/24) · [Validation-table issue #9](https://github.com/CultureBotAI/assay-metadata/issues/9)

## Reproduce the signed positive well and the committed outputs

Set `PY` to an absolute Python interpreter with project dependencies, `RAW` to the frozen BacDive JSON file, and `OUT` to a fresh absolute output directory. The helper verifies record 6776, its two neighboring kit observations and the three individual derived-enzyme entries before projecting only the well-12 field. The separate regression for all three wells verifies the two comparator definitions against the shipped snapshots.

```sh
set -eu
umask 077
mkdir -m 700 "$OUT"
base=e23ada9874cc11ed6d015f261b91c6d32f5ec14a
candidate=f976abb6971b6f88088e23e7688e4e7942d90572
git worktree add --detach "$OUT/parent" "$base"
git worktree add --detach "$OUT/naphthol" "$candidate"
cd "$OUT/naphthol"
helper=scripts/adhoc/replay_zym_valine_20261210.py
"$PY" "$helper" --case naphthol prepare "$RAW" "$OUT/input"
(
  cd "$OUT/input"
  PYTHONPATH="$OUT/parent/src" "$PY" -m bacdive_assay_metadata.main --input one-field.json --output-dir "$OUT/before" --pretty --simple --split-kits
  PYTHONPATH="$OUT/naphthol/src" "$PY" -m bacdive_assay_metadata.main --input one-field.json --output-dir "$OUT/after" --pretty --simple --split-kits
)
"$PY" "$helper" --case naphthol snapshots "$OUT/before" "$OUT/after" "$OUT/candidate"
cmp data/assay_metadata.json "$OUT/candidate/assay_metadata.json"
cmp data/assay_kits_simple.json "$OUT/candidate/assay_kits_simple.json"
```
