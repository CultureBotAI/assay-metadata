# Identity of the API ZYM valine arylamidase well

The API ZYM manufacturer identifies well 7 as valine arylamidase with L-valyl-2-naphthylamide. Its result records the named activity on that substrate. IUBMB describes EC 3.4.11.6 (aminopeptidase B) as acting on arginine and lysine arylamides. The well also supplies no evidence for the metal-dependent mechanism required by GO:0070006 or the leucyl-aminopeptidase orthology K01255. [English manufacturer’s insert 07883E, June 2009, reading table, PDF p. 6](https://labware.saccosystem.com/download-pdf/10729/l020673.pdf?typepdf=4&typeprod=sku#page=6) · [IUBMB](https://iubmb.qmul.ac.uk/enzyme/EC3/4/11/6.html) · [Gene Ontology](https://amigo.geneontology.org/amigo/term/GO%3A0070006) · [KEGG](https://www.kegg.jp/entry/K01255)

The three exact links came from the name-based `EnzymeMapper.ENZYME_ANNOTATIONS` entry. The exporter uses it to populate the consolidated well, the simplified kit and the optional split-kit file. The activity, its code and the kit's two sign predicates survive removal of that entry. A separately supplied enzyme EC can still pass through the mapper. The kit-validation table carries a partial EC class, and the older lowercase enzyme list uses a different partial class. Those reference tables have separate provenance from the exact exported assignments. [Source issue #22](https://github.com/CultureBotAI/assay-metadata/issues/22) · [Validation issue #9](https://github.com/CultureBotAI/assay-metadata/issues/9)

## Reproduce the two committed snapshots

Start in a clone containing the reviewed #23 revision. Set `PY` to the absolute path of a Python interpreter with the project dependencies, `RAW` to the frozen BacDive JSON file and `OUT` to a new absolute output directory. These commands reproduce the complete valine-only products at that revision. The helper verifies the complete raw file digest and takes only the signed well and reference from BacDive 14702. Both exporter runs use the same input and published baseline Rhea cache value.

```sh
set -eu
umask 077
mkdir -m 700 "$OUT"
base=441eeb4d8c16f70300cbb382980852fb79306464
candidate=e23ada9874cc11ed6d015f261b91c6d32f5ec14a
git worktree add --detach "$OUT/parent" "$base"
git worktree add --detach "$OUT/valine" "$candidate"
cd "$OUT/valine"
"$PY" scripts/adhoc/replay_zym_valine_20261210.py prepare "$RAW" "$OUT/input"
(
  cd "$OUT/input"
  PYTHONPATH="$OUT/parent/src" "$PY" -m bacdive_assay_metadata.main --input one-field.json --output-dir "$OUT/before" --pretty --simple --split-kits
  PYTHONPATH="$OUT/valine/src" "$PY" -m bacdive_assay_metadata.main --input one-field.json --output-dir "$OUT/after" --pretty --simple --split-kits
)
"$PY" scripts/adhoc/replay_zym_valine_20261210.py snapshots "$OUT/before" "$OUT/after" "$OUT/candidate"
cmp data/assay_metadata.json "$OUT/candidate/assay_metadata.json"
cmp data/assay_kits_simple.json "$OUT/candidate/assay_kits_simple.json"
```

The snapshot step compares the parent export against both shipped well definitions, verifies the candidate canary across the three exporter views, and applies the four verified field changes to the original full JSON products. The separate graph release and its physical rows require downstream verification.
