"""
Review IGNORE fields
Walks through every field in field_mapping.json that is mapped to IGNORE and
lets you reassign it to a schema code from schema_codes.txt, or create a new
schema code on the spot.

- Reassignments are saved to field_mapping.json after every change.
- New schema codes are appended to schema_codes.txt.
- A one-time backup is written to field_mapping.backup.json before any edit.

Requires llm_mapper.py (with load_schema_codes) in the same folder.
"""

import json
import shutil
from pathlib import Path

from llm_mapper import load_schema_codes, SCHEMA_FILE, MAPPING_FILE


# ── FILE HELPERS ──────────────────────────────────────────────────────────────

def save_mapping(mapping: dict, path: str):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(mapping, f, indent=2)


def append_code(path: str, code: str, description: str):
    """Add a new 'CODE: description' line to the schema file."""
    text = Path(path).read_text(encoding="utf-8")
    prefix = "" if text.endswith("\n") else "\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(f"{prefix}{code}: {description}\n")


# ── DISPLAY ───────────────────────────────────────────────────────────────────

def assignable_codes(codes: dict) -> list[str]:
    return [c for c in codes if c != "IGNORE"]


def print_codes(codes: dict):
    print("\nAvailable schema codes:")
    for i, code in enumerate(assignable_codes(codes), start=1):
        print(f"  {i:2d}. {code:22s} {codes[code]}")


def print_help():
    print("\n  <number> or <CODE>  assign that schema code")
    print("  Enter or s          keep as IGNORE")
    print("  n                   create a new schema code")
    print("  l                   list schema codes again")
    print("  q                   quit (changes so far are already saved)")


# ── MAIN LOOP ─────────────────────────────────────────────────────────────────

def main():
    codes = load_schema_codes(SCHEMA_FILE)

    with open(MAPPING_FILE, encoding="utf-8") as f:
        mapping = json.load(f)

    backup = Path(MAPPING_FILE).with_suffix(".backup.json")
    if not backup.exists():
        shutil.copy(MAPPING_FILE, backup)
        print(f"Backup saved to {backup}")

    ignored = [name for name, code in mapping.items() if code == "IGNORE"]
    print(f"{len(ignored)} fields are currently mapped to IGNORE.")
    print_codes(codes)
    print_help()

    changed = 0
    new_codes = 0

    try:
        for n, field in enumerate(ignored, start=1):
            while True:
                choice = input(f"\n[{n}/{len(ignored)}] {field}\n  > ").strip()

                # keep as IGNORE
                if choice == "" or choice.lower() == "s":
                    break

                if choice.lower() == "q":
                    raise StopIteration

                if choice.lower() == "l":
                    print_codes(codes)
                    continue

                if choice.lower() in ("h", "?"):
                    print_help()
                    continue

                # create a new code
                if choice.lower() == "n":
                    code = input("  New code name (e.g. COST_OF_SALES): ")
                    code = code.strip().upper().replace(" ", "_")
                    if not code:
                        print("  No name entered.")
                        continue
                    if code in codes:
                        print(f"  {code} already exists. Enter it directly to use it.")
                        continue
                    description = input("  Description: ").strip()
                    if not description:
                        print("  A description is needed so the LLM prompt can use it.")
                        continue
                    append_code(SCHEMA_FILE, code, description)
                    codes[code] = description
                    new_codes += 1
                    print(f"  Added {code} to {SCHEMA_FILE}")
                    # fall through to assign it
                    selected = code

                # pick by number
                elif choice.isdigit():
                    options = assignable_codes(codes)
                    index = int(choice)
                    if not 1 <= index <= len(options):
                        print(f"  Enter a number from 1 to {len(options)}.")
                        continue
                    selected = options[index - 1]

                # pick by code name
                elif choice.upper() in codes and choice.upper() != "IGNORE":
                    selected = choice.upper()

                else:
                    print("  Not recognised. Type h for help.")
                    continue

                mapping[field] = selected
                save_mapping(mapping, MAPPING_FILE)
                changed += 1
                print(f"  {field} -> {selected} (saved)")
                break

    except (StopIteration, KeyboardInterrupt, EOFError):
        print("\nStopping early.")

    print(f"\nDone. {changed} fields reassigned, {new_codes} new codes added.")
    if changed or new_codes:
        print(f"Updated {MAPPING_FILE}.")
        if new_codes:
            print(f"New codes were added to {SCHEMA_FILE}.")
        print("Next: python llm_mapper.py --apply")


if __name__ == "__main__":
    main()