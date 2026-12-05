# CLAUDE.md

## Project Overview

BacDive API Assay Metadata Extractor - Extracts API assay metadata from BacDive bacterial database
(99,392 strain records) and maps well codes to chemical/enzyme identifiers (CHEBI, PubChem, EC,
RHEA, GO, KEGG).

## Essential Commands

```bash
# Setup (uses uv package manager)
uv sync                        # Install dependencies
uv pip install -e .            # Install in development mode

# Core workflow
make extract                   # Runs: uv run extract-metadata --pretty --simple
make validate                  # Fast (~5 seconds), uses local ontology files
make validate-api              # Well codes vs official API kit docs (59/59 wells)
make validate-data             # Mappings vs extracted data (503/503 kit wells); runs extract first
make validate-full             # Slow (~20 minutes), includes PubChem/KEGG API calls
make all                       # extract + validate + validate-api + validate-data

make test                      # Or: uv run pytest -v
make track-files               # Track ontology file versions
```

## Architecture Overview

```
BacDive JSON → Parser → Chemical Mapper → Metadata Builder → JSON Output
                            ↓
                    Validation System (3 layers)
```

Modules live in `src/bacdive_assay_metadata/`:

- `parser.py` - Extracts API assay data (17 API kit types, well codes, test results) from BacDive
  JSON
- `mappers.py` - **CRITICAL FILE**, all well code mappings:
  - `SUBSTRATE_MAPPINGS`: chemicals with CHEBI/PubChem IDs
  - `ENZYME_TESTS`, `ENZYME_ACTIVITY_TESTS`: enzyme activity tests (glycosidases, arylamidases,
    decarboxylases, ...)
  - `PHENOTYPIC_TESTS`: non-enzymatic tests
  - `KIT_SPECIFIC_MAPPINGS`: codes that mean different things in different kits, e.g. "MAN" =
    D-Mannose in API 20E, D-Mannitol in API 20NE
  - Also `ENZYME_EC_MAPPINGS`, `PARTIAL_EC_MAPPINGS`, `GO_TERM_MAPPINGS`,
    `METPO_PREDICATE_MAPPINGS`, `METABOLITE_MAPPINGS` and `EnzymeMapper.ENZYME_ANNOTATIONS`
  - `get_substrate_mapping(code, kit_name)`: context-aware lookup; `get_chemical_info()`:
    identifiers for substrates; `get_enzyme_info()`: enzymes to EC numbers and RHEA reactions
- `metadata_builder.py` - Consolidates well codes across all strains and links chemicals to
  multiple API kits; `main.py` writes the JSON outputs to `data/`

### Validation System (3 layers)

1. **Ontology** (`validate_fast.py`, `validate_mappings.py`): CHEBI, EC, GO identifiers against
   KG-Microbe ontology files, read from a local directory hard-coded in both modules and in the
   `Makefile` `track-files` target. `make validate`, `make validate-full`.
2. **Official documentation** (`validate_api_kits.py`, `make validate-api`): cross-references
   mappings with bioMérieux official API kit documentation; 59 wells from API 20E, API 20NE and
   API zym, using kit-specific context.
3. **Data-driven** (`validate_against_data.py`, `make validate-data`): checks every well of all
   17 kits in the extracted BacDive data and identifies unmapped codes.

### Well Code Lookup Order

- With kit context, `validate_against_data.py` (`check_code_mapping`) checks, in order:
  1. `KIT_SPECIFIC_MAPPINGS[kit_name][code]` (via `get_substrate_mapping(code, kit_name)`)
  2. `SUBSTRATE_MAPPINGS[code]`
  3. `ENZYME_TESTS[code]`
  4. `ENZYME_ACTIVITY_TESTS[code]`
  5. `PHENOTYPIC_TESTS[code]`
- Extraction (`MetadataBuilder._classify_well`) passes no kit name, so it never reads
  `KIT_SPECIFIC_MAPPINGS`. It checks `ENZYME_TESTS`, `ENZYME_ACTIVITY_TESTS`, `PHENOTYPIC_TESTS`,
  then `SUBSTRATE_MAPPINGS` (via `get_chemical_info`), then enzyme-name heuristics and
  `GO_TERM_MAPPINGS`; anything else becomes well type "other".

## Important Files

**Source Files (Edit These)**
- `src/bacdive_assay_metadata/mappers.py` - All well code mappings; primary source of truth for
  substrate/enzyme mappings

**Inputs and Outputs**
- `bacdive_strains.json` - BacDive input (835 MB; gitignored, local only)
- `data/assay_metadata.json`, `data/api_kits_list.json`, `data/assay_kits_simple.json` - outputs

**Validation Outputs (Read These)**
- `validation_report.json` - Ontology validation results (generated, gitignored)
- `api_kit_validation_report.json` - Official docs validation
- `data_validation_report.json` - Data-driven validation
- `ontology_file_metadata.json` - Ontology file hashes for version control

**Reference Documentation**
- [API_WELL_CODE_SOURCES.md](API_WELL_CODE_SOURCES.md) - How well codes are verified (e.g., GLU =
  glucose not glutamate)
- [VALIDATION.md](VALIDATION.md) - Validation system details
- [WORKFLOW.md](WORKFLOW.md) - Complete data workflow (Google Sheets → Code → Validation)

## API Kit Types (17 Total)

All kits have 100% mapping coverage (503 kit wells, 218 unique well codes): API zym, API 50CHac,
API biotype100, API rID32STR, API 20NE, API 20E, API coryne, API rID32A, API ID32E, API NH,
API ID32STA, API CAM, API 20STR, API LIST, API STA, API 20A, API 50CHas. Read
[docs/agents/api-kits.md](docs/agents/api-kits.md) when a task needs per-kit strain counts, well
counts or kit types.

## Working with Mappings

### Adding New Substrate Mappings
1. Add to `SUBSTRATE_MAPPINGS` in `mappers.py`:
```python
"CODE": {"name": "Chemical Name", "chebi": "CHEBI:XXXXX", "pubchem": "XXXXXX"}
```
2. Run `make validate` to check identifiers
3. Run `make validate-data` to verify against extracted data

### Adding Kit-Specific Mappings
For codes that mean different things in different kits, nest the entry under the kit name:
`KIT_SPECIFIC_MAPPINGS = {"API Kit Name": {"CODE": {"name": "...", "chebi": "CHEBI:..."}}}`.

### Adding Enzyme Mappings
For enzyme activity tests: `ENZYME_ACTIVITY_TESTS = {"CODE": "Enzyme Name"}`.

## Common Issues

- "Well code not found in mappings": add to appropriate dictionary in `mappers.py`, check if
  kit-specific context needed
- "CHEBI ID not found" validation error: verify ID exists at https://www.ebi.ac.uk/chebi/, update
  in `mappers.py`
- "Kit validation shows mismatch": check if code is context-dependent, add to
  `KIT_SPECIFIC_MAPPINGS`
- "Data validation shows unmapped codes": run `make validate-data` to identify codes, add mappings,
  re-validate

## Development Notes

- Uses `uv` for fast Python package management (not pip/conda)
- Python 3.12+ required
- Validation before commits is mandatory
- Update Google Sheets (source of truth) before editing `mappers.py`, then export to `mappers.py`
- Kit-specific context critical for accurate mappings
- All validation reports are auto-generated, don't edit manually
