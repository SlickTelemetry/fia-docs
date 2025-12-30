"""Procedural Document Schemas - Parc Fermé, Race Director, Curfew.

These schemas define the structure for procedural and administrative
documents including parc fermé changes, race director notes, and curfews.
"""

from __future__ import annotations

from ...models.fia_schemas import FIADocumentType, FIASchema, FieldType, SchemaField

# =============================================================================
# Parc Fermé Schemas
# =============================================================================

PARC_FERME_CATEGORIES = [
    "Aerodynamic Components",
    "Suspension",
    "Cooling",
    "Power Unit",
    "Gearbox",
    "Brake System",
    "Setup Parameters",
    "Safety Equipment",
    "Software",
]

CHANGE_ITEM_SCHEMA = FIASchema(
    schema_id="change_item",
    schema_type="ChangeItem",
    display_name="Change Item",
    description="Individual component change in parc fermé.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="category",
            type=FieldType.ENUM,
            description="Component category",
            required=True,
            enum_values=PARC_FERME_CATEGORIES,
        ),
        SchemaField(
            name="component",
            type=FieldType.STRING,
            description="Specific component changed",
            required=True,
        ),
        SchemaField(
            name="change_type",
            type=FieldType.ENUM,
            description="Type of change",
            required=True,
            enum_values=["Replacement", "Adjustment", "Repair"],
        ),
        SchemaField(
            name="reason",
            type=FieldType.STRING,
            description="Reason for the change",
            required=True,
        ),
        SchemaField(
            name="regulation_reference",
            type=FieldType.STRING,
            description="Regulation allowing the change",
            required=False,
        ),
    ],
)

PARC_FERME_CHANGE_SCHEMA = FIASchema(
    schema_id="parc_ferme_change",
    schema_type="ParcFermeChange",
    display_name="Parc Fermé Change",
    description="Changes made to a car during parc fermé.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number",
            required=True,
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver name",
            required=True,
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
        ),
        SchemaField(
            name="changes_made",
            type=FieldType.ARRAY,
            description="List of changes made",
            required=True,
            array_item_schema="change_item",
        ),
        SchemaField(
            name="authorization",
            type=FieldType.ENUM,
            description="How change was authorized",
            required=True,
            enum_values=["Pre-Approved", "Technical Delegate Approved", "Steward Approved"],
        ),
    ],
)

PARC_FERME_SCHEMA = FIASchema(
    schema_id="parc_ferme",
    schema_type="ParcFermeChanges",
    display_name="Parc Fermé Changes",
    description="Document listing all parc fermé changes.",
    is_base_schema=False,
    applies_to=[FIADocumentType.PARC_FERME],
    fields=[
        SchemaField(
            name="changes",
            type=FieldType.ARRAY,
            description="List of changes per car",
            required=True,
            array_item_schema="parc_ferme_change",
        ),
        SchemaField(
            name="no_changes_declared",
            type=FieldType.ARRAY,
            description="Car numbers with no changes",
            required=False,
            array_item_type=FieldType.INTEGER,
        ),
    ],
)


# =============================================================================
# Race Director Schemas
# =============================================================================

EVENT_NOTES_SUBSECTION_SCHEMA = FIASchema(
    schema_id="event_notes_subsection",
    schema_type="EventNotesSubsection",
    display_name="Event Notes Subsection",
    description="Subsection within race director's event notes.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="reference",
            type=FieldType.STRING,
            description="Section reference (e.g., '1.1', '2.3.4')",
            required=True,
        ),
        SchemaField(
            name="description",
            type=FieldType.STRING,
            description="Content of the subsection",
            required=True,
        ),
        SchemaField(
            name="location",
            type=FieldType.STRING,
            description="Track location if applicable (e.g., 'Turn 1')",
            required=False,
        ),
        SchemaField(
            name="purpose",
            type=FieldType.STRING,
            description="Purpose of the note (e.g., 'DRS Detection', 'Track Limits')",
            required=False,
        ),
    ],
)

EVENT_NOTES_SECTION_SCHEMA = FIASchema(
    schema_id="event_notes_section",
    schema_type="EventNotesSection",
    display_name="Event Notes Section",
    description="Section within race director's event notes.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="section_number",
            type=FieldType.INTEGER,
            description="Section number",
            required=True,
        ),
        SchemaField(
            name="title",
            type=FieldType.STRING,
            description="Section title",
            required=True,
        ),
        SchemaField(
            name="content",
            type=FieldType.STRING,
            description="Section content (if simple text)",
            required=False,
        ),
        SchemaField(
            name="subsections",
            type=FieldType.ARRAY,
            description="Subsections (if structured)",
            required=False,
            array_item_schema="event_notes_subsection",
        ),
    ],
)

RACE_DIRECTOR_EVENT_NOTES_SCHEMA = FIASchema(
    schema_id="race_director_notes",
    schema_type="RaceDirectorEventNotes",
    display_name="Race Director's Event Notes",
    description="Comprehensive event-specific notes from the Race Director.",
    is_base_schema=False,
    applies_to=[FIADocumentType.RACE_DIRECTOR_NOTES],
    fields=[
        SchemaField(
            name="document_version",
            type=FieldType.INTEGER,
            description="Version number (1, 2, 3... for updates)",
            required=False,
            default_value=1,
        ),
        SchemaField(
            name="sections",
            type=FieldType.ARRAY,
            description="List of sections in the notes",
            required=True,
            array_item_schema="event_notes_section",
        ),
        SchemaField(
            name="circuit_map_reference",
            type=FieldType.STRING,
            description="Reference to circuit map document",
            required=False,
        ),
        SchemaField(
            name="attachments",
            type=FieldType.ARRAY,
            description="List of attached documents",
            required=False,
            array_item_type=FieldType.STRING,
        ),
    ],
)

RACE_DIRECTOR_NOTE_SCHEMA = FIASchema(
    schema_id="race_director_note",
    schema_type="RaceDirectorNote",
    display_name="Race Director's Note",
    description="Update or clarification from the Race Director.",
    is_base_schema=False,
    applies_to=[FIADocumentType.RACE_DIRECTOR_NOTE],
    fields=[
        SchemaField(
            name="subject",
            type=FieldType.STRING,
            description="Brief subject/topic",
            required=True,
        ),
        SchemaField(
            name="content",
            type=FieldType.STRING,
            description="Full text of the note",
            required=True,
        ),
        SchemaField(
            name="effective_from",
            type=FieldType.STRING,
            description="When the change takes effect",
            required=False,
        ),
        SchemaField(
            name="supersedes",
            type=FieldType.INTEGER,
            description="Document number being replaced (if any)",
            required=False,
        ),
        SchemaField(
            name="attachments",
            type=FieldType.ARRAY,
            description="List of attached documents",
            required=False,
            array_item_type=FieldType.STRING,
        ),
    ],
)


# =============================================================================
# Pre/Post Race Procedure Schemas
# =============================================================================

PROCEDURE_ITEM_SCHEMA = FIASchema(
    schema_id="procedure_item",
    schema_type="ProcedureItem",
    display_name="Procedure Item",
    description="Single item in a procedure schedule.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="time_before_race",
            type=FieldType.STRING,
            description="Time relative to race start (e.g., '-45:00', '-30:00')",
            required=False,
            format_hint="-MM:SS",
        ),
        SchemaField(
            name="time",
            type=FieldType.TIME,
            description="Absolute time (if not relative)",
            required=False,
            format_hint="HH:MM",
        ),
        SchemaField(
            name="activity",
            type=FieldType.STRING,
            description="Activity description",
            required=True,
        ),
        SchemaField(
            name="location",
            type=FieldType.STRING,
            description="Location of activity",
            required=False,
        ),
        SchemaField(
            name="participants",
            type=FieldType.ARRAY,
            description="Who is involved",
            required=False,
            array_item_type=FieldType.STRING,
        ),
    ],
)

DRIVER_POSITION_SCHEMA = FIASchema(
    schema_id="driver_position",
    schema_type="DriverPosition",
    display_name="Driver Position",
    description="Driver position for ceremonies.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number",
            required=True,
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver name",
            required=True,
        ),
        SchemaField(
            name="position_number",
            type=FieldType.INTEGER,
            description="Assigned position number",
            required=True,
        ),
        SchemaField(
            name="row",
            type=FieldType.INTEGER,
            description="Row number (for grid anthem)",
            required=False,
        ),
        SchemaField(
            name="column",
            type=FieldType.INTEGER,
            description="Column number (for grid anthem)",
            required=False,
        ),
    ],
)

PRE_RACE_PROCEDURE_SCHEMA = FIASchema(
    schema_id="pre_race_procedure",
    schema_type="PreRaceProcedure",
    display_name="Pre-Race Procedure",
    description="Schedule and positioning for pre-race activities.",
    is_base_schema=False,
    applies_to=[FIADocumentType.PRE_RACE_PROCEDURE],
    fields=[
        SchemaField(
            name="schedule",
            type=FieldType.ARRAY,
            description="Timed schedule of activities",
            required=True,
            array_item_schema="procedure_item",
        ),
        SchemaField(
            name="drivers_parade_positions",
            type=FieldType.ARRAY,
            description="Driver positions for parade",
            required=False,
            array_item_schema="driver_position",
        ),
        SchemaField(
            name="grid_anthem_positions",
            type=FieldType.ARRAY,
            description="Driver positions for national anthem",
            required=False,
            array_item_schema="driver_position",
        ),
    ],
)

POST_RACE_PROCEDURE_SCHEMA = FIASchema(
    schema_id="post_race_procedure",
    schema_type="PostRaceProcedure",
    display_name="Post-Race Procedure",
    description="Schedule for post-race activities.",
    is_base_schema=False,
    applies_to=[FIADocumentType.POST_RACE_PROCEDURE],
    fields=[
        SchemaField(
            name="parc_ferme_procedure",
            type=FieldType.ARRAY,
            description="Parc fermé entry procedure",
            required=False,
            array_item_schema="procedure_item",
        ),
        SchemaField(
            name="podium_procedure",
            type=FieldType.ARRAY,
            description="Podium ceremony procedure",
            required=False,
            array_item_schema="procedure_item",
        ),
        SchemaField(
            name="media_activities",
            type=FieldType.ARRAY,
            description="Media activities schedule",
            required=False,
            array_item_schema="procedure_item",
        ),
    ],
)

POST_QUALIFYING_PROCEDURE_SCHEMA = FIASchema(
    schema_id="post_qualifying_procedure",
    schema_type="PostQualifyingProcedure",
    display_name="Post-Qualifying Procedure",
    description="Schedule for post-qualifying activities.",
    is_base_schema=False,
    applies_to=[FIADocumentType.POST_QUALIFYING_PROCEDURE],
    fields=[
        SchemaField(
            name="parc_ferme_entry",
            type=FieldType.ARRAY,
            description="Parc fermé entry procedure",
            required=False,
            array_item_schema="procedure_item",
        ),
        SchemaField(
            name="media_pen_activities",
            type=FieldType.ARRAY,
            description="Media pen activities",
            required=False,
            array_item_schema="procedure_item",
        ),
        SchemaField(
            name="press_conference_time",
            type=FieldType.TIME,
            description="Press conference time",
            required=False,
            format_hint="HH:MM",
        ),
        SchemaField(
            name="press_conference_location",
            type=FieldType.STRING,
            description="Press conference location",
            required=False,
        ),
        SchemaField(
            name="press_conference_participants",
            type=FieldType.ARRAY,
            description="Press conference participants (usually 'Top 3 Qualifiers')",
            required=False,
            array_item_type=FieldType.STRING,
        ),
    ],
)


# =============================================================================
# Curfew Schemas
# =============================================================================

CURFEW_EXCEPTION_SCHEMA = FIASchema(
    schema_id="curfew_exception",
    schema_type="CurfewException",
    display_name="Curfew Exception",
    description="Individual curfew exception used by a team.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number",
            required=True,
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
        ),
        SchemaField(
            name="exception_number",
            type=FieldType.INTEGER,
            description="Which exception this is (1st, 2nd, 3rd, 4th)",
            required=True,
        ),
        SchemaField(
            name="reason",
            type=FieldType.STRING,
            description="Reason for using exception",
            required=False,
        ),
    ],
)

TEAM_CURFEW_STATUS_SCHEMA = FIASchema(
    schema_id="team_curfew_status",
    schema_type="TeamCurfewStatus",
    display_name="Team Curfew Status",
    description="Curfew exception status for a team.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
        ),
        SchemaField(
            name="car_numbers",
            type=FieldType.ARRAY,
            description="Car numbers",
            required=True,
            array_item_type=FieldType.INTEGER,
        ),
        SchemaField(
            name="exceptions_used_total",
            type=FieldType.INTEGER,
            description="Total exceptions used this season",
            required=True,
        ),
        SchemaField(
            name="exceptions_remaining",
            type=FieldType.INTEGER,
            description="Exceptions remaining (out of 4)",
            required=True,
        ),
    ],
)

CURFEW_REPORT_SCHEMA = FIASchema(
    schema_id="curfew_report",
    schema_type="CurfewReport",
    display_name="Curfew Report",
    description="Report on curfew compliance and exceptions.",
    is_base_schema=False,
    applies_to=[FIADocumentType.CURFEW_REPORT],
    fields=[
        SchemaField(
            name="curfew_start_time",
            type=FieldType.TIME,
            description="Curfew start time",
            required=True,
            format_hint="HH:MM",
        ),
        SchemaField(
            name="curfew_end_time",
            type=FieldType.TIME,
            description="Curfew end time",
            required=True,
            format_hint="HH:MM",
        ),
        SchemaField(
            name="curfew_date",
            type=FieldType.DATE,
            description="Date of curfew",
            required=True,
            format_hint="YYYY-MM-DD",
        ),
        SchemaField(
            name="exceptions_used",
            type=FieldType.ARRAY,
            description="Exceptions used this curfew",
            required=False,
            array_item_schema="curfew_exception",
        ),
        SchemaField(
            name="team_status",
            type=FieldType.ARRAY,
            description="Status of each team's exceptions",
            required=False,
            array_item_schema="team_curfew_status",
        ),
    ],
)


# =============================================================================
# Circuit Information Schema
# =============================================================================

CIRCUIT_INFO_SCHEMA = FIASchema(
    schema_id="circuit_information",
    schema_type="CircuitInformation",
    display_name="Circuit Information",
    description="Track and circuit information for the event.",
    is_base_schema=False,
    applies_to=[FIADocumentType.CIRCUIT_INFORMATION],
    fields=[
        SchemaField(
            name="circuit_name",
            type=FieldType.STRING,
            description="Official circuit name",
            required=True,
        ),
        SchemaField(
            name="circuit_location",
            type=FieldType.STRING,
            description="City/town location",
            required=True,
        ),
        SchemaField(
            name="circuit_country",
            type=FieldType.STRING,
            description="Country",
            required=True,
        ),
        SchemaField(
            name="circuit_length_km",
            type=FieldType.NUMBER,
            description="Track length in kilometers",
            required=True,
        ),
        SchemaField(
            name="race_distance_laps",
            type=FieldType.INTEGER,
            description="Race distance in laps",
            required=True,
        ),
        SchemaField(
            name="race_distance_km",
            type=FieldType.NUMBER,
            description="Race distance in kilometers",
            required=True,
        ),
        SchemaField(
            name="pit_lane_speed_limit",
            type=FieldType.INTEGER,
            description="Pit lane speed limit in km/h",
            required=False,
            default_value=60,
        ),
        SchemaField(
            name="drs_zones_count",
            type=FieldType.INTEGER,
            description="Number of DRS zones",
            required=False,
        ),
        SchemaField(
            name="corners_count",
            type=FieldType.INTEGER,
            description="Number of corners",
            required=False,
        ),
    ],
)


# =============================================================================
# Exports
# =============================================================================

PROCEDURAL_SCHEMAS = {
    # Nested schemas
    "change_item": CHANGE_ITEM_SCHEMA,
    "parc_ferme_change": PARC_FERME_CHANGE_SCHEMA,
    "event_notes_subsection": EVENT_NOTES_SUBSECTION_SCHEMA,
    "event_notes_section": EVENT_NOTES_SECTION_SCHEMA,
    "procedure_item": PROCEDURE_ITEM_SCHEMA,
    "driver_position": DRIVER_POSITION_SCHEMA,
    "curfew_exception": CURFEW_EXCEPTION_SCHEMA,
    "team_curfew_status": TEAM_CURFEW_STATUS_SCHEMA,
    # Main document schemas
    "parc_ferme": PARC_FERME_SCHEMA,
    "race_director_notes": RACE_DIRECTOR_EVENT_NOTES_SCHEMA,
    "race_director_note": RACE_DIRECTOR_NOTE_SCHEMA,
    "pre_race_procedure": PRE_RACE_PROCEDURE_SCHEMA,
    "post_race_procedure": POST_RACE_PROCEDURE_SCHEMA,
    "post_qualifying_procedure": POST_QUALIFYING_PROCEDURE_SCHEMA,
    "curfew_report": CURFEW_REPORT_SCHEMA,
    "circuit_information": CIRCUIT_INFO_SCHEMA,
}

__all__ = [
    "PARC_FERME_SCHEMA",
    "RACE_DIRECTOR_EVENT_NOTES_SCHEMA",
    "RACE_DIRECTOR_NOTE_SCHEMA",
    "PRE_RACE_PROCEDURE_SCHEMA",
    "POST_RACE_PROCEDURE_SCHEMA",
    "POST_QUALIFYING_PROCEDURE_SCHEMA",
    "CURFEW_REPORT_SCHEMA",
    "CIRCUIT_INFO_SCHEMA",
    "PROCEDURAL_SCHEMAS",
]
