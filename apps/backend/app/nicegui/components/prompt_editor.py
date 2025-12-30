"""NiceGUI component for editing AI agent prompts."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from nicegui import ui
from sqlmodel import select

from ...models.database import session_scope
from ...models.entities import AgentPrompt, AgentPromptType
from ...services.agents.prompts import DEFAULT_PROMPTS


def _get_prompts_from_db() -> Dict[str, Dict[str, Any]]:
    """Fetch all custom prompts from database."""
    prompts: Dict[str, Dict[str, Any]] = {}
    try:
        with session_scope() as session:
            results = session.exec(select(AgentPrompt)).all()
            for p in results:
                prompts[p.prompt_type.value] = {
                    "id": p.id,
                    "name": p.name,
                    "description": p.description,
                    "prompt_text": p.prompt_text,
                    "is_active": p.is_active,
                    "version": p.version,
                }
    except Exception:
        pass
    return prompts


def _save_prompt(
    prompt_type: str,
    name: str,
    description: str,
    prompt_text: str,
    is_active: bool,
) -> bool:
    """Save or update a prompt in the database."""
    from datetime import datetime

    try:
        prompt_type_enum = AgentPromptType(prompt_type)
    except ValueError:
        return False

    try:
        with session_scope() as session:
            existing = session.exec(
                select(AgentPrompt).where(AgentPrompt.prompt_type == prompt_type_enum)
            ).first()

            if existing:
                existing.name = name
                existing.description = description
                existing.prompt_text = prompt_text
                existing.is_active = is_active
                existing.version += 1
                existing.updated_at = datetime.utcnow()
                session.add(existing)
            else:
                prompt = AgentPrompt(
                    prompt_type=prompt_type_enum,
                    name=name,
                    description=description,
                    prompt_text=prompt_text,
                    is_active=is_active,
                )
                session.add(prompt)
        return True
    except Exception:
        return False


def _delete_prompt(prompt_type: str) -> bool:
    """Delete a custom prompt, reverting to default."""
    try:
        prompt_type_enum = AgentPromptType(prompt_type)
    except ValueError:
        return False

    try:
        with session_scope() as session:
            existing = session.exec(
                select(AgentPrompt).where(AgentPrompt.prompt_type == prompt_type_enum)
            ).first()
            if existing:
                session.delete(existing)
        return True
    except Exception:
        return False


PROMPT_TYPE_INFO = {
    "summary": {
        "title": "Document Summary",
        "description": "Generates concise summaries of uploaded documents",
        "icon": "description",
    },
    "table_normalizer": {
        "title": "Table Normalizer",
        "description": "Converts tables to structured JSON format",
        "icon": "table_chart",
    },
    "extraction": {
        "title": "Data Extraction",
        "description": "Extracts data from documents into schemas",
        "icon": "data_object",
    },
}


def render_prompt_editor():
    """Render the prompt editor panel."""
    # State
    current_type = {"value": "summary"}
    editor_refs: Dict[str, Any] = {}

    def load_prompt_data() -> Dict[str, Any]:
        """Load current prompt data (custom or default)."""
        prompt_type = current_type["value"]
        custom_prompts = _get_prompts_from_db()

        if prompt_type in custom_prompts:
            data = custom_prompts[prompt_type]
            return {
                "is_custom": True,
                "name": data["name"],
                "description": data["description"] or "",
                "prompt_text": data["prompt_text"],
                "is_active": data["is_active"],
                "version": data["version"],
            }
        else:
            default_text = DEFAULT_PROMPTS.get(prompt_type, "")
            return {
                "is_custom": False,
                "name": f"Default {prompt_type.replace('_', ' ').title()}",
                "description": "",
                "prompt_text": default_text,
                "is_active": True,
                "version": 0,
            }

    def refresh_editor():
        """Refresh the editor with current prompt data."""
        data = load_prompt_data()
        prompt_type = current_type["value"]
        info = PROMPT_TYPE_INFO.get(prompt_type, {})

        # Update header
        if "type_label" in editor_refs:
            editor_refs["type_label"].set_text(info.get("title", prompt_type))
        if "status_badge" in editor_refs:
            if data["is_custom"]:
                editor_refs["status_badge"].set_text(f"Custom (v{data['version']})")
                editor_refs["status_badge"].classes(
                    remove="bg-slate-700",
                    add="bg-emerald-600",
                )
            else:
                editor_refs["status_badge"].set_text("Default")
                editor_refs["status_badge"].classes(
                    remove="bg-emerald-600",
                    add="bg-slate-700",
                )

        # Update form fields
        if "name_input" in editor_refs:
            editor_refs["name_input"].value = data["name"]
        if "desc_input" in editor_refs:
            editor_refs["desc_input"].value = data["description"]
        if "prompt_textarea" in editor_refs:
            editor_refs["prompt_textarea"].value = data["prompt_text"]
        if "active_switch" in editor_refs:
            editor_refs["active_switch"].value = data["is_active"]

        # Show/hide reset button
        if "reset_btn" in editor_refs:
            editor_refs["reset_btn"].set_visibility(data["is_custom"])

    def on_type_change(new_type: str):
        """Handle prompt type selection change."""
        current_type["value"] = new_type
        refresh_editor()

    def save_current():
        """Save the current prompt."""
        prompt_type = current_type["value"]
        name = editor_refs["name_input"].value
        description = editor_refs["desc_input"].value
        prompt_text = editor_refs["prompt_textarea"].value
        is_active = editor_refs["active_switch"].value

        if not prompt_text.strip():
            ui.notify("Prompt text cannot be empty", color="negative")
            return

        if _save_prompt(prompt_type, name, description, prompt_text, is_active):
            ui.notify("Prompt saved successfully", color="positive")
            refresh_editor()
        else:
            ui.notify("Failed to save prompt", color="negative")

    def reset_to_default():
        """Reset to default prompt."""
        prompt_type = current_type["value"]
        if _delete_prompt(prompt_type):
            ui.notify("Prompt reset to default", color="positive")
            refresh_editor()
        else:
            ui.notify("Failed to reset prompt", color="negative")

    def copy_default():
        """Copy default prompt text to editor."""
        prompt_type = current_type["value"]
        default_text = DEFAULT_PROMPTS.get(prompt_type, "")
        if "prompt_textarea" in editor_refs:
            editor_refs["prompt_textarea"].value = default_text
            ui.notify("Default prompt copied to editor", color="info")

    # UI Layout
    with ui.card().classes("w-full bg-slate-900/60 border border-slate-800 text-slate-100"):
        # Header
        with ui.row().classes("items-center justify-between w-full mb-4"):
            ui.label("AI Agent Prompts").classes("text-lg font-semibold")
            ui.icon("psychology").classes("text-emerald-400")

        # Prompt type selector
        with ui.row().classes("gap-2 mb-4 flex-wrap"):
            for ptype, info in PROMPT_TYPE_INFO.items():
                btn = ui.button(
                    info["title"],
                    icon=info["icon"],
                    on_click=lambda _, t=ptype: on_type_change(t),
                ).props("flat")
                if ptype == current_type["value"]:
                    btn.classes("bg-emerald-500/20 text-emerald-400")
                else:
                    btn.classes("text-slate-400 hover:text-slate-200")

        ui.separator().classes("bg-slate-700")

        # Editor header with status
        with ui.row().classes("items-center gap-3 mt-4"):
            editor_refs["type_label"] = ui.label(
                PROMPT_TYPE_INFO["summary"]["title"]
            ).classes("text-md font-medium")
            editor_refs["status_badge"] = ui.label("Default").classes(
                "text-xs px-2 py-0.5 rounded bg-slate-700"
            )

        # Form fields
        with ui.column().classes("w-full gap-3 mt-4"):
            editor_refs["name_input"] = ui.input(
                label="Prompt Name",
                placeholder="e.g., FIA Document Summarizer",
            ).classes("w-full")

            editor_refs["desc_input"] = ui.input(
                label="Description (optional)",
                placeholder="Brief description of what this prompt does",
            ).classes("w-full")

            editor_refs["prompt_textarea"] = ui.textarea(
                label="System Prompt",
                placeholder="Enter the system prompt for this agent...",
            ).classes("w-full font-mono text-sm").props("rows=12")

            with ui.row().classes("items-center gap-4"):
                editor_refs["active_switch"] = ui.switch(
                    "Active",
                    value=True,
                ).classes("text-sm")
                ui.label(
                    "When active, this prompt will be used instead of the default"
                ).classes("text-xs text-slate-500")

        # Action buttons
        with ui.row().classes("gap-2 mt-4"):
            ui.button(
                "Save Prompt",
                icon="save",
                on_click=save_current,
            ).classes("bg-emerald-500 text-slate-950 font-semibold")

            ui.button(
                "Copy Default",
                icon="content_copy",
                on_click=copy_default,
            ).props("flat").classes("text-slate-400")

            editor_refs["reset_btn"] = ui.button(
                "Reset to Default",
                icon="restart_alt",
                on_click=reset_to_default,
            ).props("flat").classes("text-orange-400")

        # Help text
        with ui.expansion("Prompt Tips", icon="help_outline").classes("mt-4 text-sm"):
            ui.markdown("""
**Tips for writing effective prompts:**

- **Be specific** about the document types and expected output format
- **Include examples** of the JSON structure you expect
- **Use domain terminology** relevant to your documents (e.g., FIA regulations, stewards decisions)
- **Set clear constraints** on response length and format
- **Test incrementally** - make small changes and verify results

**Available placeholders in the input:**
- `filename` - Document name
- `word_count` - Total words
- `excerpt` - Text sample from the document
- `detected_headers` - Section titles found
- `table_count` - Number of tables
- `detected_entities` - Named entities (orgs, people)
- `detected_dates` - Dates found
- `has_penalty_language` - Boolean for penalty-related content
            """).classes("text-slate-400")

    # Initial load
    refresh_editor()
