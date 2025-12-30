"""FIA Document Type Mappings.

This module defines the mapping between filename patterns, content indicators,
and the schemas that apply to each document type.
"""

from __future__ import annotations

from ...models.fia_schemas import FIADocumentSchemaSet, FIADocumentType

# =============================================================================
# Document Type Definitions
# =============================================================================

DOCUMENT_TYPE_MAPPINGS: dict[FIADocumentType, FIADocumentSchemaSet] = {
    # -------------------------------------------------------------------------
    # Entry & Points
    # -------------------------------------------------------------------------
    FIADocumentType.ENTRY_LIST: FIADocumentSchemaSet(
        document_type=FIADocumentType.ENTRY_LIST,
        display_name="Entry List",
        description="List of all drivers and teams entered for the event.",
        filename_patterns=[
            r"entry\s*list",
            r"entries",
        ],
        content_indicators=[
            "entry list",
            "car number",
            "driver",
            "constructor",
            "chassis",
            "engine",
        ],
        schemas=["document_header", "entry_list", "signature"],
    ),
    FIADocumentType.CHAMPIONSHIP_POINTS: FIADocumentSchemaSet(
        document_type=FIADocumentType.CHAMPIONSHIP_POINTS,
        display_name="Championship Points",
        description="Drivers and constructors championship standings.",
        filename_patterns=[
            r"championship\s*points",
            r"standings",
            r"drivers.*championship",
            r"constructors.*championship",
        ],
        content_indicators=[
            "championship",
            "standings",
            "points",
            "drivers championship",
            "constructors championship",
        ],
        schemas=["document_header", "championship_points", "signature"],
    ),
    # -------------------------------------------------------------------------
    # Classifications
    # -------------------------------------------------------------------------
    FIADocumentType.PRACTICE_CLASSIFICATION: FIADocumentSchemaSet(
        document_type=FIADocumentType.PRACTICE_CLASSIFICATION,
        display_name="Practice Classification",
        description="Practice session (P1, P2, P3) classification results.",
        filename_patterns=[
            r"p[123]\s*classification",
            r"practice\s*[123]\s*classification",
            r"fp[123]\s*classification",
            r"free\s*practice\s*[123]",
        ],
        content_indicators=[
            "practice",
            "classification",
            "lap time",
            "gap",
        ],
        schemas=["document_header", "practice_classification", "signature"],
    ),
    FIADocumentType.QUALIFYING_CLASSIFICATION: FIADocumentSchemaSet(
        document_type=FIADocumentType.QUALIFYING_CLASSIFICATION,
        display_name="Qualifying Classification",
        description="Qualifying session classification with Q1/Q2/Q3 times.",
        filename_patterns=[
            r"qualifying\s*classification",
            r"quali.*classification",
        ],
        content_indicators=[
            "qualifying",
            "classification",
            "q1",
            "q2",
            "q3",
        ],
        schemas=["document_header", "qualifying_classification", "signature"],
    ),
    FIADocumentType.SPRINT_CLASSIFICATION: FIADocumentSchemaSet(
        document_type=FIADocumentType.SPRINT_CLASSIFICATION,
        display_name="Sprint Classification",
        description="Sprint race classification results.",
        filename_patterns=[
            r"sprint\s*classification",
            r"sprint\s*race.*classification",
        ],
        content_indicators=[
            "sprint",
            "classification",
            "race",
        ],
        schemas=["document_header", "sprint_classification", "signature"],
    ),
    FIADocumentType.RACE_CLASSIFICATION: FIADocumentSchemaSet(
        document_type=FIADocumentType.RACE_CLASSIFICATION,
        display_name="Race Classification",
        description="Race classification with positions, times, and laps.",
        filename_patterns=[
            r"race\s*classification",
            r"grand\s*prix.*classification",
        ],
        content_indicators=[
            "race",
            "classification",
            "laps",
            "winner",
            "fastest lap",
        ],
        schemas=["document_header", "race_classification", "signature"],
    ),
    # -------------------------------------------------------------------------
    # Grid
    # -------------------------------------------------------------------------
    FIADocumentType.STARTING_GRID: FIADocumentSchemaSet(
        document_type=FIADocumentType.STARTING_GRID,
        display_name="Starting Grid",
        description="Race starting grid with positions and penalties.",
        filename_patterns=[
            r"starting\s*grid",
            r"grid",
            r"provisional\s*grid",
            r"final\s*grid",
        ],
        content_indicators=[
            "starting grid",
            "grid position",
            "pole position",
        ],
        schemas=["document_header", "starting_grid", "signature"],
    ),
    # -------------------------------------------------------------------------
    # Stewards Decisions
    # -------------------------------------------------------------------------
    FIADocumentType.SUMMONS: FIADocumentSchemaSet(
        document_type=FIADocumentType.SUMMONS,
        display_name="Summons",
        description="Summons to appear before the stewards.",
        filename_patterns=[
            r"summons",
            r"summoned",
        ],
        content_indicators=[
            "summons",
            "required to report",
            "stewards",
            "alleged",
            "hearing",
        ],
        schemas=["document_header", "summons", "signature"],
    ),
    FIADocumentType.INFRINGEMENT_DECISION: FIADocumentSchemaSet(
        document_type=FIADocumentType.INFRINGEMENT_DECISION,
        display_name="Infringement Decision",
        description="Stewards' decision on an infringement with penalty.",
        filename_patterns=[
            r"infringement",
            r"decision.*penalty",
            r"penalty.*decision",
            r"stewards.*decision",
        ],
        content_indicators=[
            "infringement",
            "decision",
            "penalty",
            "offence",
            "breach",
        ],
        schemas=["document_header", "infringement_decision", "signature"],
    ),
    FIADocumentType.NO_FURTHER_ACTION: FIADocumentSchemaSet(
        document_type=FIADocumentType.NO_FURTHER_ACTION,
        display_name="No Further Action",
        description="Stewards' decision that no penalty is warranted.",
        filename_patterns=[
            r"no\s*further\s*action",
            r"nfa",
        ],
        content_indicators=[
            "no further action",
            "investigated",
            "no penalty",
        ],
        schemas=["document_header", "no_further_action", "signature"],
    ),
    FIADocumentType.PIT_LANE_SPEEDING: FIADocumentSchemaSet(
        document_type=FIADocumentType.PIT_LANE_SPEEDING,
        display_name="Pit Lane Speeding",
        description="Pit lane speeding infringement and fine.",
        filename_patterns=[
            r"pit\s*lane.*speed",
            r"speeding.*pit",
        ],
        content_indicators=[
            "pit lane",
            "speeding",
            "km/h",
            "fine",
            "speed limit",
        ],
        schemas=["document_header", "pit_lane_speeding", "signature"],
    ),
    FIADocumentType.DELETED_LAP_TIMES: FIADocumentSchemaSet(
        document_type=FIADocumentType.DELETED_LAP_TIMES,
        display_name="Deleted Lap Times",
        description="Lap times deleted due to track limits or violations.",
        filename_patterns=[
            r"deleted.*lap",
            r"lap.*deleted",
            r"track\s*limits",
        ],
        content_indicators=[
            "deleted",
            "lap time",
            "track limits",
            "turn",
        ],
        schemas=["document_header", "deleted_lap_times", "signature"],
    ),
    # -------------------------------------------------------------------------
    # Technical Reports
    # -------------------------------------------------------------------------
    FIADocumentType.NEW_PU_ELEMENTS: FIADocumentSchemaSet(
        document_type=FIADocumentType.NEW_PU_ELEMENTS,
        display_name="New PU Elements",
        description="New power unit elements introduced for competition.",
        filename_patterns=[
            r"new\s*pu\s*elements",
            r"power\s*unit.*new",
            r"pu.*introduced",
        ],
        content_indicators=[
            "new",
            "power unit",
            "pu elements",
            "ice",
            "mgu-h",
            "mgu-k",
        ],
        schemas=["document_header", "new_pu_elements", "signature"],
    ),
    FIADocumentType.PU_ELEMENTS_USED: FIADocumentSchemaSet(
        document_type=FIADocumentType.PU_ELEMENTS_USED,
        display_name="PU Elements Used",
        description="Power unit element usage per driver for the season.",
        filename_patterns=[
            r"pu\s*elements\s*used",
            r"power\s*unit.*used",
        ],
        content_indicators=[
            "pu elements",
            "used",
            "allocation",
            "season",
        ],
        schemas=["document_header", "pu_elements_used", "signature"],
    ),
    FIADocumentType.NEW_RNCS: FIADocumentSchemaSet(
        document_type=FIADocumentType.NEW_RNCS,
        display_name="New RNCs",
        description="New restricted number components introduced.",
        filename_patterns=[
            r"new\s*rnc",
            r"restricted.*component.*new",
            r"gearbox.*new",
        ],
        content_indicators=[
            "new",
            "rnc",
            "gearbox",
            "survival cell",
        ],
        schemas=["document_header", "new_rncs", "signature"],
    ),
    FIADocumentType.RNCS_USED: FIADocumentSchemaSet(
        document_type=FIADocumentType.RNCS_USED,
        display_name="RNCs Used",
        description="Restricted number component usage per driver.",
        filename_patterns=[
            r"rnc.*used",
            r"restricted.*component.*used",
        ],
        content_indicators=[
            "rnc",
            "used",
            "gearbox",
        ],
        schemas=["document_header", "rncs_used", "signature"],
    ),
    FIADocumentType.GEARBOX_EXCEPTION: FIADocumentSchemaSet(
        document_type=FIADocumentType.GEARBOX_EXCEPTION,
        display_name="Gearbox Exception",
        description="Gearbox change outside normal allocation.",
        filename_patterns=[
            r"gearbox.*rnc",
            r"gearbox.*exception",
            r"gearbox.*allocation",
        ],
        content_indicators=[
            "gearbox",
            "exception",
            "allocation",
            "force majeure",
        ],
        schemas=["document_header", "gearbox_exception", "signature"],
    ),
    FIADocumentType.SCRUTINEERING_REPORT: FIADocumentSchemaSet(
        document_type=FIADocumentType.SCRUTINEERING_REPORT,
        display_name="Scrutineering Report",
        description="Technical delegate's scrutineering report.",
        filename_patterns=[
            r"scrutineering",
            r"technical.*report",
        ],
        content_indicators=[
            "scrutineering",
            "technical",
            "inspection",
            "check",
        ],
        schemas=["document_header", "scrutineering_report", "signature"],
    ),
    FIADocumentType.SELF_SCRUTINEERING: FIADocumentSchemaSet(
        document_type=FIADocumentType.SELF_SCRUTINEERING,
        display_name="Self-Scrutineering Declaration",
        description="Team self-scrutineering declaration summary.",
        filename_patterns=[
            r"self.*scrutineering",
            r"declaration.*scrutineering",
        ],
        content_indicators=[
            "self scrutineering",
            "declaration",
            "submitted",
        ],
        schemas=["document_header", "self_scrutineering", "signature"],
    ),
    FIADocumentType.RACE_SCRUTINEERING: FIADocumentSchemaSet(
        document_type=FIADocumentType.RACE_SCRUTINEERING,
        display_name="Race Scrutineering Report",
        description="Technical checks performed after the race.",
        filename_patterns=[
            r"race.*scrutineering",
            r"post.*race.*scrutineering",
        ],
        content_indicators=[
            "race",
            "scrutineering",
            "fuel flow",
            "plank",
        ],
        schemas=["document_header", "race_scrutineering", "signature"],
    ),
    # -------------------------------------------------------------------------
    # Procedural Documents
    # -------------------------------------------------------------------------
    FIADocumentType.PARC_FERME: FIADocumentSchemaSet(
        document_type=FIADocumentType.PARC_FERME,
        display_name="Parc Fermé Changes",
        description="Changes made during parc fermé conditions.",
        filename_patterns=[
            r"parc\s*ferm[eé]",
            r"pf\s*changes",
        ],
        content_indicators=[
            "parc ferme",
            "changes",
            "authorized",
        ],
        schemas=["document_header", "parc_ferme", "signature"],
    ),
    FIADocumentType.RACE_DIRECTOR_NOTES: FIADocumentSchemaSet(
        document_type=FIADocumentType.RACE_DIRECTOR_NOTES,
        display_name="Race Director's Event Notes",
        description="Comprehensive event-specific notes from the Race Director.",
        filename_patterns=[
            r"race\s*director.*event\s*notes",
            r"rd.*event\s*notes",
            r"event\s*notes",
        ],
        content_indicators=[
            "race director",
            "event notes",
            "drs",
            "track limits",
        ],
        schemas=["document_header", "race_director_notes", "signature"],
    ),
    FIADocumentType.RACE_DIRECTOR_NOTE: FIADocumentSchemaSet(
        document_type=FIADocumentType.RACE_DIRECTOR_NOTE,
        display_name="Race Director's Note",
        description="Update or clarification from the Race Director.",
        filename_patterns=[
            r"race\s*director.*note(?!s)",
            r"rd\s*note(?!s)",
        ],
        content_indicators=[
            "race director",
            "note",
            "update",
            "clarification",
        ],
        schemas=["document_header", "race_director_note", "signature"],
    ),
    FIADocumentType.PRE_RACE_PROCEDURE: FIADocumentSchemaSet(
        document_type=FIADocumentType.PRE_RACE_PROCEDURE,
        display_name="Pre-Race Procedure",
        description="Schedule and positioning for pre-race activities.",
        filename_patterns=[
            r"pre.*race.*procedure",
            r"before.*race",
        ],
        content_indicators=[
            "pre-race",
            "procedure",
            "drivers parade",
            "national anthem",
        ],
        schemas=["document_header", "pre_race_procedure", "signature"],
    ),
    FIADocumentType.POST_RACE_PROCEDURE: FIADocumentSchemaSet(
        document_type=FIADocumentType.POST_RACE_PROCEDURE,
        display_name="Post-Race Procedure",
        description="Schedule for post-race activities.",
        filename_patterns=[
            r"post.*race.*procedure",
            r"after.*race",
        ],
        content_indicators=[
            "post-race",
            "procedure",
            "podium",
            "press conference",
        ],
        schemas=["document_header", "post_race_procedure", "signature"],
    ),
    FIADocumentType.POST_QUALIFYING_PROCEDURE: FIADocumentSchemaSet(
        document_type=FIADocumentType.POST_QUALIFYING_PROCEDURE,
        display_name="Post-Qualifying Procedure",
        description="Schedule for post-qualifying activities.",
        filename_patterns=[
            r"post.*qual.*procedure",
            r"after.*qual",
        ],
        content_indicators=[
            "post-qualifying",
            "procedure",
            "media pen",
        ],
        schemas=["document_header", "post_qualifying_procedure", "signature"],
    ),
    FIADocumentType.CURFEW_REPORT: FIADocumentSchemaSet(
        document_type=FIADocumentType.CURFEW_REPORT,
        display_name="Curfew Report",
        description="Report on curfew compliance and exceptions.",
        filename_patterns=[
            r"curfew",
        ],
        content_indicators=[
            "curfew",
            "exception",
            "personnel",
        ],
        schemas=["document_header", "curfew_report", "signature"],
    ),
    FIADocumentType.CIRCUIT_INFORMATION: FIADocumentSchemaSet(
        document_type=FIADocumentType.CIRCUIT_INFORMATION,
        display_name="Circuit Information",
        description="Track and circuit information for the event.",
        filename_patterns=[
            r"circuit.*map",
            r"circuit.*info",
            r"track.*info",
        ],
        content_indicators=[
            "circuit",
            "track",
            "length",
            "corners",
            "drs zones",
        ],
        schemas=["document_header", "circuit_information", "signature"],
    ),
}


def get_document_type_mapping(doc_type: FIADocumentType) -> FIADocumentSchemaSet | None:
    """Get the schema set mapping for a document type."""
    return DOCUMENT_TYPE_MAPPINGS.get(doc_type)


def get_all_document_types() -> list[FIADocumentSchemaSet]:
    """Get all document type mappings."""
    return list(DOCUMENT_TYPE_MAPPINGS.values())


__all__ = [
    "DOCUMENT_TYPE_MAPPINGS",
    "get_document_type_mapping",
    "get_all_document_types",
]
