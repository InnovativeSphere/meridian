"""
parse_codebook.py — NLSS DDI/XML codebook parser for Meridian.

Parses the NLSS codebook XML file and extracts two dictionaries:
  1. variable_labels: maps cryptic variable names (e.g., 's14q02')
     to human‑readable labels (e.g., 'Dwelling Type').
  2. category_labels: maps (variable_name, category_code) pairs
     to their meaning (e.g., ('s14q02', '2') -> 'Semi‑Detached House').

This is the foundation of the entire NLSS pipeline — without it,
the raw survey CSVs are an unreadable grid of codes and numbers.
"""

import sys
from pathlib import Path

# Add the project root to sys.path so that config and other modules can be imported
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import xml.etree.ElementTree as ET
from typing import Dict, Tuple
from config import settings


def parse_codebook(xml_path: str) -> Tuple[Dict[str, str], Dict[Tuple[str, str], str]]:
    """
    Parse the NLSS DDI/XML codebook and extract label mappings.

    Args:
        xml_path: Path to the NLSS codebook XML file.

    Returns:
        A tuple of (variable_labels, category_labels):
          - variable_labels: {variable_name: label_text}
          - category_labels: {(variable_name, category_code): meaning_text}
    """
    # Parse the XML tree
    tree = ET.parse(xml_path)
    root = tree.getroot()

    # Define the namespace used in DDI XML files
    ns = {'ddi': 'http://www.icpsr.umich.edu/DDI'}

    variable_labels: Dict[str, str] = {}
    category_labels: Dict[Tuple[str, str], str] = {}

    # Iterate over every <var> element in the codebook
    for var in root.findall('.//ddi:var', ns):
        # Get the variable name (e.g., 's14q02')
        var_name = var.get('name')
        if not var_name:
            continue

        # Extract the variable label (the human‑readable question text)
        labl = var.find('ddi:labl', ns)
        if labl is not None and labl.text:
            variable_labels[var_name] = labl.text.strip()

        # Extract category mappings (e.g., code '2' -> 'Semi‑Detached House')
        for catgry in var.findall('ddi:catgry', ns):
            cat_value = catgry.find('ddi:catValu', ns)
            cat_label = catgry.find('ddi:labl', ns)

            if cat_value is not None and cat_value.text and cat_label is not None and cat_label.text:
                key = (var_name, cat_value.text.strip())
                category_labels[key] = cat_label.text.strip()

    return variable_labels, category_labels


# ----------------------------------------------------------------------
# QUICK SELF‑TEST — run this file directly to see sample output
# ----------------------------------------------------------------------
if __name__ == "__main__":
    print("Parsing NLSS codebook...")
    var_labels, cat_labels = parse_codebook(settings.nlss_codebook_path)

    print(f"\n✅ Parsed {len(var_labels)} variable labels.")
    print(f"✅ Parsed {len(cat_labels)} category code mappings.")

    # Show a few examples
    print("\n--- Sample Variable Labels ---")
    for i, (name, label) in enumerate(var_labels.items()):
        if i >= 10:
            break
        print(f"  {name}: {label}")

    print("\n--- Sample Category Mappings ---")
    for i, ((var, code), meaning) in enumerate(cat_labels.items()):
        if i >= 10:
            break
        print(f"  ({var}, {code}) -> {meaning}")