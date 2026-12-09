"""Data models for API assay metadata."""

from typing import Optional
from pydantic import BaseModel, Field


class ChemicalIdentifiers(BaseModel):
    """Chemical identifiers from various databases."""

    chebi_id: Optional[str] = Field(None, description="CHEBI identifier")
    chebi_name: Optional[str] = Field(None, description="CHEBI preferred name")
    pubchem_cid: Optional[str] = Field(None, description="PubChem Compound ID")
    pubchem_name: Optional[str] = Field(None, description="PubChem compound name")
    inchi: Optional[str] = Field(None, description="InChI identifier")
    smiles: Optional[str] = Field(None, description="SMILES notation")


class EnzymeIdentifiers(BaseModel):
    """Enzyme identifiers from various databases."""

    ec_number: Optional[str] = Field(None, description="EC number (catalytic reaction)")
    ec_name: Optional[str] = Field(None, description="EC enzyme name")
    rhea_ids: list[str] = Field(default_factory=list, description="RHEA reaction IDs")
    enzyme_name: str = Field(..., description="Common enzyme name")

    # Gene Ontology
    go_terms: list[str] = Field(default_factory=list, description="GO molecular function terms")
    go_names: list[str] = Field(default_factory=list, description="GO term names")

    # KEGG
    kegg_ko: Optional[str] = Field(None, description="KEGG Orthology identifier")
    kegg_reaction: Optional[str] = Field(None, description="KEGG Reaction identifier")

    # MetaCyc
    metacyc_reaction: Optional[str] = Field(None, description="MetaCyc reaction identifier")
    metacyc_pathway: list[str] = Field(default_factory=list, description="MetaCyc pathway identifiers")


class WellMetadata(BaseModel):
    """Metadata for a single well/test in an API assay."""

    code: str = Field(..., description="Well code (e.g., GLU, URE)")
    label: str = Field(..., description="Human-readable label")
    well_type: str = Field(..., description="Type: chemical or enzyme")
    description: Optional[str] = Field(None, description="Description of the test")

    # Chemical identifiers (for substrate wells)
    chemical_ids: Optional[ChemicalIdentifiers] = None

    # Enzyme identifiers (for enzyme wells)
    enzyme_ids: Optional[EnzymeIdentifiers] = None

    # API kits that use this well
    used_in_kits: list[str] = Field(default_factory=list, description="API kit names")


class METBOPredicate(BaseModel):
    """METPO ontology predicate information."""

    id: str = Field(..., description="METPO predicate ID (e.g., METPO:2000011)")
    label: str = Field(..., description="METPO predicate label (e.g., ferments)")


class METBOPredicates(BaseModel):
    """METPO predicates for positive and negative assay results."""

    positive: METBOPredicate = Field(..., description="Predicate for positive results")
    negative: METBOPredicate = Field(..., description="Predicate for negative results")


class APIKitMetadata(BaseModel):
    """Metadata for an API assay kit."""

    kit_name: str = Field(..., description="API kit name (e.g., API zym)")
    description: str = Field(..., description="Kit purpose and usage")
    category: str = Field(..., description="Kit category")
    well_count: int = Field(..., description="Number of wells/tests")
    wells: list[str] = Field(..., description="List of well codes in order")
    occurrence_count: int = Field(0, description="Number of times found in dataset")
    metpo_predicates: Optional[METBOPredicates] = Field(None, description="METPO predicates for assay results")
    well_overrides: Optional[dict[str, WellMetadata]] = Field(
        None, description="Definitions specific to this kit, keyed by its original well code"
    )

    def resolve_well(self, code: str, common: dict[str, WellMetadata]) -> Optional[WellMetadata]:
        """Prefer a well definition scoped to this kit over the common definition."""
        return (self.well_overrides or {}).get(code, common.get(code))

    class Config:
        json_schema_extra = {
            "example": {
                "kit_name": "API zym",
                "description": "Enzyme activity testing for 19 different enzymes",
                "category": "Enzyme profiling",
                "well_count": 20,
                "wells": ["Control", "Alkaline phosphatase", "Esterase"],
                "occurrence_count": 11747
            }
        }


class MetaboliteIdentifiers(BaseModel):
    """Metabolite identifiers from various databases."""

    metabolite_name: str = Field(..., description="Metabolite name")
    chebi_id: Optional[str] = Field(None, description="CHEBI identifier")
    chebi_name: Optional[str] = Field(None, description="CHEBI preferred name")
    pubchem_cid: Optional[str] = Field(None, description="PubChem Compound ID")
    pubchem_name: Optional[str] = Field(None, description="PubChem compound name")

    # Aggregate data from all sections
    utilization_test_types: list[str] = Field(default_factory=list, description="Types of utilization tests")
    production_values: list[str] = Field(default_factory=list, description="Production values observed")
    test_names: list[str] = Field(default_factory=list, description="Metabolite test names")

    # Occurrence counts
    utilization_count: int = Field(0, description="Number of utilization occurrences")
    production_count: int = Field(0, description="Number of production occurrences")
    test_count: int = Field(0, description="Number of test occurrences")


class AssayMetadata(BaseModel):
    """Complete assay metadata collection."""

    api_kits: list[APIKitMetadata] = Field(..., description="All API kit metadata")
    wells: dict[str, WellMetadata] = Field(..., description="All well metadata by code")
    enzymes: dict[str, EnzymeIdentifiers] = Field(..., description="All enzyme metadata")
    metabolites: dict[str, MetaboliteIdentifiers] = Field(default_factory=dict, description="All metabolite metadata")
    statistics: dict[str, int] = Field(default_factory=dict, description="Dataset statistics")

    class Config:
        json_schema_extra = {
            "example": {
                "api_kits": [],
                "wells": {},
                "enzymes": {},
                "metabolites": {},
                "statistics": {
                    "total_strains": 99392,
                    "total_api_kits": 17,
                    "total_unique_wells": 150,
                    "total_unique_metabolites": 1002
                }
            }
        }
