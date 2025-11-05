from __future__ import annotations

from app.services.schema_synthesis import SchemaSynthesisService


def test_schema_synthesis_fallback_enrichments():
    service = SchemaSynthesisService()
    document = {
        "title": "Invoice 2025-01",
        "blocks": [
            {
                "heading": "Banking Details",
                "category": "financials",
                "content": "IBAN NL91 ABNA 0417 1643 00 must be used for payment.",
                "hints": [{"type": "iban", "value": "NL91ABNA0417164300"}],
            },
            {
                "heading": "Support Email",
                "category": "contacts",
                "content": "Reach us at billing@example.com for payment questions.",
            },
        ],
        "tables": [
            {
                "structured_data": {
                    "header": ["Item", "Amount"],
                    "rows": [
                        {"Item": "Subscription", "Amount": "USD 1200.50"},
                    ],
                },
                "text_preview": "Subscription USD 1200.50",
            }
        ],
        "detections": {
            "emails": ["billing@example.com"],
            "phone_numbers": ["+1 (555) 123-4567"],
        },
    }

    proposals = service.propose_document_schemas(document)
    assert proposals, "Expected at least one fallback schema proposal"

    fields = {field["name"]: field for field in proposals[0]["fields"]}

    iban_field = fields.get("banking_details")
    assert iban_field is not None
    assert iban_field["format"] == "iban"
    assert iban_field["regex"]

    amount_field = fields.get("amount")
    assert amount_field is not None
    assert amount_field["type"] in {"number", "integer"}
    assert amount_field.get("unit") == "USD"

    email_field = fields.get("contact_email")
    assert email_field is not None
    assert email_field["format"] == "email"
    assert "billing@example.com" in email_field["enum_values"]

    phone_field = fields.get("contact_phone")
    assert phone_field is not None
    assert phone_field["regex"]


def test_schema_synthesis_extracts_inline_key_value_fields():
    service = SchemaSynthesisService()
    document = {
        "blocks": [
            {
                "heading": "Document",
                "content": (
                    "Title: Master Services Agreement\n"
                    "Effective Date: 2024-05-01\n"
                    "Client Name: Example Corp\n"
                ),
                "hints": [],
            }
        ],
        "tables": [],
        "detections": {},
    }

    proposals = service.propose_document_schemas(document)
    assert proposals, "Expected inline key-value fields to produce a schema proposal"

    fields = {field["name"]: field for field in proposals[0]["fields"]}

    title_field = fields.get("title")
    assert title_field is not None
    assert title_field["sample_value"] == "Master Services Agreement"
    assert title_field.get("source_section") == "Document"

    effective = fields.get("effective_date")
    assert effective is not None
    assert effective["type"] == "date"
    assert effective.get("format") == "iso-8601"

    client = fields.get("client_name")
    assert client is not None
    assert client["type"] == "string"


def test_schema_synthesis_extracts_semantic_fields_from_freetext():
    service = SchemaSynthesisService()
    document = {
        "blocks": [
            {
                "heading": "Document",
                "content": (
                    "—S FIA Formula1 YT FIA World Championship.. 2019 ITALIAN GRAND PRIX "
                    "5 - 8 September 2019 From The FIA Formula One Technical Delegate Document 14 To The Stewards"
                ),
                "hints": [],
            }
        ],
        "tables": [],
        "detections": {},
    }

    proposals = service.propose_document_schemas(document)
    assert proposals, "Expected schema proposal for free-text block"

    fields = {field["name"]: field for field in proposals[0]["fields"]}

    assert "document_title" in fields
    assert fields["document_title"]["sample_value"].startswith("—S FIA Formula1")

    assert "event_title" in fields
    assert "2019 ITALIAN GRAND PRIX" in fields["event_title"]["sample_value"]

    assert "event_start_date" in fields
    assert fields["event_start_date"]["sample_value"] == "2019-09-05"
    assert fields["event_start_date"]["format"] == "iso-8601"

    assert "event_end_date" in fields
    assert fields["event_end_date"]["sample_value"] == "2019-09-08"
    assert fields["event_end_date"]["format"] == "iso-8601"

    assert "document_reference" in fields


def test_schema_synthesis_unified_merges_fields():
    documents = [
        {
            "title": "Doc A",
            "blocks": [
                {
                    "heading": "Project Name",
                    "content": "Project Helios overview.",
                }
            ],
            "tables": [],
            "detections": {},
        },
        {
            "title": "Doc B",
            "blocks": [
                {
                    "heading": "Project Name",
                    "content": "Project Helios timeline.",
                }
            ],
            "tables": [],
            "detections": {},
        },
    ]
    service = SchemaSynthesisService()
    proposals = service.propose_unified_schema(documents)

    assert proposals, "Expected unified schema fallback proposal"
    unified_fields = {field["name"]: field for field in proposals[0]["fields"]}
    assert "project_name" in unified_fields
    assert unified_fields["project_name"]["required"] is False
