import json
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path

# ── Schema codes ──────────────────────────────────────────────────────────────
SCHEMA_FILE = "schema_codes.txt"   # one "CODE: description" per line


def load_schema_codes(path: str) -> dict[str, str]:
    """Read schema codes from a text file (CODE: description, # for comments)."""
    if not Path(path).exists():
        print(f"Schema file {path} not found.")
        sys.exit(1)

    codes = {}
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if ":" not in line:
                raise ValueError(f"{path}, line {line_no}: expected 'CODE: description'")
            code, desc = line.split(":", 1)
            codes[code.strip()] = desc.strip()

    if "IGNORE" not in codes:
        raise ValueError(f"{path} must include an IGNORE code")
    return codes


SCHEMA_CODES = load_schema_codes(SCHEMA_FILE)


# ── Company class ─────────────────────────────────────────────────────────────
class Company:
    def __init__(self, file: str, company_name: str, period_end: str, mapped_fields: dict):
        self.file         = file
        self.company_name = company_name
        self.period_end   = period_end

        # Initialise every schema code to None, then fill in what was mapped
        self.fields: dict[str, Optional[float]] = {code: None for code in SCHEMA_CODES}
        for code, value in mapped_fields.items():
            if code in self.fields:
                self.fields[code] = value

        self.ratios: dict[str, Optional[float]] = {}

    # ── Field access ──────────────────────────────────────────────────────────
    def get(self, code: str) -> Optional[float]:
        """Return the value for a schema code, or None if not available."""
        return self.fields.get(code)

    def has(self, code: str) -> bool:
        """Return True if the company has a non-None value for this code."""
        return self.fields.get(code) is not None

    # ── Summary helpers ───────────────────────────────────────────────────────
    def available_fields(self) -> list[str]:
        """List of schema codes that have a value."""
        return [code for code, value in self.fields.items() if value is not None]

    def missing_fields(self) -> list[str]:
        """List of schema codes with no value."""
        return [code for code, value in self.fields.items() if value is None]

    def coverage(self) -> str:
        """Percentage of schema codes that have a value."""
        pct = len(self.available_fields()) / len(SCHEMA_CODES) * 100
        return f"{pct:.0f}%"

    def infer_size(self) -> str:
        """
        Rough size classification based on available fields.
        Medium: has P&L fields (turnover, gross profit)
        Small:  has current asset breakdown but no P&L
        Micro:  only basic balance sheet totals
        """
        if self.has("TURNOVER") or self.has("GROSS_PROFIT"):
            return "medium"
        if self.has("CURR_ASSETS") and (self.has("DEBTORS") or self.has("CASH")):
            return "small"
        return "micro"

    # ── Serialisation ─────────────────────────────────────────────────────────
    def to_dict(self) -> dict:
        return {
            "file":         self.file,
            "company_name": self.company_name,
            "period_end":   self.period_end,
            "size":         self.infer_size(),
            "fields":       self.fields,
            "ratios":       self.ratios,
        }

    def __repr__(self) -> str:
        return (
            f"Company({self.company_name!r}, {self.period_end}, "
            f"size={self.infer_size()}, coverage={self.coverage()})"
        )


# ── Loader ────────────────────────────────────────────────────────────────────
def load_companies(normalised_json_path: str) -> list[Company]:
    """
    Load normalised_data.json and return a list of Company objects.
    Expects the JSON produced by llmparser.py --apply.
    """
    with open(normalised_json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    companies = []
    for entry in data:
        company = Company(
            file          = entry.get("file", "unknown"),
            company_name  = entry.get("company_name", "unknown"),
            period_end    = entry.get("period_end", "unknown"),
            mapped_fields = entry.get("fields", {}),
        )
        companies.append(company)

    return companies


# ── Main ──────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "normalised_data.json"

    companies = load_companies(path)

    print(f"\nLoaded {len(companies)} companies\n")
    print(f"{'Company':<45} {'Period':<12} {'Size':<8} {'Coverage'}")
    print("-" * 80)
    for c in companies:
        print(f"{c.company_name:<45} {c.period_end:<12} {c.infer_size():<8} {c.coverage()}")

    print("\n--- Available fields per company ---")
    for c in companies:
        print(f"\n{c.company_name}")
        for code in c.available_fields():
            print(f"  {code:<25} {c.get(code):>15,.2f}")
