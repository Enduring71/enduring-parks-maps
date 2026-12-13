#!/usr/bin/env python3
"""Apply the workbook's authoritative WDPAIDs to regional Google My Maps KML exports."""
import html
import re
from pathlib import Path

CORRECTIONS = {
    "data/regions/1QFl5zv7rZx8ZeHKiyzfQbB3z3yu7h1A.kml": {
        "Sian Ka'an": "20062",
        "Reserva de la Biosfera Ría Celestún": "71021",
        "Reserva de la Biosfera Pantanos de Centla": "20134",
    },
    "data/regions/1BVtBnjWkGDfvKqm69qzchNyOhhKVi98.kml": {
        "Lagunas de Montebello": "220",
        "La Sepultura": "903011",
        "Selva El Ocote": "903017",
        "Huatulco": "103157",
    },
    "data/regions/1DOIN05MgWswhgZ4P07tosplAwqqIBcI.kml": {
        "Lagunas de Montebello": "220",
        "Naha-Metzabok": "902282",
    },
    "data/regions/1scV4NSLqQKeSuFXQ-mp44S4LaWlKYjE.kml": {
        "Ría Lagartos": "71022",
        "Área de Protección de Flora y Fauna Laguna de Términos": "101430",
        "Arrecife Alacranes": "903003",
        "Reserva de la Biosfera Banco Chinchorro": "103171",
    },
}

def clean(value):
    value = re.sub(r"<!\[CDATA\[|\]\]>", "", value or "")
    return html.unescape(value).strip()

for filename, changes in CORRECTIONS.items():
    source_path = Path(filename)
    output_path = Path("data/processed/regions") / source_path.name
    output_path.parent.mkdir(parents=True, exist_ok=True)
    xml = source_path.read_text(encoding="utf-8")
    seen = {name: 0 for name in changes}

    def update_placemark(match):
        placemark = match.group(0)
        name_match = re.search(r'<Data name="NAME">\s*<value>(.*?)</value>', placemark, re.S)
        name = clean(name_match.group(1)) if name_match else ""
        if name not in changes:
            return placemark
        seen[name] += 1
        new_id = changes[name]
        placemark, n1 = re.subn(
            r'(<Data name="WDPAID">\s*<value>).*?(</value>)',
            lambda m: m.group(1) + new_id + m.group(2),
            placemark, count=1, flags=re.S
        )
        placemark, n2 = re.subn(r'(WDPAID:\s*)[^<\r\n]*', lambda m: m.group(1) + new_id, placemark, count=1)
        if n1 != 1 or n2 != 1:
            raise RuntimeError(f"Could not update both WDPAID representations for {name} in {filename}")
        return placemark

    xml = re.sub(r"<Placemark\b[\s\S]*?</Placemark>", update_placemark, xml)
    wrong = {name: count for name, count in seen.items() if count != 1}
    if wrong:
        raise RuntimeError(f"Expected exactly one polygon per configured name in {filename}; got {wrong}")
    output_path.write_text(xml, encoding="utf-8")
    print(f"Reconciled {sum(seen.values())} polygons from {filename} into {output_path}")
