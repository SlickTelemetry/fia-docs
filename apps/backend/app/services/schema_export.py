"""Schema export utilities for converting internal schema proposals to standard formats.

Supports:
- JSON Schema (Draft 7)
- Pydantic model code
- TypeScript interfaces
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Literal

ExportFormat = Literal["internal", "json_schema", "pydantic", "typescript"]


def export_schema(
    proposal: Dict[str, Any],
    format: ExportFormat = "internal",
) -> str | Dict[str, Any]:
    """Export a schema proposal to the specified format.

    Args:
        proposal: Internal schema proposal dict with 'title', 'fields', etc.
        format: Target format - 'internal', 'json_schema', 'pydantic', or 'typescript'

    Returns:
        For 'internal': the original dict
        For others: string representation in the target format
    """
    if format == "json_schema":
        return to_json_schema(proposal)
    elif format == "pydantic":
        return to_pydantic_model(proposal)
    elif format == "typescript":
        return to_typescript_interface(proposal)
    return proposal


# =============================================================================
# JSON Schema (Draft 7)
# =============================================================================

# Mapping from internal types to JSON Schema types
_TYPE_MAP_JSON_SCHEMA = {
    "string": "string",
    "integer": "integer",
    "number": "number",
    "boolean": "boolean",
    "date": "string",
    "datetime": "string",
    "enum": "string",
    "array": "array",
    "object": "object",
}

# Mapping from internal formats to JSON Schema formats
_FORMAT_MAP_JSON_SCHEMA = {
    "email": "email",
    "uri": "uri",
    "iso-8601": "date",  # For date type
    "iban": "iban",  # Custom format
    "swift_code": "swift-code",  # Custom format
}


def to_json_schema(proposal: Dict[str, Any]) -> Dict[str, Any]:
    """Convert internal schema proposal to JSON Schema Draft 7.

    Args:
        proposal: Internal schema with 'title', 'fields', 'confidence', etc.

    Returns:
        Valid JSON Schema Draft 7 document
    """
    fields = proposal.get("fields", [])
    required_fields = [f["name"] for f in fields if f.get("required")]

    schema: Dict[str, Any] = {
        "$schema": "http://json-schema.org/draft-07/schema#",
        "title": proposal.get("title", "Schema"),
        "type": "object",
        "properties": {},
    }

    if proposal.get("description"):
        schema["description"] = proposal["description"]

    if required_fields:
        schema["required"] = required_fields

    for field in fields:
        prop = _field_to_json_schema_property(field)
        schema["properties"][field["name"]] = prop

    return schema


def _field_to_json_schema_property(field: Dict[str, Any]) -> Dict[str, Any]:
    """Convert a single field to a JSON Schema property definition."""
    field_type = field.get("type", "string")
    json_type = _TYPE_MAP_JSON_SCHEMA.get(field_type, "string")

    prop: Dict[str, Any] = {"type": json_type}

    # Handle nullable
    if field.get("nullable"):
        prop["type"] = [json_type, "null"]

    # Title and description
    if field.get("title"):
        prop["title"] = field["title"]
    if field.get("description"):
        prop["description"] = field["description"]

    # Format handling
    if field_type == "date":
        prop["format"] = "date"
    elif field_type == "datetime":
        prop["format"] = "date-time"
    elif field.get("format"):
        json_format = _FORMAT_MAP_JSON_SCHEMA.get(field["format"], field["format"])
        prop["format"] = json_format

    # Pattern (regex)
    if field.get("regex"):
        prop["pattern"] = field["regex"]

    # Enum values
    if field_type == "enum" and field.get("enum_values"):
        prop["enum"] = field["enum_values"]

    # Default/example value
    if field.get("sample_value") is not None:
        prop["examples"] = [field["sample_value"]]

    # Array items
    if field_type == "array" and field.get("items"):
        prop["items"] = _field_to_json_schema_property(field["items"])

    # Object properties
    if field_type == "object" and field.get("properties"):
        prop["properties"] = {}
        nested_required = []
        for nested_field in field["properties"]:
            prop["properties"][nested_field["name"]] = _field_to_json_schema_property(
                nested_field
            )
            if nested_field.get("required"):
                nested_required.append(nested_field["name"])
        if nested_required:
            prop["required"] = nested_required

    return prop


# =============================================================================
# Pydantic Model
# =============================================================================

# Mapping from internal types to Python type hints
_TYPE_MAP_PYDANTIC = {
    "string": "str",
    "integer": "int",
    "number": "float",
    "boolean": "bool",
    "date": "date",
    "datetime": "datetime",
    "enum": "str",  # Will use Literal for actual enums
    "array": "list",
    "object": "dict",
}


def to_pydantic_model(proposal: Dict[str, Any]) -> str:
    """Convert internal schema proposal to Pydantic model code.

    Args:
        proposal: Internal schema with 'title', 'fields', etc.

    Returns:
        Python code string defining a Pydantic model
    """
    fields = proposal.get("fields", [])
    class_name = _to_class_name(proposal.get("title", "Schema"))

    lines = [
        "from __future__ import annotations",
        "",
        "from datetime import date, datetime",
        "from typing import Literal, Optional",
        "",
        "from pydantic import BaseModel, Field",
        "",
        "",
        f"class {class_name}(BaseModel):",
    ]

    if proposal.get("description"):
        lines.append(f'    """{proposal["description"]}"""')
        lines.append("")

    if not fields:
        lines.append("    pass")
    else:
        for field in fields:
            field_line = _field_to_pydantic_line(field)
            lines.append(f"    {field_line}")

    return "\n".join(lines)


def _field_to_pydantic_line(field: Dict[str, Any]) -> str:
    """Convert a single field to a Pydantic field definition line."""
    name = field.get("name", "field")
    field_type = field.get("type", "string")
    nullable = field.get("nullable", False)
    required = field.get("required", False)

    # Determine Python type
    if field_type == "enum" and field.get("enum_values"):
        values = field["enum_values"]
        type_hint = "Literal[" + ", ".join(f'"{v}"' for v in values) + "]"
    elif field_type == "array":
        item_type = "Any"
        if field.get("items"):
            item_type = _TYPE_MAP_PYDANTIC.get(
                field["items"].get("type", "string"), "Any"
            )
        type_hint = f"list[{item_type}]"
    elif field_type == "object":
        type_hint = "dict[str, Any]"
    else:
        type_hint = _TYPE_MAP_PYDANTIC.get(field_type, "str")

    # Handle nullable
    if nullable:
        type_hint = f"Optional[{type_hint}]"

    # Build Field() arguments
    field_args = []

    if field.get("description"):
        field_args.append(f'description="{_escape_string(field["description"])}"')

    if field.get("regex"):
        field_args.append(f'pattern=r"{field["regex"]}"')

    if field.get("sample_value") is not None:
        sample = field["sample_value"]
        if isinstance(sample, str):
            field_args.append(f'examples=["{_escape_string(sample)}"]')
        else:
            field_args.append(f"examples=[{sample!r}]")

    # Default value
    if not required:
        if nullable:
            default = "None"
        else:
            default = "..."  # Required but we'll use Field with default
            if not field_args:
                # Simple optional without Field()
                return f"{name}: {type_hint} = None"

    # Build the line
    if field_args:
        args_str = ", ".join(field_args)
        if required:
            return f"{name}: {type_hint} = Field(..., {args_str})"
        elif nullable:
            return f"{name}: {type_hint} = Field(default=None, {args_str})"
        else:
            return f"{name}: {type_hint} = Field(default=None, {args_str})"
    else:
        if required:
            return f"{name}: {type_hint}"
        else:
            return f"{name}: {type_hint} = None"


# =============================================================================
# TypeScript Interface
# =============================================================================

# Mapping from internal types to TypeScript types
_TYPE_MAP_TYPESCRIPT = {
    "string": "string",
    "integer": "number",
    "number": "number",
    "boolean": "boolean",
    "date": "string",  # ISO date string
    "datetime": "string",  # ISO datetime string
    "enum": "string",  # Will use union for actual enums
    "array": "Array",
    "object": "Record<string, unknown>",
}


def to_typescript_interface(proposal: Dict[str, Any]) -> str:
    """Convert internal schema proposal to TypeScript interface.

    Args:
        proposal: Internal schema with 'title', 'fields', etc.

    Returns:
        TypeScript code string defining an interface
    """
    fields = proposal.get("fields", [])
    interface_name = _to_class_name(proposal.get("title", "Schema"))

    lines = []

    if proposal.get("description"):
        lines.append("/**")
        lines.append(f" * {proposal['description']}")
        lines.append(" */")

    lines.append(f"export interface {interface_name} {{")

    for field in fields:
        field_lines = _field_to_typescript_property(field)
        for line in field_lines:
            lines.append(f"  {line}")

    lines.append("}")

    return "\n".join(lines)


def _field_to_typescript_property(field: Dict[str, Any]) -> List[str]:
    """Convert a single field to TypeScript property definition lines."""
    name = field.get("name", "field")
    field_type = field.get("type", "string")
    nullable = field.get("nullable", False)
    required = field.get("required", False)

    lines = []

    # Add JSDoc comment if description exists
    if field.get("description"):
        lines.append(f"/** {field['description']} */")

    # Determine TypeScript type
    if field_type == "enum" and field.get("enum_values"):
        values = field["enum_values"]
        ts_type = " | ".join(f'"{v}"' for v in values)
    elif field_type == "array":
        item_type = "unknown"
        if field.get("items"):
            item_type = _TYPE_MAP_TYPESCRIPT.get(
                field["items"].get("type", "string"), "unknown"
            )
        ts_type = f"{item_type}[]"
    elif field_type == "object":
        ts_type = "Record<string, unknown>"
    else:
        ts_type = _TYPE_MAP_TYPESCRIPT.get(field_type, "string")

    # Handle nullable
    if nullable:
        ts_type = f"{ts_type} | null"

    # Property definition
    optional_marker = "" if required else "?"
    lines.append(f"{name}{optional_marker}: {ts_type};")

    return lines


# =============================================================================
# Utilities
# =============================================================================


def _to_class_name(title: str) -> str:
    """Convert a title to a valid PascalCase class/interface name."""
    # Remove non-alphanumeric, split on spaces/underscores
    words = re.split(r"[\s_\-]+", title)
    # Capitalize each word
    pascal = "".join(word.capitalize() for word in words if word)
    # Remove any remaining non-alphanumeric
    pascal = re.sub(r"[^a-zA-Z0-9]", "", pascal)
    # Ensure it starts with a letter
    if pascal and not pascal[0].isalpha():
        pascal = "Schema" + pascal
    return pascal or "Schema"


def _escape_string(s: str) -> str:
    """Escape a string for use in Python/TypeScript string literals."""
    return s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


# =============================================================================
# Batch Export
# =============================================================================


def export_all_schemas(
    proposals: List[Dict[str, Any]],
    format: ExportFormat = "json_schema",
) -> List[str | Dict[str, Any]]:
    """Export multiple schema proposals to the specified format.

    Args:
        proposals: List of internal schema proposal dicts
        format: Target format

    Returns:
        List of exported schemas
    """
    return [export_schema(p, format) for p in proposals]


def export_schemas_as_module(
    proposals: List[Dict[str, Any]],
    format: Literal["pydantic", "typescript"] = "pydantic",
) -> str:
    """Export multiple schemas as a single module file.

    Args:
        proposals: List of internal schema proposal dicts
        format: 'pydantic' or 'typescript'

    Returns:
        Complete module code with all schemas
    """
    if format == "pydantic":
        # Combine with shared imports
        lines = [
            "from __future__ import annotations",
            "",
            "from datetime import date, datetime",
            "from typing import Any, Literal, Optional",
            "",
            "from pydantic import BaseModel, Field",
            "",
        ]
        for proposal in proposals:
            # Generate without imports
            fields = proposal.get("fields", [])
            class_name = _to_class_name(proposal.get("title", "Schema"))
            lines.append("")
            lines.append(f"class {class_name}(BaseModel):")
            if proposal.get("description"):
                lines.append(f'    """{proposal["description"]}"""')
                lines.append("")
            if not fields:
                lines.append("    pass")
            else:
                for field in fields:
                    field_line = _field_to_pydantic_line(field)
                    lines.append(f"    {field_line}")
            lines.append("")
        return "\n".join(lines)

    elif format == "typescript":
        lines = []
        for proposal in proposals:
            lines.append(to_typescript_interface(proposal))
            lines.append("")
        return "\n".join(lines)

    return ""
