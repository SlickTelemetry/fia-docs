"""Classification Schemas - Practice, Qualifying, Sprint, Race.

These schemas define the structure for session classification documents
that contain timing results, positions, and lap information.
"""

from __future__ import annotations

from ...models.fia_schemas import FIADocumentType, FIASchema, FieldType, SchemaField

# =============================================================================
# Practice Result Schema (nested)
# =============================================================================

PRACTICE_RESULT_SCHEMA = FIASchema(
    schema_id="practice_result",
    schema_type="PracticeResult",
    display_name="Practice Result",
    description="Individual driver result in a practice session.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="position",
            type=FieldType.INTEGER,
            description="Finishing position (1, 2, 3...)",
            required=True,
            extraction_hints=["Pos", "Position", "#"],
        ),
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number (1-99)",
            required=True,
            extraction_hints=["No", "Car", "Number"],
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver full name",
            required=True,
            extraction_hints=["Driver", "Name"],
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
            extraction_hints=["Team", "Constructor", "Entrant"],
        ),
        SchemaField(
            name="best_lap_time",
            type=FieldType.LAP_TIME,
            description="Best lap time (M:SS.sss format)",
            required=False,
            format_hint="M:SS.sss",
            extraction_hints=["Time", "Best", "Lap Time"],
        ),
        SchemaField(
            name="gap_to_leader",
            type=FieldType.STRING,
            description="Time gap to leader (+S.sss format, null for P1)",
            required=False,
            format_hint="+S.sss",
            extraction_hints=["Gap", "Diff", "+"],
        ),
        SchemaField(
            name="laps_completed",
            type=FieldType.INTEGER,
            description="Number of laps completed in session",
            required=False,
            extraction_hints=["Laps", "Lap Count"],
        ),
    ],
)


# =============================================================================
# Not Classified Entry Schema (nested)
# =============================================================================

NOT_CLASSIFIED_ENTRY_SCHEMA = FIASchema(
    schema_id="not_classified_entry",
    schema_type="NotClassifiedEntry",
    display_name="Not Classified Entry",
    description="Driver who did not complete classification requirements.",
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
            description="Driver full name",
            required=True,
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
        ),
        SchemaField(
            name="reason",
            type=FieldType.STRING,
            description="Reason for not being classified (e.g., 'No time set', 'Mechanical failure')",
            required=False,
        ),
    ],
)


# =============================================================================
# Practice Classification Schema
# =============================================================================

PRACTICE_CLASSIFICATION_SCHEMA = FIASchema(
    schema_id="practice_classification",
    schema_type="PracticeClassification",
    display_name="Practice Classification",
    description="Session results for Practice 1, 2, or 3 including times, gaps, and lap counts.",
    is_base_schema=False,
    applies_to=[FIADocumentType.PRACTICE_CLASSIFICATION],
    fields=[
        SchemaField(
            name="session",
            type=FieldType.ENUM,
            description="Practice session identifier",
            required=True,
            enum_values=["P1", "P2", "P3", "Practice 1", "Practice 2", "Practice 3"],
            extraction_hints=["Session", "Practice"],
        ),
        SchemaField(
            name="classification_type",
            type=FieldType.ENUM,
            description="Whether results are provisional or final",
            required=False,
            enum_values=["Provisional", "Final"],
            default_value="Final",
        ),
        SchemaField(
            name="results",
            type=FieldType.ARRAY,
            description="Ordered list of driver results",
            required=True,
            array_item_schema="practice_result",
        ),
        SchemaField(
            name="not_classified",
            type=FieldType.ARRAY,
            description="Drivers who did not set a time",
            required=False,
            array_item_schema="not_classified_entry",
        ),
    ],
)


# =============================================================================
# Qualifying Result Schema (nested)
# =============================================================================

QUALIFYING_RESULT_SCHEMA = FIASchema(
    schema_id="qualifying_result",
    schema_type="QualifyingResult",
    display_name="Qualifying Result",
    description="Individual driver result in qualifying session.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="position",
            type=FieldType.INTEGER,
            description="Final grid position",
            required=True,
            extraction_hints=["Pos", "Position"],
        ),
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number",
            required=True,
            extraction_hints=["No", "Car"],
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver full name",
            required=True,
            extraction_hints=["Driver"],
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
            extraction_hints=["Team", "Entrant"],
        ),
        SchemaField(
            name="q1_time",
            type=FieldType.LAP_TIME,
            description="Q1 best lap time",
            required=False,
            format_hint="M:SS.sss",
            extraction_hints=["Q1", "Q1 Time"],
        ),
        SchemaField(
            name="q2_time",
            type=FieldType.LAP_TIME,
            description="Q2 best lap time (null if eliminated in Q1)",
            required=False,
            format_hint="M:SS.sss",
            extraction_hints=["Q2", "Q2 Time"],
        ),
        SchemaField(
            name="q3_time",
            type=FieldType.LAP_TIME,
            description="Q3 best lap time (null if eliminated in Q1/Q2)",
            required=False,
            format_hint="M:SS.sss",
            extraction_hints=["Q3", "Q3 Time"],
        ),
        SchemaField(
            name="laps_completed",
            type=FieldType.INTEGER,
            description="Total laps completed across all sessions",
            required=False,
            extraction_hints=["Laps"],
        ),
        SchemaField(
            name="gap_to_pole",
            type=FieldType.STRING,
            description="Gap to pole position",
            required=False,
            format_hint="+S.sss",
            extraction_hints=["Gap"],
        ),
    ],
)


# =============================================================================
# Qualifying Classification Schema
# =============================================================================

QUALIFYING_CLASSIFICATION_SCHEMA = FIASchema(
    schema_id="qualifying_classification",
    schema_type="QualifyingClassification",
    display_name="Qualifying Classification",
    description="Complete qualifying session results with Q1/Q2/Q3 times.",
    is_base_schema=False,
    applies_to=[FIADocumentType.QUALIFYING_CLASSIFICATION],
    fields=[
        SchemaField(
            name="classification_type",
            type=FieldType.ENUM,
            description="Whether results are provisional or final",
            required=True,
            enum_values=["Provisional", "Final"],
            extraction_hints=["Provisional", "Final"],
        ),
        SchemaField(
            name="results",
            type=FieldType.ARRAY,
            description="Ordered list of driver results",
            required=True,
            array_item_schema="qualifying_result",
        ),
        SchemaField(
            name="not_classified",
            type=FieldType.ARRAY,
            description="Drivers who did not participate or set a time",
            required=False,
            array_item_schema="not_classified_entry",
        ),
        SchemaField(
            name="notes",
            type=FieldType.ARRAY,
            description="Additional notes or amendments",
            required=False,
            array_item_type=FieldType.STRING,
        ),
    ],
)


# =============================================================================
# Race Result Schema (nested)
# =============================================================================

RACE_RESULT_SCHEMA = FIASchema(
    schema_id="race_result",
    schema_type="RaceResult",
    display_name="Race Result",
    description="Individual driver result in the race.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="position",
            type=FieldType.INTEGER,
            description="Finishing position",
            required=True,
            extraction_hints=["Pos", "Position"],
        ),
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number",
            required=True,
            extraction_hints=["No", "Car"],
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver full name",
            required=True,
            extraction_hints=["Driver"],
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
            extraction_hints=["Team", "Entrant"],
        ),
        SchemaField(
            name="laps_completed",
            type=FieldType.INTEGER,
            description="Number of laps completed",
            required=True,
            extraction_hints=["Laps"],
        ),
        SchemaField(
            name="total_time",
            type=FieldType.STRING,
            description="Total race time (H:MM:SS.sss) or gap (+N Lap(s))",
            required=True,
            extraction_hints=["Time", "Total Time"],
        ),
        SchemaField(
            name="gap_to_winner",
            type=FieldType.STRING,
            description="Gap to race winner (+SS.sss or +N Lap(s))",
            required=False,
            extraction_hints=["Gap", "+"],
        ),
        SchemaField(
            name="best_lap_time",
            type=FieldType.LAP_TIME,
            description="Best lap time during race",
            required=False,
            format_hint="M:SS.sss",
            extraction_hints=["Best Lap", "Fastest Lap"],
        ),
        SchemaField(
            name="best_lap_number",
            type=FieldType.INTEGER,
            description="Lap number of best lap",
            required=False,
            extraction_hints=["On Lap"],
        ),
        SchemaField(
            name="average_speed_kph",
            type=FieldType.NUMBER,
            description="Average speed in km/h",
            required=False,
            extraction_hints=["Avg Speed", "Average"],
        ),
        SchemaField(
            name="points_awarded",
            type=FieldType.NUMBER,
            description="Championship points awarded (0-26)",
            required=False,
            extraction_hints=["Points", "Pts"],
        ),
    ],
)


# =============================================================================
# Race Not Classified Schema (nested)
# =============================================================================

RACE_NOT_CLASSIFIED_SCHEMA = FIASchema(
    schema_id="race_not_classified",
    schema_type="RaceNotClassified",
    display_name="Race Not Classified",
    description="Driver who did not finish or was not classified in the race.",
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
            description="Driver full name",
            required=True,
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
        ),
        SchemaField(
            name="laps_completed",
            type=FieldType.INTEGER,
            description="Number of laps completed before retirement",
            required=False,
        ),
        SchemaField(
            name="reason",
            type=FieldType.ENUM,
            description="Classification status",
            required=True,
            enum_values=["DNF", "DNS", "DSQ", "Retired"],
        ),
        SchemaField(
            name="details",
            type=FieldType.STRING,
            description="Detailed reason (e.g., 'Collision', 'Engine failure')",
            required=False,
        ),
    ],
)


# =============================================================================
# Fastest Lap Schema (nested)
# =============================================================================

FASTEST_LAP_SCHEMA = FIASchema(
    schema_id="fastest_lap",
    schema_type="FastestLap",
    display_name="Fastest Lap",
    description="Information about the fastest lap of the race.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number of fastest lap holder",
            required=True,
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver who set fastest lap",
            required=True,
        ),
        SchemaField(
            name="lap_number",
            type=FieldType.INTEGER,
            description="Lap number when fastest lap was set",
            required=True,
        ),
        SchemaField(
            name="lap_time",
            type=FieldType.LAP_TIME,
            description="Fastest lap time",
            required=True,
            format_hint="M:SS.sss",
        ),
        SchemaField(
            name="average_speed_kph",
            type=FieldType.NUMBER,
            description="Average speed during fastest lap",
            required=False,
        ),
    ],
)


# =============================================================================
# Race Classification Schema
# =============================================================================

RACE_CLASSIFICATION_SCHEMA = FIASchema(
    schema_id="race_classification",
    schema_type="RaceClassification",
    display_name="Race Classification",
    description="Complete race results including positions, times, laps, and fastest lap.",
    is_base_schema=False,
    applies_to=[FIADocumentType.RACE_CLASSIFICATION],
    fields=[
        SchemaField(
            name="classification_type",
            type=FieldType.ENUM,
            description="Whether results are provisional or final",
            required=True,
            enum_values=["Provisional", "Final"],
        ),
        SchemaField(
            name="race_laps",
            type=FieldType.INTEGER,
            description="Total race distance in laps",
            required=False,
            extraction_hints=["Laps", "Race Distance"],
        ),
        SchemaField(
            name="race_distance_km",
            type=FieldType.NUMBER,
            description="Total race distance in kilometers",
            required=False,
            extraction_hints=["Distance", "km"],
        ),
        SchemaField(
            name="results",
            type=FieldType.ARRAY,
            description="Ordered list of driver results",
            required=True,
            array_item_schema="race_result",
        ),
        SchemaField(
            name="not_classified",
            type=FieldType.ARRAY,
            description="Drivers who did not finish or were not classified",
            required=False,
            array_item_schema="race_not_classified",
        ),
        SchemaField(
            name="fastest_lap",
            type=FieldType.OBJECT,
            description="Fastest lap information",
            required=False,
            nested_schema="fastest_lap",
        ),
    ],
)


# =============================================================================
# Sprint Classification Schema
# =============================================================================

SPRINT_CLASSIFICATION_SCHEMA = FIASchema(
    schema_id="sprint_classification",
    schema_type="SprintClassification",
    display_name="Sprint Classification",
    description="Sprint race results (shorter format, different points).",
    is_base_schema=False,
    applies_to=[FIADocumentType.SPRINT_CLASSIFICATION],
    fields=[
        SchemaField(
            name="classification_type",
            type=FieldType.ENUM,
            description="Whether results are provisional or final",
            required=True,
            enum_values=["Provisional", "Final"],
        ),
        SchemaField(
            name="sprint_laps",
            type=FieldType.INTEGER,
            description="Sprint race distance in laps",
            required=False,
        ),
        SchemaField(
            name="results",
            type=FieldType.ARRAY,
            description="Ordered list of driver results",
            required=True,
            array_item_schema="race_result",
        ),
        SchemaField(
            name="not_classified",
            type=FieldType.ARRAY,
            description="Drivers who did not finish",
            required=False,
            array_item_schema="race_not_classified",
        ),
    ],
)


# =============================================================================
# Starting Grid Schemas
# =============================================================================

GRID_POSITION_SCHEMA = FIASchema(
    schema_id="grid_position",
    schema_type="GridPosition",
    display_name="Grid Position",
    description="Individual grid position entry.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="position",
            type=FieldType.INTEGER,
            description="Grid position",
            required=True,
            extraction_hints=["Pos", "Grid"],
        ),
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number",
            required=True,
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver full name",
            required=True,
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
        ),
        SchemaField(
            name="qualifying_time",
            type=FieldType.LAP_TIME,
            description="Qualifying time",
            required=False,
            format_hint="M:SS.sss",
        ),
        SchemaField(
            name="qualifying_position",
            type=FieldType.INTEGER,
            description="Original qualifying position before penalties",
            required=False,
        ),
    ],
)

GRID_PENALTY_SCHEMA = FIASchema(
    schema_id="grid_penalty",
    schema_type="GridPenalty",
    display_name="Grid Penalty",
    description="Grid penalty applied to a driver.",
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
            name="original_position",
            type=FieldType.INTEGER,
            description="Position before penalty",
            required=True,
        ),
        SchemaField(
            name="new_position",
            type=FieldType.INTEGER,
            description="Position after penalty",
            required=True,
        ),
        SchemaField(
            name="penalty_type",
            type=FieldType.STRING,
            description="Type of penalty (e.g., '3 place grid penalty', 'Back of grid')",
            required=True,
        ),
        SchemaField(
            name="reason",
            type=FieldType.STRING,
            description="Reason for penalty",
            required=False,
        ),
        SchemaField(
            name="document_reference",
            type=FieldType.INTEGER,
            description="Document number of the penalty decision",
            required=False,
        ),
    ],
)

STARTING_GRID_SCHEMA = FIASchema(
    schema_id="starting_grid",
    schema_type="StartingGrid",
    display_name="Starting Grid",
    description="Race starting grid with positions and penalties applied.",
    is_base_schema=False,
    applies_to=[FIADocumentType.STARTING_GRID],
    fields=[
        SchemaField(
            name="grid_type",
            type=FieldType.ENUM,
            description="Whether grid is provisional or final",
            required=True,
            enum_values=["Provisional", "Final"],
        ),
        SchemaField(
            name="grid_positions",
            type=FieldType.ARRAY,
            description="Ordered list of grid positions",
            required=True,
            array_item_schema="grid_position",
        ),
        SchemaField(
            name="pit_lane_starts",
            type=FieldType.ARRAY,
            description="Drivers starting from pit lane",
            required=False,
            array_item_schema="grid_position",
        ),
        SchemaField(
            name="penalties_applied",
            type=FieldType.ARRAY,
            description="Grid penalties applied",
            required=False,
            array_item_schema="grid_penalty",
        ),
    ],
)


# =============================================================================
# Entry List Schema
# =============================================================================

ENTRY_LIST_ITEM_SCHEMA = FIASchema(
    schema_id="entry_list_item",
    schema_type="EntryListItem",
    display_name="Entry List Item",
    description="Individual entry in the entry list.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number (1-99)",
            required=True,
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver full name",
            required=True,
        ),
        SchemaField(
            name="driver_nationality",
            type=FieldType.STRING,
            description="3-letter country code (e.g., 'NED', 'GBR')",
            required=True,
            format_hint="3-letter ISO code",
        ),
        SchemaField(
            name="team_name",
            type=FieldType.STRING,
            description="Official team name",
            required=True,
        ),
        SchemaField(
            name="constructor",
            type=FieldType.STRING,
            description="Constructor name for championship",
            required=True,
        ),
        SchemaField(
            name="chassis",
            type=FieldType.STRING,
            description="Chassis model (e.g., 'RB19', 'SF-23')",
            required=False,
        ),
        SchemaField(
            name="engine",
            type=FieldType.STRING,
            description="Engine manufacturer (e.g., 'Honda RBPT', 'Ferrari')",
            required=False,
        ),
    ],
)

ENTRY_LIST_SCHEMA = FIASchema(
    schema_id="entry_list",
    schema_type="EntryList",
    display_name="Entry List",
    description="List of all drivers and teams entered for the event.",
    is_base_schema=False,
    applies_to=[FIADocumentType.ENTRY_LIST],
    fields=[
        SchemaField(
            name="entries",
            type=FieldType.ARRAY,
            description="List of entries",
            required=True,
            array_item_schema="entry_list_item",
        ),
        SchemaField(
            name="total_entries",
            type=FieldType.INTEGER,
            description="Total number of entries",
            required=False,
        ),
    ],
)


# =============================================================================
# Championship Points Schemas
# =============================================================================

DRIVER_STANDING_SCHEMA = FIASchema(
    schema_id="driver_standing",
    schema_type="DriverStanding",
    display_name="Driver Standing",
    description="Individual driver championship standing.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="position",
            type=FieldType.INTEGER,
            description="Championship position",
            required=True,
        ),
        SchemaField(
            name="driver_name",
            type=FieldType.STRING,
            description="Driver full name",
            required=True,
        ),
        SchemaField(
            name="nationality",
            type=FieldType.STRING,
            description="3-letter country code",
            required=False,
        ),
        SchemaField(
            name="team",
            type=FieldType.STRING,
            description="Team name",
            required=True,
        ),
        SchemaField(
            name="total_points",
            type=FieldType.NUMBER,
            description="Total championship points",
            required=True,
        ),
        SchemaField(
            name="gap_to_leader",
            type=FieldType.NUMBER,
            description="Points behind leader",
            required=False,
        ),
    ],
)

CONSTRUCTOR_STANDING_SCHEMA = FIASchema(
    schema_id="constructor_standing",
    schema_type="ConstructorStanding",
    display_name="Constructor Standing",
    description="Individual constructor championship standing.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="position",
            type=FieldType.INTEGER,
            description="Championship position",
            required=True,
        ),
        SchemaField(
            name="constructor_name",
            type=FieldType.STRING,
            description="Constructor name",
            required=True,
        ),
        SchemaField(
            name="total_points",
            type=FieldType.NUMBER,
            description="Total championship points",
            required=True,
        ),
        SchemaField(
            name="gap_to_leader",
            type=FieldType.NUMBER,
            description="Points behind leader",
            required=False,
        ),
    ],
)

CHAMPIONSHIP_POINTS_SCHEMA = FIASchema(
    schema_id="championship_points",
    schema_type="ChampionshipPoints",
    display_name="Championship Points",
    description="Drivers and constructors championship standings after an event.",
    is_base_schema=False,
    applies_to=[FIADocumentType.CHAMPIONSHIP_POINTS],
    fields=[
        SchemaField(
            name="round_number",
            type=FieldType.INTEGER,
            description="Championship round number",
            required=False,
        ),
        SchemaField(
            name="drivers_championship",
            type=FieldType.ARRAY,
            description="Driver standings",
            required=True,
            array_item_schema="driver_standing",
        ),
        SchemaField(
            name="constructors_championship",
            type=FieldType.ARRAY,
            description="Constructor standings",
            required=True,
            array_item_schema="constructor_standing",
        ),
    ],
)


# =============================================================================
# Exports
# =============================================================================

CLASSIFICATION_SCHEMAS = {
    # Nested schemas
    "practice_result": PRACTICE_RESULT_SCHEMA,
    "not_classified_entry": NOT_CLASSIFIED_ENTRY_SCHEMA,
    "qualifying_result": QUALIFYING_RESULT_SCHEMA,
    "race_result": RACE_RESULT_SCHEMA,
    "race_not_classified": RACE_NOT_CLASSIFIED_SCHEMA,
    "fastest_lap": FASTEST_LAP_SCHEMA,
    "grid_position": GRID_POSITION_SCHEMA,
    "grid_penalty": GRID_PENALTY_SCHEMA,
    "entry_list_item": ENTRY_LIST_ITEM_SCHEMA,
    "driver_standing": DRIVER_STANDING_SCHEMA,
    "constructor_standing": CONSTRUCTOR_STANDING_SCHEMA,
    # Main document schemas
    "practice_classification": PRACTICE_CLASSIFICATION_SCHEMA,
    "qualifying_classification": QUALIFYING_CLASSIFICATION_SCHEMA,
    "race_classification": RACE_CLASSIFICATION_SCHEMA,
    "sprint_classification": SPRINT_CLASSIFICATION_SCHEMA,
    "starting_grid": STARTING_GRID_SCHEMA,
    "entry_list": ENTRY_LIST_SCHEMA,
    "championship_points": CHAMPIONSHIP_POINTS_SCHEMA,
}

__all__ = [
    "PRACTICE_CLASSIFICATION_SCHEMA",
    "QUALIFYING_CLASSIFICATION_SCHEMA",
    "RACE_CLASSIFICATION_SCHEMA",
    "SPRINT_CLASSIFICATION_SCHEMA",
    "STARTING_GRID_SCHEMA",
    "ENTRY_LIST_SCHEMA",
    "CHAMPIONSHIP_POINTS_SCHEMA",
    "CLASSIFICATION_SCHEMAS",
]
