"""
iXBRL Field Extractor
Parses an iXBRL filing and returns all tagged financial fields as a dict.
"""

from lxml import etree
import json
from pathlib import Path


# Common iXBRL namespace variants used in UK filings
IX_NAMESPACES = [
    "http://www.xbrl.org/2013/inlineXBRL",
    "http://www.xbrl.org/2008/inlineXBRL",
]
XBRLI_NAMESPACES = [
    "http://www.xbrl.org/2003/instance",
]


def _iter_ns(root):
    """
    Collect all namespaces declared anywhere in the document.
    Returns a flat dict of prefix -> uri.
    """
    ns_map = {}
    for elem in root.iter():
        if hasattr(elem, 'nsmap'):
            for prefix, uri in (elem.nsmap or {}).items():
                if prefix and uri:
                    ns_map[prefix] = uri
    return ns_map


def parse_ixbrl(filepath: str) -> dict:
    path = Path(filepath)

    # Try XML parser first (preserves namespaces); fall back to HTML parser
    try:
        tree = etree.parse(str(path), parser=etree.XMLParser(recover=True))
    except Exception:
        tree = etree.parse(str(path), parser=etree.HTMLParser())

    root = tree.getroot()

    # Collect all namespaces in the document
    ns_map = _iter_ns(root)

    # Find the iXBRL namespace actually used in this file
    ix_ns = None
    for uri in IX_NAMESPACES:
        if uri in ns_map.values():
            ix_ns = uri
            break

    # Fallback: scan every element for nonFraction/nonNumeric by local name
    fields = {}
    period_end = "unknown"
    company_name = "unknown"

    for elem in root.iter():
        tag = elem.tag if isinstance(elem.tag, str) else ""
        # Strip namespace URI to get local name
        local = tag.split("}")[-1] if "}" in tag else tag

        # --- Financial value tags (numeric only) ---
        # Only nonFraction = numeric financial values; nonNumeric = narrative text, skip it
        if local == "nonFraction":
            tag_name = elem.get("name", "")
            # Strip namespace prefix (ns5:CurrentAssets → CurrentAssets)
            local_name = tag_name.split(":")[-1] if ":" in tag_name else tag_name
            raw = (elem.text or "").strip().replace(",", "").replace("\xa0", "")
            if local_name and raw:
                try:
                    fields[local_name] = float(raw)
                except ValueError:
                    pass  # skip values that can't be converted to a number

        # --- Period end date ---
        if local == "endDate":
            date_text = (elem.text or "").strip()
            if date_text:
                # Collect all, pick most common later
                if period_end == "unknown":
                    period_end = date_text
                # We'll overwrite with the most common below

        # --- Company name ---
        if local in ("nonNumeric", "nonnumeric"):
            tag_name = elem.get("name", "")
            tag_local = tag_name.split(":")[-1] if ":" in tag_name else tag_name
            if tag_local in (
                "EntityCurrentLegalOrRegisteredName",
                "CompanyName",
                "NameEntityOfficers",
                "BusinessNameLine1",
            ) and elem.text:
                company_name = elem.text.strip()

    # Find most common endDate if multiple exist
    all_dates = []
    for elem in root.iter():
        tag = elem.tag if isinstance(elem.tag, str) else ""
        local = tag.split("}")[-1] if "}" in tag else tag
        if local == "endDate":
            d = (elem.text or "").strip()
            if d:
                all_dates.append(d)
    if all_dates:
        period_end = max(set(all_dates), key=all_dates.count)

    return {
        "file": path.name,
        "company_name": company_name,
        "period_end": period_end,
        "fields": fields,
    }


def debug_dump(filepath: str, max_tags: int = 30):
    """
    Print the first N unique element local names found in the file.
    Use this to diagnose what tags are actually present.
    """
    path = Path(filepath)
    try:
        tree = etree.parse(str(path), parser=etree.XMLParser(recover=True))
    except Exception:
        tree = etree.parse(str(path), parser=etree.HTMLParser())

    root = tree.getroot()
    seen = set()
    print(f"\n=== DEBUG: tag sample from {path.name} ===")
    for elem in root.iter():
        tag = elem.tag if isinstance(elem.tag, str) else ""
        local = tag.split("}")[-1] if "}" in tag else tag
        ns = tag.split("}")[0].lstrip("{") if "}" in tag else "no-namespace"
        key = (ns, local)
        if key not in seen:
            seen.add(key)
            name_attr = elem.get("name", "")
            print(f"  ns={ns[:60]}  local={local}  name={name_attr[:60]}")
        if len(seen) >= max_tags:
            break
    print(f"=== END DEBUG ({len(seen)} unique tags shown) ===\n")


def parse_all(folder: str) -> list[dict]:
    results = []
    for ext in ("*.html", "*.xhtml", "*.htm"):
        for f in Path(folder).glob(ext):
            print(f"Parsing: {f.name}")
            result = parse_ixbrl(str(f))
            print(f"  → {len(result['fields'])} fields | period end: {result['period_end']} | company: {result['company_name']}")
            results.append(result)
    return results


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Usage: python ixbrl_parser.py <file_or_folder>")
        print("       python ixbrl_parser.py --debug <file>   (inspect raw tags)")
        sys.exit(1)

    if sys.argv[1] == "--debug" and len(sys.argv) >= 3:
        debug_dump(sys.argv[2])
        sys.exit(0)

    target = sys.argv[1]

    if Path(target).is_dir():
        results = parse_all(target)
    else:
        results = [parse_ixbrl(target)]

    out_path = Path("extracted_fields.json")
    with open(out_path, "w") as f:
        json.dump(results, f, indent=2)

    print(f"\nDone. Saved to {out_path}")
    print(f"Total companies parsed: {len(results)}")
    print(f"Total fields extracted: {sum(len(r['fields']) for r in results)}")
