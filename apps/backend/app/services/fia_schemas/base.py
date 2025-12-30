"""Base FIA Schemas - DocumentHeader and Signature.

These schemas are applied to every FIA document as they contain
common elements found in all official FIA Formula 1 documentation.
"""

from __future__ import annotations

from ...models.fia_schemas import FIASchema, FieldType, SchemaField

# =============================================================================
# DocumentHeader Schema
# =============================================================================

DOCUMENT_HEADER_SCHEMA = FIASchema(
    schema_id="document_header",
    schema_type="DocumentHeader",
    display_name="Document Header",
    description="Common header found in all FIA documents containing event metadata, document number, issuer, and date/time.",
    is_base_schema=True,
    applies_to=None,  # Applies to all
    fields=[
        SchemaField(
            name="event_name",
            type=FieldType.STRING,
            description="Full event name (e.g., 'FORMULA 1 GRAND PRIX DE MONACO 2023')",
            required=True,
            extraction_hints=["grand prix", "formula 1", "event title"],
        ),
        SchemaField(
            name="event_location",
            type=FieldType.STRING,
            description="Event location/city (e.g., 'Monaco', 'Silverstone')",
            required=True,
            extraction_hints=["location", "circuit location"],
        ),
        SchemaField(
            name="event_dates",
            type=FieldType.STRING,
            description="Event date range (e.g., '26 - 28 May 2023')",
            required=True,
            extraction_hints=["date range", "event dates"],
        ),
        SchemaField(
            name="document_number",
            type=FieldType.INTEGER,
            description="Sequential document number within the event (e.g., 1, 2, 36)",
            required=True,
            extraction_hints=["Document", "Doc No", "doc number"],
        ),
        SchemaField(
            name="from_issuer",
            type=FieldType.STRING,
            description="Document issuer (e.g., 'The Stewards', 'FIA Formula One Race Director')",
            required=True,
            extraction_hints=["From", "Issued by"],
            enum_values=[
                "The Stewards",
                "FIA Formula One Race Director",
                "FIA Formula One Technical Delegate",
                "FIA Formula One Sporting Delegate",
                "FIA Formula One Media Delegate",
            ],
        ),
        SchemaField(
            name="to_recipient",
            type=FieldType.STRING,
            description="Document recipient (e.g., 'All Teams', 'All Competitors', specific team name)",
            required=True,
            extraction_hints=["To", "Addressed to"],
        ),
        SchemaField(
            name="date",
            type=FieldType.DATE,
            description="Document date in ISO format (YYYY-MM-DD)",
            required=True,
            format_hint="YYYY-MM-DD",
            extraction_hints=["Date"],
        ),
        SchemaField(
            name="time",
            type=FieldType.TIME,
            description="Document time in 24-hour format (HH:MM)",
            required=True,
            format_hint="HH:MM",
            extraction_hints=["Time"],
        ),
        SchemaField(
            name="title",
            type=FieldType.STRING,
            description="Document title/subject line",
            required=False,
            extraction_hints=["Subject", "Title", "Re:"],
        ),
    ],
)


# =============================================================================
# Signature Schema
# =============================================================================

SIGNATURE_SCHEMA = FIASchema(
    schema_id="signature",
    schema_type="Signature",
    display_name="Signature",
    description="Signature block for FIA officials who authorize/sign the document.",
    is_base_schema=True,
    applies_to=None,  # Applies to all
    fields=[
        SchemaField(
            name="name",
            type=FieldType.STRING,
            description="Full name of the signatory (e.g., 'Tim Mayer')",
            required=True,
            extraction_hints=["signature", "signed by"],
        ),
        SchemaField(
            name="role",
            type=FieldType.STRING,
            description="Official role/title (e.g., 'Chairman of the Stewards', 'Steward', 'Technical Delegate')",
            required=True,
            enum_values=[
                "Chairman of the Stewards",
                "Steward",
                "FIA Technical Delegate",
                "FIA Race Director",
                "FIA Sporting Delegate",
                "FIA Media Delegate",
            ],
            extraction_hints=["role", "title", "position"],
        ),
        SchemaField(
            name="title",
            type=FieldType.STRING,
            description="Optional honorific or additional title",
            required=False,
        ),
    ],
)


# =============================================================================
# Weather Conditions Schema (nested in classifications)
# =============================================================================

WEATHER_CONDITIONS_SCHEMA = FIASchema(
    schema_id="weather_conditions",
    schema_type="WeatherConditions",
    display_name="Weather Conditions",
    description="Track and weather conditions during a session.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="air_temperature",
            type=FieldType.NUMBER,
            description="Air temperature in Celsius",
            required=False,
            extraction_hints=["Air Temp", "Air Temperature"],
        ),
        SchemaField(
            name="track_temperature",
            type=FieldType.NUMBER,
            description="Track surface temperature in Celsius",
            required=False,
            extraction_hints=["Track Temp", "Track Temperature"],
        ),
        SchemaField(
            name="humidity",
            type=FieldType.NUMBER,
            description="Humidity percentage",
            required=False,
            extraction_hints=["Humidity", "%"],
        ),
        SchemaField(
            name="wind_speed",
            type=FieldType.NUMBER,
            description="Wind speed in km/h",
            required=False,
            extraction_hints=["Wind Speed", "km/h"],
        ),
        SchemaField(
            name="wind_direction",
            type=FieldType.STRING,
            description="Wind direction (e.g., 'NW', 'SE')",
            required=False,
            extraction_hints=["Wind Direction", "Direction"],
        ),
        SchemaField(
            name="track_condition",
            type=FieldType.ENUM,
            description="Track surface condition",
            required=False,
            enum_values=["Dry", "Wet", "Damp", "Mixed"],
        ),
    ],
)


# =============================================================================
# Regulation Reference Schema (nested in decisions)
# =============================================================================

REGULATION_REFERENCE_SCHEMA = FIASchema(
    schema_id="regulation_reference",
    schema_type="RegulationReference",
    display_name="Regulation Reference",
    description="Reference to FIA regulations cited in decisions.",
    is_base_schema=False,
    fields=[
        SchemaField(
            name="regulation",
            type=FieldType.STRING,
            description="Regulation name (e.g., 'International Sporting Code', 'FIA Formula One Sporting Regulations')",
            required=True,
        ),
        SchemaField(
            name="article",
            type=FieldType.STRING,
            description="Article reference (e.g., 'Article 35.1 b)', 'Appendix L, Chapter IV')",
            required=True,
        ),
        SchemaField(
            name="description",
            type=FieldType.STRING,
            description="Brief description of what the regulation covers",
            required=False,
        ),
    ],
)


# =============================================================================
# Exports
# =============================================================================

BASE_SCHEMAS = {
    "document_header": DOCUMENT_HEADER_SCHEMA,
    "signature": SIGNATURE_SCHEMA,
    "weather_conditions": WEATHER_CONDITIONS_SCHEMA,
    "regulation_reference": REGULATION_REFERENCE_SCHEMA,
}

__all__ = [
    "DOCUMENT_HEADER_SCHEMA",
    "SIGNATURE_SCHEMA",
    "WEATHER_CONDITIONS_SCHEMA",
    "REGULATION_REFERENCE_SCHEMA",
    "BASE_SCHEMAS",
]
