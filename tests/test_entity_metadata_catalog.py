"""Tests for the generated entity metadata catalog."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "generate_entity_metadata_catalog.py"
CATALOG = ROOT / "docs" / "dev" / "entity-metadata-catalog.md"


def test_entity_metadata_catalog_is_up_to_date() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "--check"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr or result.stdout


def test_entity_metadata_catalog_documents_expert_profile() -> None:
    catalog = CATALOG.read_text(encoding="utf-8")

    assert "Generated expert default profile" in catalog
    assert "`booster_`" in catalog
    assert "`cascade_`" in catalog
    assert "`_relay`" in catalog


def test_entity_registry_migration_contract_documents_user_activation_safety() -> None:
    contract = (ROOT / "docs" / "dev" / "entity-registry-migration-contract.md").read_text(encoding="utf-8")

    assert "Unique IDs stay stable" in contract
    assert "Default profiles are defaults only" in contract
    assert "No retroactive forced disabling" in contract
    assert "No retroactive forced enabling" in contract


def test_field_diagnostics_template_is_read_only_and_privacy_safe() -> None:
    template = (ROOT / ".github" / "ISSUE_TEMPLATE" / "field_diagnostics.md").read_text(encoding="utf-8")
    guide = (ROOT / "docs" / "dev" / "field-diagnostics-guide.md").read_text(encoding="utf-8")

    assert "I only collected read-only data" in template
    assert "I did not run direct `write_register` tests" in template
    assert "Redact host names" in template
    assert "No live write tests" in guide
    assert "## Privacy" in guide


def test_modbus_transport_issue_template_keeps_runtime_guardrails() -> None:
    template = (ROOT / ".github" / "ISSUE_TEMPLATE" / "modbus_transport_modernization.md").read_text(encoding="utf-8")

    assert "modbus-connection>=4.12.7" in template
    assert "tmodbus[async-serial]>=1.1.0" in template
    assert "supports_shared_connection=False" in template
    assert "Existing config entries and entity Unique IDs need no user migration" in template
    assert "IdmCoordinator.async_write_register" in template


def test_report_templates_ask_for_the_web_capture_reference_number() -> None:
    """Every report form routes the raw values through IDM Web Capture and asks
    for the number its upload shows, so a report leads straight to the capture."""
    folder = ROOT / ".github" / "ISSUE_TEMPLATE"
    forms = ("bug_report.yml", "register_issue.yml", "hardware_compatibility.yml")
    templates = (*forms, "bug_report.md", "register_issue.md", "hardware_compatibility.md", "field_diagnostics.md")

    for name in templates:
        text = (folder / name).read_text(encoding="utf-8")
        assert "IDM Web Capture" in text, name
        assert "https://idmtools.xerolux.de/en/#download" in text, name
        assert "https://idmtools.xerolux.de/download/idm-web-capture-" in text, name
        assert "Vorgangsnummer" in text, name
        assert "32 characters" in text, name
        assert "Never attach a capture" in text, name

    for name in forms:
        form = yaml.safe_load((folder / name).read_text(encoding="utf-8"))
        fields = {item["id"]: item for item in form["body"] if "id" in item}
        field = fields["web_capture_case"]
        assert field["type"] == "input", name
        assert field["validations"]["required"] is True, name


def test_open_work_audit_separates_local_work_from_external_blockers() -> None:
    audit = (ROOT / "docs" / "dev" / "open-work-audit.md").read_text(encoding="utf-8")

    assert "Done locally" in audit
    assert "Externally blocked" in audit
    assert "Smart Energy & Comfort follow-up" in audit
    assert "do not estimate, and do not change write paths" in audit
    assert "stable contract for custom\nintegrations" in audit
    assert "supports_shared_connection=False" in audit
