from app.services.profiling import ProfilingService


def test_detect_sections_basic_markdown():
    text = """# Executive Summary
Key points here.

## Requirements
- Item 1
- Item 2

## Timeline
Milestone A
"""

    service = ProfilingService()
    sections = service.detect_sections(text)

    assert len(sections) >= 3
    headings = [section.heading for section in sections]
    assert "Executive Summary" in headings
    assert "Requirements" in headings
    requirement_section = next(section for section in sections if section.heading == "Requirements")
    assert requirement_section.category == "requirements"
