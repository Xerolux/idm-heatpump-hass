"""Keep both public references aligned with the reviewed inspection fields."""

from pathlib import Path

from idm_heatpump.inspection_fields import ALLOWED_FIELDS


def test_technician_reference_fields() -> None:
    expected = {(page, key) for page, keys in ALLOWED_FIELDS.items() for key in keys}
    for language in ("", "de"):
        path = Path("docs/wiki") / language / "Navigator-Technician-Reference.md"
        found: set[tuple[str, str]] = set()
        page = ""
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.startswith("`N2_"):
                page = line.strip("`")
            elif line.startswith("| ") and line.endswith("` |"):
                label, domain, meaning, key = line[2:-2].split(" | ")
                assert label and domain and meaning
                pair = (page, key.strip("`"))
                assert pair not in found
                found.add(pair)
        assert found == expected
