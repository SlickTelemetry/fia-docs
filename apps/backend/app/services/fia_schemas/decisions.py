"""Stewards Decision Schemas - Infringement, Summons, No Further Action.

These schemas define the structure for stewards' decision documents
including penalties, summons, and investigation outcomes.
"""

from __future__ import annotations

from ...models.fia_schemas import FIADocumentType, FIASchema, FieldType, SchemaField

# =============================================================================
# Penalty Type Enumeration (as schema field)
# =============================================================================

PENALTY_TYPES = [
    "Time Penalty",
    "Grid Penalty",
    "Drive Through Penalty",
    "Stop and Go Penalty",
    "Fine",
    "Reprimand",
    "Disqualification",
    "Warning",
    "No Further Action",
    "Drop of Grid Positions",
]

SESSION_TYPES = [
    "Practice 1",
    "Practice 2",
    "Practice 3",
    "Qualifying",
    "Sprint Shootout",
    "Sprint",
    "Race",
]


# =============================================================================
# Summons Schema
# =============================================================================

SUMMONED_PERSON_SCHEMA = FIASchema(
    schema_id="summoned_person",
    schema_type="SummonedPerson",
    display_name="Summoned Person",
    description="Person required to attend stewards' hearing.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="role",
            type=FieldType.ENUM,
            description="Role of the person summoned",
            required=True,
            enum_values=["Driver", "Team Representative", "Technical Representative"],
        ),
        SchemaField(
            name="name",
            type=FieldType.STRING,
            description="Name of the person (may be unspecified)",
            required=False,
        ),
    ],
)

SUMMONS_SCHEMA = FIASchema(
    schema_id="summons",
    schema_type="Summons",
    display_name="Summons",
    description="Summons to appear before the stewards regarding an alleged offence.",
    is_base_schema=False,
    applies_to=[FIADocumentType.SUMMONS],
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number involved",
            required=True,
            extraction_hints=["No", "Car", "No / Driver"],
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver name",
            required=True,
            extraction_hints=["Driver", "No / Driver"],
        ),
        SchemaField(
            name="competitor",
            type=FieldType.STRING,
            description="Team/competitor name",
            required=True,
            extraction_hints=["Competitor", "Team", "Entrant"],
        ),
        SchemaField(
            name="persons_required",
            type=FieldType.ARRAY,
            description="People required to attend the hearing",
            required=True,
            array_item_schema="summoned_person",
        ),
        SchemaField(
            name="alleged_offence_description",
            type=FieldType.STRING,
            description="Description of the alleged offence",
            required=True,
            extraction_hints=["Reason", "Alleged", "Offence"],
        ),
        SchemaField(
            name="session",
            type=FieldType.ENUM,
            description="Session where offence occurred",
            required=False,
            enum_values=SESSION_TYPES,
        ),
        SchemaField(
            name="incident_time",
            type=FieldType.STRING,
            description="Time of the incident",
            required=False,
            extraction_hints=["Time of incident", "Incident time"],
        ),
        SchemaField(
            name="regulation_article",
            type=FieldType.STRING,
            description="Regulation article allegedly breached",
            required=False,
            extraction_hints=["Article", "Regulation"],
        ),
        SchemaField(
            name="hearing_time",
            type=FieldType.TIME,
            description="Time to report to stewards",
            required=True,
            format_hint="HH:MM",
            extraction_hints=["report to", "at"],
        ),
        SchemaField(
            name="hearing_location",
            type=FieldType.STRING,
            description="Location of the hearing",
            required=False,
            default_value="Stewards' Office",
        ),
        SchemaField(
            name="attachments",
            type=FieldType.ARRAY,
            description="Evidence attachments (Video, Telemetry, etc.)",
            required=False,
            array_item_type=FieldType.STRING,
        ),
    ],
)


# =============================================================================
# Infringement Decision Schema
# =============================================================================

INFRINGEMENT_DECISION_SCHEMA = FIASchema(
    schema_id="infringement_decision",
    schema_type="InfringementDecision",
    display_name="Infringement Decision",
    description="Stewards' decision on an infringement including penalties imposed.",
    is_base_schema=False,
    applies_to=[FIADocumentType.INFRINGEMENT_DECISION],
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number involved",
            required=True,
            extraction_hints=["No", "Car"],
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver name",
            required=True,
            extraction_hints=["Driver"],
        ),
        SchemaField(
            name="competitor",
            type=FieldType.STRING,
            description="Team/competitor name",
            required=True,
            extraction_hints=["Competitor", "Team"],
        ),
        SchemaField(
            name="incident_time",
            type=FieldType.STRING,
            description="Time of the incident",
            required=False,
            extraction_hints=["Time"],
        ),
        SchemaField(
            name="session",
            type=FieldType.ENUM,
            description="Session where incident occurred",
            required=True,
            enum_values=SESSION_TYPES,
            extraction_hints=["Session"],
        ),
        SchemaField(
            name="fact",
            type=FieldType.STRING,
            description="Description of what happened",
            required=True,
            extraction_hints=["Fact", "What happened"],
        ),
        SchemaField(
            name="offence_description",
            type=FieldType.STRING,
            description="Description of the offence",
            required=True,
            extraction_hints=["Offence"],
        ),
        SchemaField(
            name="regulation_references",
            type=FieldType.ARRAY,
            description="Regulations breached",
            required=False,
            array_item_schema="regulation_reference",
        ),
        SchemaField(
            name="penalty_type",
            type=FieldType.ENUM,
            description="Type of penalty imposed",
            required=True,
            enum_values=PENALTY_TYPES,
            extraction_hints=["Decision", "Penalty"],
        ),
        SchemaField(
            name="penalty_details",
            type=FieldType.STRING,
            description="Details of the penalty (e.g., '5 second time penalty', '3 place grid penalty')",
            required=True,
            extraction_hints=["Decision"],
        ),
        SchemaField(
            name="penalty_points",
            type=FieldType.INTEGER,
            description="License penalty points imposed (0-3 typically)",
            required=False,
            extraction_hints=["penalty points", "licence points"],
        ),
        SchemaField(
            name="total_penalty_points",
            type=FieldType.INTEGER,
            description="Cumulative penalty points over 12 months",
            required=False,
            extraction_hints=["total", "12 months"],
        ),
        SchemaField(
            name="fine_amount",
            type=FieldType.NUMBER,
            description="Fine amount in EUR",
            required=False,
            extraction_hints=["EUR", "fine"],
        ),
        SchemaField(
            name="reason",
            type=FieldType.STRING,
            description="Detailed explanation/justification for the decision",
            required=True,
            extraction_hints=["Reason"],
        ),
        SchemaField(
            name="competitors_informed",
            type=FieldType.STRING,
            description="Who was informed of the decision",
            required=False,
            extraction_hints=["informed"],
        ),
        SchemaField(
            name="right_of_appeal",
            type=FieldType.BOOLEAN,
            description="Whether there is a right of appeal",
            required=False,
            default_value=True,
        ),
        SchemaField(
            name="appeal_deadline",
            type=FieldType.STRING,
            description="Deadline for appeal",
            required=False,
            extraction_hints=["appeal", "deadline"],
        ),
    ],
)


# =============================================================================
# No Further Action Decision Schema
# =============================================================================

NO_FURTHER_ACTION_SCHEMA = FIASchema(
    schema_id="no_further_action",
    schema_type="NoFurtherActionDecision",
    display_name="No Further Action Decision",
    description="Stewards' decision that no penalty is warranted.",
    is_base_schema=False,
    applies_to=[FIADocumentType.NO_FURTHER_ACTION],
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number investigated",
            required=True,
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver name",
            required=True,
        ),
        SchemaField(
            name="competitor",
            type=FieldType.STRING,
            description="Team/competitor name",
            required=True,
        ),
        SchemaField(
            name="incident_time",
            type=FieldType.STRING,
            description="Time of the incident",
            required=False,
        ),
        SchemaField(
            name="session",
            type=FieldType.ENUM,
            description="Session where incident occurred",
            required=True,
            enum_values=SESSION_TYPES,
        ),
        SchemaField(
            name="fact",
            type=FieldType.STRING,
            description="Description of the investigated incident",
            required=True,
        ),
        SchemaField(
            name="decision",
            type=FieldType.STRING,
            description="Decision outcome (always 'No Further Action')",
            required=True,
            default_value="No Further Action",
        ),
        SchemaField(
            name="reason",
            type=FieldType.STRING,
            description="Explanation for why no action is taken",
            required=True,
        ),
    ],
)


# =============================================================================
# Pit Lane Speeding Decision Schema
# =============================================================================

PIT_LANE_SPEEDING_SCHEMA = FIASchema(
    schema_id="pit_lane_speeding",
    schema_type="PitLaneSpeedingDecision",
    display_name="Pit Lane Speeding Decision",
    description="Stewards' decision for pit lane speeding infringement with fine calculation.",
    is_base_schema=False,
    applies_to=[FIADocumentType.PIT_LANE_SPEEDING],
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
            name="competitor",
            type=FieldType.STRING,
            description="Team/competitor name",
            required=True,
        ),
        SchemaField(
            name="session",
            type=FieldType.ENUM,
            description="Session where speeding occurred",
            required=True,
            enum_values=SESSION_TYPES,
        ),
        SchemaField(
            name="speed_recorded",
            type=FieldType.NUMBER,
            description="Speed recorded in km/h",
            required=True,
            extraction_hints=["speed", "recorded", "km/h"],
        ),
        SchemaField(
            name="speed_limit",
            type=FieldType.NUMBER,
            description="Pit lane speed limit (typically 60 or 80 km/h)",
            required=True,
            extraction_hints=["limit", "km/h"],
        ),
        SchemaField(
            name="speed_excess",
            type=FieldType.NUMBER,
            description="Amount over limit in km/h",
            required=True,
            extraction_hints=["excess", "over"],
        ),
        SchemaField(
            name="base_fine",
            type=FieldType.NUMBER,
            description="Base fine amount in EUR",
            required=False,
        ),
        SchemaField(
            name="per_kph_fine",
            type=FieldType.NUMBER,
            description="Fine per km/h over limit",
            required=False,
        ),
        SchemaField(
            name="total_fine",
            type=FieldType.NUMBER,
            description="Total fine amount in EUR",
            required=True,
            extraction_hints=["fine", "EUR"],
        ),
        SchemaField(
            name="regulation_references",
            type=FieldType.ARRAY,
            description="Regulations breached",
            required=False,
            array_item_schema="regulation_reference",
        ),
    ],
)


# =============================================================================
# Deleted Lap Times Schema
# =============================================================================

LAP_TIME_DELETION_SCHEMA = FIASchema(
    schema_id="lap_time_deletion",
    schema_type="LapTimeDeletion",
    display_name="Lap Time Deletion",
    description="Individual lap time deletion entry.",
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
            name="lap_number",
            type=FieldType.INTEGER,
            description="Lap number deleted",
            required=True,
        ),
        SchemaField(
            name="deleted_time",
            type=FieldType.LAP_TIME,
            description="The deleted lap time",
            required=False,
            format_hint="M:SS.sss",
        ),
        SchemaField(
            name="reason",
            type=FieldType.ENUM,
            description="Reason for deletion",
            required=True,
            enum_values=[
                "Track Limits",
                "Yellow Flag",
                "Red Flag",
                "Chequered Flag",
                "Safety Car",
                "VSC",
                "Other",
            ],
        ),
        SchemaField(
            name="turn_number",
            type=FieldType.INTEGER,
            description="Turn where violation occurred",
            required=False,
        ),
        SchemaField(
            name="session_segment",
            type=FieldType.ENUM,
            description="Qualifying segment (if applicable)",
            required=False,
            enum_values=["Q1", "Q2", "Q3"],
        ),
    ],
)

DELETED_LAP_TIMES_SCHEMA = FIASchema(
    schema_id="deleted_lap_times",
    schema_type="DeletedLapTimes",
    display_name="Deleted Lap Times",
    description="List of lap times deleted due to track limits or other violations.",
    is_base_schema=False,
    applies_to=[FIADocumentType.DELETED_LAP_TIMES],
    fields=[
        SchemaField(
            name="session",
            type=FieldType.ENUM,
            description="Session where deletions occurred",
            required=True,
            enum_values=["Qualifying", "Race", "Practice", "Sprint Shootout"],
        ),
        SchemaField(
            name="deletions",
            type=FieldType.ARRAY,
            description="List of deleted lap times",
            required=True,
            array_item_schema="lap_time_deletion",
        ),
        SchemaField(
            name="track_limits_definition",
            type=FieldType.STRING,
            description="Reference to track limits article",
            required=False,
            default_value="Art. 33.3",
        ),
    ],
)


# =============================================================================
# Exports
# =============================================================================

DECISION_SCHEMAS = {
    # Nested schemas
    "summoned_person": SUMMONED_PERSON_SCHEMA,
    "lap_time_deletion": LAP_TIME_DELETION_SCHEMA,
    # Main document schemas
    "summons": SUMMONS_SCHEMA,
    "infringement_decision": INFRINGEMENT_DECISION_SCHEMA,
    "no_further_action": NO_FURTHER_ACTION_SCHEMA,
    "pit_lane_speeding": PIT_LANE_SPEEDING_SCHEMA,
    "deleted_lap_times": DELETED_LAP_TIMES_SCHEMA,
}

__all__ = [
    "SUMMONS_SCHEMA",
    "INFRINGEMENT_DECISION_SCHEMA",
    "NO_FURTHER_ACTION_SCHEMA",
    "PIT_LANE_SPEEDING_SCHEMA",
    "DELETED_LAP_TIMES_SCHEMA",
    "DECISION_SCHEMAS",
]
