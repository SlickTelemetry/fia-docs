"""Technical Report Schemas - PU Elements, RNCs, Scrutineering.

These schemas define the structure for technical documents including
power unit allocations, gearbox/chassis tracking, and scrutineering reports.
"""

from __future__ import annotations

from ...models.fia_schemas import FIADocumentType, FIASchema, FieldType, SchemaField

# =============================================================================
# Power Unit Element Schemas
# =============================================================================

PU_ELEMENT_CHANGE_SCHEMA = FIASchema(
    schema_id="pu_element_change",
    schema_type="PUElementChange",
    display_name="PU Element Change",
    description="New power unit elements introduced for a driver.",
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
            name="ice",
            type=FieldType.BOOLEAN,
            description="Internal Combustion Engine introduced",
            required=False,
            extraction_hints=["ICE"],
        ),
        SchemaField(
            name="tc",
            type=FieldType.BOOLEAN,
            description="Turbocharger introduced",
            required=False,
            extraction_hints=["TC"],
        ),
        SchemaField(
            name="mguh",
            type=FieldType.BOOLEAN,
            description="Motor Generator Unit - Heat introduced",
            required=False,
            extraction_hints=["MGU-H"],
        ),
        SchemaField(
            name="mguk",
            type=FieldType.BOOLEAN,
            description="Motor Generator Unit - Kinetic introduced",
            required=False,
            extraction_hints=["MGU-K"],
        ),
        SchemaField(
            name="es",
            type=FieldType.BOOLEAN,
            description="Energy Store introduced",
            required=False,
            extraction_hints=["ES"],
        ),
        SchemaField(
            name="ce",
            type=FieldType.BOOLEAN,
            description="Control Electronics introduced",
            required=False,
            extraction_hints=["CE"],
        ),
        SchemaField(
            name="ex",
            type=FieldType.BOOLEAN,
            description="Exhaust introduced",
            required=False,
            extraction_hints=["EX"],
        ),
        SchemaField(
            name="penalties_incurred",
            type=FieldType.STRING,
            description="Grid penalty if over allocation",
            required=False,
        ),
    ],
)

NEW_PU_ELEMENTS_SCHEMA = FIASchema(
    schema_id="new_pu_elements",
    schema_type="NewPUElements",
    display_name="New PU Elements",
    description="Document listing new power unit elements introduced for competition.",
    is_base_schema=False,
    applies_to=[FIADocumentType.NEW_PU_ELEMENTS],
    fields=[
        SchemaField(
            name="new_elements",
            type=FieldType.ARRAY,
            description="List of new elements introduced",
            required=True,
            array_item_schema="pu_element_change",
        ),
    ],
)


# =============================================================================
# PU Elements Used Per Driver Schema
# =============================================================================

DRIVER_PU_USAGE_SCHEMA = FIASchema(
    schema_id="driver_pu_usage",
    schema_type="DriverPUUsage",
    display_name="Driver PU Usage",
    description="Power unit element usage for a single driver.",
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
            name="ice_used",
            type=FieldType.INTEGER,
            description="Number of ICE units used (allocation: 4)",
            required=True,
        ),
        SchemaField(
            name="tc_used",
            type=FieldType.INTEGER,
            description="Number of TC units used (allocation: 4)",
            required=True,
        ),
        SchemaField(
            name="mguh_used",
            type=FieldType.INTEGER,
            description="Number of MGU-H units used (allocation: 4)",
            required=True,
        ),
        SchemaField(
            name="mguk_used",
            type=FieldType.INTEGER,
            description="Number of MGU-K units used (allocation: 4)",
            required=True,
        ),
        SchemaField(
            name="es_used",
            type=FieldType.INTEGER,
            description="Number of ES units used (allocation: 2)",
            required=True,
        ),
        SchemaField(
            name="ce_used",
            type=FieldType.INTEGER,
            description="Number of CE units used (allocation: 2)",
            required=True,
        ),
        SchemaField(
            name="ex_used",
            type=FieldType.INTEGER,
            description="Number of EX units used (allocation: 8)",
            required=True,
        ),
        SchemaField(
            name="ice_over",
            type=FieldType.BOOLEAN,
            description="ICE over allocation",
            required=False,
        ),
        SchemaField(
            name="tc_over",
            type=FieldType.BOOLEAN,
            description="TC over allocation",
            required=False,
        ),
        SchemaField(
            name="mguh_over",
            type=FieldType.BOOLEAN,
            description="MGU-H over allocation",
            required=False,
        ),
        SchemaField(
            name="mguk_over",
            type=FieldType.BOOLEAN,
            description="MGU-K over allocation",
            required=False,
        ),
        SchemaField(
            name="es_over",
            type=FieldType.BOOLEAN,
            description="ES over allocation",
            required=False,
        ),
        SchemaField(
            name="ce_over",
            type=FieldType.BOOLEAN,
            description="CE over allocation",
            required=False,
        ),
        SchemaField(
            name="ex_over",
            type=FieldType.BOOLEAN,
            description="EX over allocation",
            required=False,
        ),
    ],
)

PU_ELEMENTS_USED_SCHEMA = FIASchema(
    schema_id="pu_elements_used",
    schema_type="PUElementsUsed",
    display_name="PU Elements Used",
    description="Season-to-date power unit element usage for all drivers.",
    is_base_schema=False,
    applies_to=[FIADocumentType.PU_ELEMENTS_USED],
    fields=[
        SchemaField(
            name="season_allocations",
            type=FieldType.OBJECT,
            description="Season allocations per component",
            required=False,
            default_value={
                "ice": 4,
                "tc": 4,
                "mguh": 4,
                "mguk": 4,
                "es": 2,
                "ce": 2,
                "ex": 8,
            },
        ),
        SchemaField(
            name="driver_usage",
            type=FieldType.ARRAY,
            description="Usage per driver",
            required=True,
            array_item_schema="driver_pu_usage",
        ),
    ],
)


# =============================================================================
# Restricted Number Component (RNC) Schemas
# =============================================================================

RNC_CHANGE_SCHEMA = FIASchema(
    schema_id="rnc_change",
    schema_type="RNCChange",
    display_name="RNC Change",
    description="New restricted number components introduced.",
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
            name="gearbox_case",
            type=FieldType.BOOLEAN,
            description="Gearbox case/housing introduced",
            required=False,
        ),
        SchemaField(
            name="gearbox_internals",
            type=FieldType.BOOLEAN,
            description="Gearbox internals introduced",
            required=False,
        ),
        SchemaField(
            name="survival_cell",
            type=FieldType.BOOLEAN,
            description="Survival cell introduced",
            required=False,
        ),
        SchemaField(
            name="event_count_gearbox",
            type=FieldType.INTEGER,
            description="Events since last gearbox change",
            required=False,
        ),
        SchemaField(
            name="penalties_incurred",
            type=FieldType.STRING,
            description="Penalty if early change",
            required=False,
        ),
    ],
)

NEW_RNCS_SCHEMA = FIASchema(
    schema_id="new_rncs",
    schema_type="NewRNCs",
    display_name="New RNCs",
    description="Document listing new restricted number components introduced.",
    is_base_schema=False,
    applies_to=[FIADocumentType.NEW_RNCS],
    fields=[
        SchemaField(
            name="new_components",
            type=FieldType.ARRAY,
            description="List of new RNC changes",
            required=True,
            array_item_schema="rnc_change",
        ),
    ],
)


# =============================================================================
# RNCs Used Per Driver Schema
# =============================================================================

DRIVER_RNC_USAGE_SCHEMA = FIASchema(
    schema_id="driver_rnc_usage",
    schema_type="DriverRNCUsage",
    display_name="Driver RNC Usage",
    description="RNC usage for a single driver.",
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
            name="gearbox_case_total",
            type=FieldType.INTEGER,
            description="Total gearbox cases used",
            required=False,
        ),
        SchemaField(
            name="gearbox_case_spec",
            type=FieldType.STRING,
            description="Current gearbox case spec (e.g., 'Spec A')",
            required=False,
        ),
        SchemaField(
            name="gearbox_case_events",
            type=FieldType.INTEGER,
            description="Events on current gearbox case",
            required=False,
        ),
        SchemaField(
            name="gearbox_internals_total",
            type=FieldType.INTEGER,
            description="Total gearbox internals used",
            required=False,
        ),
        SchemaField(
            name="gearbox_internals_events",
            type=FieldType.INTEGER,
            description="Events on current gearbox internals",
            required=False,
        ),
        SchemaField(
            name="survival_cell_total",
            type=FieldType.INTEGER,
            description="Total survival cells used",
            required=False,
        ),
        SchemaField(
            name="survival_cell_serial",
            type=FieldType.STRING,
            description="Current survival cell serial number",
            required=False,
        ),
    ],
)

RNCS_USED_SCHEMA = FIASchema(
    schema_id="rncs_used",
    schema_type="RNCsUsed",
    display_name="RNCs Used",
    description="Season-to-date RNC usage for all drivers.",
    is_base_schema=False,
    applies_to=[FIADocumentType.RNCS_USED],
    fields=[
        SchemaField(
            name="driver_usage",
            type=FieldType.ARRAY,
            description="Usage per driver",
            required=True,
            array_item_schema="driver_rnc_usage",
        ),
    ],
)


# =============================================================================
# Gearbox Exception Schema
# =============================================================================

GEARBOX_EXCEPTION_ENTRY_SCHEMA = FIASchema(
    schema_id="gearbox_exception_entry",
    schema_type="GearboxExceptionEntry",
    display_name="Gearbox Exception Entry",
    description="Individual gearbox exception case.",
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
            name="exception_type",
            type=FieldType.ENUM,
            description="Type of exception",
            required=True,
            enum_values=["Force Majeure", "Accident Damage", "Other"],
        ),
        SchemaField(
            name="reason",
            type=FieldType.STRING,
            description="Detailed reason for exception",
            required=True,
        ),
        SchemaField(
            name="components_changed",
            type=FieldType.ARRAY,
            description="List of components changed",
            required=False,
            array_item_type=FieldType.STRING,
        ),
        SchemaField(
            name="penalty_applied",
            type=FieldType.BOOLEAN,
            description="Whether a penalty was applied",
            required=True,
        ),
        SchemaField(
            name="penalty_details",
            type=FieldType.STRING,
            description="Details of any penalty",
            required=False,
        ),
    ],
)

GEARBOX_EXCEPTION_SCHEMA = FIASchema(
    schema_id="gearbox_exception",
    schema_type="GearboxAllocationException",
    display_name="Gearbox Allocation Exception",
    description="Document for gearbox changes outside normal RNC allocation.",
    is_base_schema=False,
    applies_to=[FIADocumentType.GEARBOX_EXCEPTION],
    fields=[
        SchemaField(
            name="exceptions",
            type=FieldType.ARRAY,
            description="List of gearbox exceptions",
            required=True,
            array_item_schema="gearbox_exception_entry",
        ),
    ],
)


# =============================================================================
# Scrutineering Schemas
# =============================================================================

TECHNICAL_CHECK_SCHEMA = FIASchema(
    schema_id="technical_check",
    schema_type="TechnicalCheck",
    display_name="Technical Check",
    description="Individual technical inspection item.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="category",
            type=FieldType.ENUM,
            description="Check category",
            required=True,
            enum_values=[
                "Tyres",
                "Engine",
                "Fuel System",
                "ERS",
                "Bodywork",
                "Weight",
                "Plank",
                "Software",
                "Safety Equipment",
            ],
        ),
        SchemaField(
            name="item",
            type=FieldType.STRING,
            description="Specific item checked",
            required=True,
        ),
        SchemaField(
            name="status",
            type=FieldType.ENUM,
            description="Check result",
            required=True,
            enum_values=["Pass", "Fail", "N/A"],
        ),
        SchemaField(
            name="details",
            type=FieldType.STRING,
            description="Additional details",
            required=False,
        ),
    ],
)

DEVIATION_SCHEMA = FIASchema(
    schema_id="deviation",
    schema_type="Deviation",
    display_name="Deviation",
    description="Deviation found during scrutineering.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="car_number",
            type=FieldType.INTEGER,
            description="Car number with deviation",
            required=True,
        ),
        SchemaField(
            name="check_item",
            type=FieldType.STRING,
            description="Item where deviation was found",
            required=True,
        ),
        SchemaField(
            name="deviation_type",
            type=FieldType.STRING,
            description="Type of deviation",
            required=True,
        ),
        SchemaField(
            name="action_taken",
            type=FieldType.STRING,
            description="Action taken in response",
            required=True,
        ),
    ],
)

SCRUTINEERING_REPORT_SCHEMA = FIASchema(
    schema_id="scrutineering_report",
    schema_type="ScrutineeringReport",
    display_name="Scrutineering Report",
    description="Technical delegate's scrutineering report.",
    is_base_schema=False,
    applies_to=[FIADocumentType.SCRUTINEERING_REPORT],
    fields=[
        SchemaField(
            name="session_covered",
            type=FieldType.ARRAY,
            description="Sessions covered by this report (e.g., ['P1', 'P2'])",
            required=True,
            array_item_type=FieldType.STRING,
        ),
        SchemaField(
            name="report_type",
            type=FieldType.ENUM,
            description="Type of scrutineering report",
            required=True,
            enum_values=["Pre-Session", "Post-Session", "Self-Scrutineering"],
        ),
        SchemaField(
            name="checks_performed",
            type=FieldType.ARRAY,
            description="List of technical checks performed",
            required=False,
            array_item_schema="technical_check",
        ),
        SchemaField(
            name="deviations_found",
            type=FieldType.ARRAY,
            description="List of deviations found",
            required=False,
            array_item_schema="deviation",
        ),
        SchemaField(
            name="cars_checked",
            type=FieldType.ARRAY,
            description="List of car numbers checked",
            required=False,
            array_item_type=FieldType.INTEGER,
        ),
    ],
)


# =============================================================================
# Self-Scrutineering Declaration Schema
# =============================================================================

TEAM_DECLARATION_SCHEMA = FIASchema(
    schema_id="team_declaration",
    schema_type="TeamDeclaration",
    display_name="Team Declaration",
    description="Self-scrutineering declaration from a team.",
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
            name="submission_time",
            type=FieldType.TIME,
            description="Time of submission",
            required=False,
            format_hint="HH:MM",
        ),
        SchemaField(
            name="declaration_status",
            type=FieldType.ENUM,
            description="Status of declaration",
            required=True,
            enum_values=["Submitted", "Not Submitted", "Late"],
        ),
    ],
)

SELF_SCRUTINEERING_SCHEMA = FIASchema(
    schema_id="self_scrutineering",
    schema_type="SelfScrutineeringDeclaration",
    display_name="Self-Scrutineering Declaration",
    description="Summary of team self-scrutineering declarations.",
    is_base_schema=False,
    applies_to=[FIADocumentType.SELF_SCRUTINEERING],
    fields=[
        SchemaField(
            name="declarations",
            type=FieldType.ARRAY,
            description="List of team declarations",
            required=True,
            array_item_schema="team_declaration",
        ),
        SchemaField(
            name="non_submissions",
            type=FieldType.ARRAY,
            description="Teams that did not submit",
            required=False,
            array_item_schema="team_declaration",
        ),
    ],
)


# =============================================================================
# Race Scrutineering Report Schema
# =============================================================================

RACE_SCRUTINEERING_SCHEMA = FIASchema(
    schema_id="race_scrutineering",
    schema_type="RaceScrutineeringReport",
    display_name="Race Scrutineering Report",
    description="Technical checks performed after the race.",
    is_base_schema=False,
    applies_to=[FIADocumentType.RACE_SCRUTINEERING],
    fields=[
        SchemaField(
            name="tyre_starting_pressures",
            type=FieldType.STRING,
            description="Tyre pressure check status",
            required=False,
        ),
        SchemaField(
            name="engine_rev_limit",
            type=FieldType.STRING,
            description="Engine rev limit check status",
            required=False,
        ),
        SchemaField(
            name="fuel_flow_meter",
            type=FieldType.STRING,
            description="Fuel flow meter check status",
            required=False,
        ),
        SchemaField(
            name="fuel_mass_flow",
            type=FieldType.STRING,
            description="Instantaneous fuel mass flow check status",
            required=False,
        ),
        SchemaField(
            name="fuel_temperature",
            type=FieldType.STRING,
            description="Fuel temperature check status",
            required=False,
        ),
        SchemaField(
            name="plenum_temperature",
            type=FieldType.STRING,
            description="Plenum temperature check status",
            required=False,
        ),
        SchemaField(
            name="es_state_of_charge",
            type=FieldType.STRING,
            description="ES state of charge check status",
            required=False,
        ),
        SchemaField(
            name="mguk_power",
            type=FieldType.STRING,
            description="MGU-K power check status",
            required=False,
        ),
        SchemaField(
            name="mguk_speed",
            type=FieldType.STRING,
            description="MGU-K speed check status",
            required=False,
        ),
        SchemaField(
            name="mguh_speed",
            type=FieldType.STRING,
            description="MGU-H speed check status",
            required=False,
        ),
        SchemaField(
            name="software_versions",
            type=FieldType.STRING,
            description="Custom software versions check status",
            required=False,
        ),
        SchemaField(
            name="chassis_checksum",
            type=FieldType.STRING,
            description="Chassis FIA checksum check status",
            required=False,
        ),
        SchemaField(
            name="torque_control",
            type=FieldType.STRING,
            description="Torque control check status",
            required=False,
        ),
        SchemaField(
            name="all_checks_passed",
            type=FieldType.BOOLEAN,
            description="Whether all checks passed",
            required=True,
        ),
        SchemaField(
            name="notes",
            type=FieldType.STRING,
            description="Additional notes",
            required=False,
        ),
    ],
)


# =============================================================================
# Exports
# =============================================================================

TECHNICAL_SCHEMAS = {
    # Nested schemas
    "pu_element_change": PU_ELEMENT_CHANGE_SCHEMA,
    "driver_pu_usage": DRIVER_PU_USAGE_SCHEMA,
    "rnc_change": RNC_CHANGE_SCHEMA,
    "driver_rnc_usage": DRIVER_RNC_USAGE_SCHEMA,
    "gearbox_exception_entry": GEARBOX_EXCEPTION_ENTRY_SCHEMA,
    "technical_check": TECHNICAL_CHECK_SCHEMA,
    "deviation": DEVIATION_SCHEMA,
    "team_declaration": TEAM_DECLARATION_SCHEMA,
    # Main document schemas
    "new_pu_elements": NEW_PU_ELEMENTS_SCHEMA,
    "pu_elements_used": PU_ELEMENTS_USED_SCHEMA,
    "new_rncs": NEW_RNCS_SCHEMA,
    "rncs_used": RNCS_USED_SCHEMA,
    "gearbox_exception": GEARBOX_EXCEPTION_SCHEMA,
    "scrutineering_report": SCRUTINEERING_REPORT_SCHEMA,
    "self_scrutineering": SELF_SCRUTINEERING_SCHEMA,
    "race_scrutineering": RACE_SCRUTINEERING_SCHEMA,
}

__all__ = [
    "NEW_PU_ELEMENTS_SCHEMA",
    "PU_ELEMENTS_USED_SCHEMA",
    "NEW_RNCS_SCHEMA",
    "RNCS_USED_SCHEMA",
    "GEARBOX_EXCEPTION_SCHEMA",
    "SCRUTINEERING_REPORT_SCHEMA",
    "SELF_SCRUTINEERING_SCHEMA",
    "RACE_SCRUTINEERING_SCHEMA",
    "TECHNICAL_SCHEMAS",
]
