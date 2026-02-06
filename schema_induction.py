# schema_induction.py
from collections import Counter

def induce_schema_from_extraction(extraction):
    entity_types = Counter()
    relationship_types = Counter()

    for e in extraction.get("entities", []):
        if e.get("type"):
            entity_types[e["type"]] += 1

    for r in extraction.get("relationships", []):
        r_type = r.get("type")
        if r_type:   # 🔑 ignore None / empty
            relationship_types[r_type] += 1

    return {
        "node_types": sorted(entity_types.keys()),
        "relationship_types": sorted(relationship_types.keys())
    }

