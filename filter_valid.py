# # filter_valid.py
# def filter_validated(validated):
#     entities = [
#         e for e in validated["entities"]
#         if e["status"] == "VALID"
#     ]
#     relationships = [
#         r for r in validated["relationships"]
#         if r["status"] == "VALID"
#     ]
#     return entities, relationships


# filter_valid.py
# def prune_extraction(extraction, invalid_nodes, invalid_rels):
#     valid_entities = [
#         e for e in extraction["entities"]
#         if e["type"] not in invalid_nodes
#     ]
    
#     print("Extraction: ", extraction)
#     print("Invalid Relationships: ", invalid_rels)

#     valid_entity_names = {e["name"] for e in valid_entities}

#     valid_relationships = [
#         r for r in extraction["relationships"]
#         if r["type"] not in invalid_rels
#         and r["source"] in valid_entity_names
#         and r["target"] in valid_entity_names
#     ]

#     print("Valid Entities: ", valid_entities)
#     print("Valid Relationships: ", valid_relationships)

#     return {
#         "doc_id": extraction["doc_id"],
#         "entities": valid_entities,
#         "relationships": valid_relationships
#     }

def prune_extraction(extraction, invalid_nodes, invalid_rels):
    valid_entities = []

    for e in extraction["entities"]:
        name = e.get("name") or e.get("id") or e.get("value")
        etype = e.get("type")

        if not name or not etype:
            continue

        if etype in invalid_nodes:
            continue

        valid_entities.append({
            "name": name,
            "type": etype
        })

    valid_entity_names = {e["name"] for e in valid_entities}

    valid_relationships = [
        r for r in extraction["relationships"]
        if r.get("type") not in invalid_rels
        and r.get("source") in valid_entity_names
        and r.get("target") in valid_entity_names
    ]

    return {
        "doc_id": extraction["doc_id"],
        "entities": valid_entities,
        "relationships": valid_relationships
    }

GLOBAL_NODE_REGISTRY = set()
GLOBAL_REL_REGISTRY = set()


def filter_new_graph_elements(entities, relationships):
    new_entities = []
    new_relationships = []

    for e in entities:
        key = (e["label"], e["key"])
        if key not in GLOBAL_NODE_REGISTRY:
            GLOBAL_NODE_REGISTRY.add(key)
            new_entities.append(e)

    for r in relationships:
        rel_key = (r["source"], r["type"], r["target"])
        if rel_key not in GLOBAL_REL_REGISTRY:
            GLOBAL_REL_REGISTRY.add(rel_key)
            new_relationships.append(r)

    return new_entities, new_relationships
