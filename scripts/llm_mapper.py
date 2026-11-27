"""
LLM Field Mapper
Reads extracted_fields.json, deduplicates field names across all companies,
sends them to an LLM for mapping to the schema

"""

import json
import os
import sys
from pathlib import Path
from openai import OpenAI

# ── CONFIG ────────────────────────────────────────────────────────────────────

INPUT_FILE     = "extracted_fields.json"   # output from fillings_parser.py
MAPPING_FILE   = "field_mapping.json"      # LLM output saved here for validation
NORMALISED_FILE = "normalised_data.json"   # final output after mapping is applied

# Your common schema codes — extend this list as your project grows
# Format: "CODE": "plain English description"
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

# ── STEP 1: COLLECT UNIQUE FIELD NAMES ───────────────────────────────────────

def collect_unique_fields(input_file: str) -> list[str]:
    """Extract every unique field name across all parsed companies."""
    with open(input_file) as f:
        companies = json.load(f)

    all_fields = set()
    for company in companies:
        all_fields.update(company.get("fields", {}).keys())

    unique = sorted(all_fields)
    print(f"Found {len(unique)} unique field names across {len(companies)} companies.")
    return unique


# ── STEP 2: LLM MAPPING ──────────────────────────────────────────────────────

def build_prompt(field_names: list[str]) -> str:
    schema_lines = "\n".join(f"  {code}: {desc}" for code, desc in SCHEMA_CODES.items())
    fields_lines = "\n".join(f"  - {name}" for name in field_names)

    return f"""You are a financial data analyst helping to normalise UK company balance sheet fields.

Below is a list of field names extracted from UK iXBRL company accounts (FRC taxonomy local names).
Map each field name to exactly one code from the schema below.
If a field is metadata, narrative text, or not a financial figure, map it to IGNORE.

SCHEMA CODES:
{schema_lines}

FIELD NAMES TO MAP:
{fields_lines}

Respond with a JSON object only — no explanation, no markdown, no code fences.
Format:
{{
  "FieldName": "SCHEMA_CODE",
  ...
}}
"""


def map_fields_with_llm(field_names: list[str]) -> dict:
    """Send unique field names to the LLM and return the raw mapping."""
    client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))
    
    # Split into batches of 60 to stay within token limits
    batch_size = 60
    batches = [field_names[i:i+batch_size] for i in range(0, len(field_names), batch_size)]
    combined_mapping = {}

    for i, batch in enumerate(batches):
        print(f"  Sending batch {i+1}/{len(batches)} ({len(batch)} fields) to LLM...")
        prompt = build_prompt(batch)

        response = client.chat.completions.create(
            model="gpt-4o",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,       # deterministic — we want consistent mapping
            response_format={"type": "json_object"},
        )

        raw = response.choices[0].message.content.strip()

        try:
            batch_mapping = json.loads(raw)
            combined_mapping.update(batch_mapping)
        except json.JSONDecodeError:
            print(f"  Warning: LLM response for batch {i+1} was not valid JSON.")
            print(f"  Raw response: {raw[:300]}")

    return combined_mapping


# ── STEP 3: SAVE MAPPING FOR HUMAN VALIDATION ─────────────────────────────────

def save_mapping(mapping: dict, output_file: str):
    """Save the LLM mapping as a JSON file for you to review and correct."""
    with open(output_file, "w") as f:
        json.dump(mapping, f, indent=2)
    print(f"\nMapping saved to {output_file}")
    print("Review and correct any mistakes before running --apply.")


# ── STEP 4: APPLY VALIDATED MAPPING TO ALL COMPANIES ─────────────────────────

def apply_mapping(input_file: str, mapping_file: str, output_file: str):
    """
    Apply the validated field mapping to all companies.
    Produces normalised_data.json where every company uses the same schema codes.
    Fields mapped to IGNORE are dropped.
    """
    with open(input_file) as f:
        companies = json.load(f)
    with open(mapping_file) as f:
        mapping = json.load(f)

    normalised = []
    for company in companies:
        mapped_fields = {}
        for field_name, value in company.get("fields", {}).items():
            code = mapping.get(field_name, "IGNORE")
            if code == "IGNORE":
                continue
            # If multiple fields map to the same code, keep the first (most specific)
            if code not in mapped_fields:
                mapped_fields[code] = value

        normalised.append({
            "file":         company["file"],
            "company_name": company["company_name"],
            "period_end":   company["period_end"],
            "fields":       mapped_fields,
        })

        mapped_count = len(mapped_fields)
        print(f"  {company['company_name']:40s} → {mapped_count} fields mapped")

    with open(output_file, "w") as f:
        json.dump(normalised, f, indent=2)

    print(f"\nNormalised data saved to {output_file}")


# ── ENTRY POINT ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    apply_mode = "--apply" in sys.argv

    if apply_mode:
        # Apply a previously saved (and human-validated) mapping
        if not Path(MAPPING_FILE).exists():
            print(f"No mapping file found at {MAPPING_FILE}.")
            print("Run without --apply first to generate the mapping.")
            sys.exit(1)

        print(f"Applying validated mapping from {MAPPING_FILE}...")
        apply_mapping(INPUT_FILE, MAPPING_FILE, NORMALISED_FILE)

    else:
        # Generate mapping from LLM
        if not Path(INPUT_FILE).exists():
            print(f"Input file {INPUT_FILE} not found.")
            print("Run ixbrl_parser.py first to generate it.")
            sys.exit(1)

        if not os.environ.get("OPENAI_API_KEY"):
            print("OPENAI_API_KEY environment variable not set.")
            print("Set it with: set OPENAI_API_KEY=your-key-here")
            sys.exit(1)

        print("Step 1: Collecting unique field names...")
        unique_fields = collect_unique_fields(INPUT_FILE)

        print("\nStep 2: Sending to LLM for mapping...")
        mapping = map_fields_with_llm(unique_fields)

        print(f"\nStep 3: Saving mapping ({len(mapping)} fields mapped)...")
        save_mapping(mapping, MAPPING_FILE)

        print("\nNext steps:")
        print(f"  1. Open {MAPPING_FILE} and check/correct any wrong mappings")
        print(f"  2. Run: python llm_mapper.py --apply")
        print(f"  3. Your normalised data will be saved to {NORMALISED_FILE}")
