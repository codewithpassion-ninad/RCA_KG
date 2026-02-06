import json
import asyncio
import uuid
import re


def normalize_extraction(raw_extraction, doc_id):
    # Parse JSON string if needed
    if isinstance(raw_extraction, str):
        raw_extraction = json.loads(raw_extraction)

    entities = []
    relationships = []

    # -----------------------------
    # CASE 1: dict with entities/relationships
    # -----------------------------
    if isinstance(raw_extraction, dict):
        entities = raw_extraction.get("entities", [])
        for r in raw_extraction.get("relationships", []):
            relationships.append({
                "source": r.get("source") or r.get("from") or r.get('subject'),
                "target": r.get("target") or r.get("to") or r.get('object'),
                "type": r.get("relationship") or r.get("type") or r.get('predicate')
            })

    # -----------------------------
    # CASE 2 & 3: list
    # -----------------------------
    elif isinstance(raw_extraction, list):
        for item in raw_extraction:
            if not isinstance(item, dict):
                continue

            # CASE 2: block-style
            if "entities" in item or "relationships" in item:
                entities.extend(item.get("entities", []))
                for r in item.get("relationships", []):
                    relationships.append({
                        "source": r.get("source") or r.get("from"),
                        "target": r.get("target") or r.get("to"),
                        "type": r.get("relationship") or r.get("type")
                    })

            # CASE 3: relationship-only dict
            elif "source" in item and "target" in item:
                relationships.append({
                    "source": item.get("source"),
                    "target": item.get("target"),
                    "type": item.get("relationship") or item.get("type")
                })

    else:
        raise TypeError(f"Unsupported extraction type: {type(raw_extraction)}")

    return {
        "doc_id": doc_id,
        "entities": entities,
        "relationships": relationships
    }


def canonicalize_name(name: str) -> str:
    return name.strip().lower()


def normalize_entity(entity):
    return {
        "label": entity["type"],
        "name": entity["name"],
        "key": canonicalize_name(entity["name"])
    }

def normalize_relationship(rel):
    return {
        "source": canonicalize_name(rel["source"]),
        "target": canonicalize_name(rel["target"]),
        "type": rel["type"].lower()
    }


# raw_extraction = {'doc_id': 'doc_fad71f69', 'entities': [{'name': 'AMF', 'type': 'NetworkFunction'}, {'name': 'UE', 'type': 'UserEquipment'}, {'name': 'AN', 'type': 'NetworkFunction'}, {'name': 'RAN', 'type': 'NetworkFunction'}, {'name': 'UDM', 'type': 'NetworkFunction'}, {'name': 'Nudm_SDM_Notification', 'type': 'ServiceOperation'}, {'name': 'Nudm_SDM_Info', 'type': 'ServiceOperation'}, {'name': 'UE-AMBR', 'type': 'Data'}, {'name': 'UE-Slice-MBR', 'type': 'Data'}, {'name': 'S-NSSAI', 'type': 'Data'}, {'name': 'UE Configuration Update procedure', 'type': 'Procedure'}, {'name': 'UE Parameters Update', 'type': 'Procedure'}, {'name': 'UDM Control Plane Procedure', 'type': 'Procedure'}, {'name': 'Steering of Roaming information', 'type': 'Data'}, {'name': 'Preferred PLMN/access technology combinations', 'type': 'Data'}, {'name': 'Credentials Holder controlled prioritized lists of preferred SNPNs and GINs', 'type': 'Data'}, {'name': 'Localized Services', 'type': 'Service'}, {'name': 'HPLMN', 'type': 'Data'}, {'name': 'Credentials Holder indication', 'type': 'Data'}, {'name': 'Network Slicing Subscription Change Indication', 'type': 'Message'}, {'name': 'CAG information Subscription Change Indication', 'type': 'Message'}, {'name': 'SUPI', 'type': 'Data'}, {'name': 'PEI association', 'type': 'Data'}], 'relationships': [{'source': 'AMF', 'target': 'UE Configuration Update procedure', 'type': 'initiates'}, {'source': 'AMF', 'target': 'UE Parameters Update', 'type': 'initiates'}, {'source': 'UE Parameters Update', 'target': 'UDM Control Plane Procedure', 'type': 'uses'}, {'source': 'UDM', 'target': 'Nudm_SDM_Notification', 'type': 'uses'}, {'source': 'Nudm_SDM_Notification', 'target': 'Steering of Roaming information', 'type': 'updates'}, {'source': 'Steering of Roaming information', 'target': 'UE', 'type': 'stored via'}, {'source': 'UE', 'target': 'UDM', 'type': 'acknowledges via', 'via': 'Nudm_SDM_Info'}, {'source': 'UDM', 'target': 'Network Slicing Subscription Change Indication', 'type': 'provides'}, {'source': 'Network Slicing Subscription Change Indication', 'target': 'UE', 'type': 'sent via', 'via': 'AMF'}, {'source': 'AMF', 'target': 'UE', 'type': 'updates'}, {'source': 'UE', 'target': 'UDM', 'type': 'acknowledges', 'via': 'Nudm_SDM_Info'}, {'source': 'UDM', 'target': 'CAG information Subscription Change Indication', 'type': 'provides'}, {'source': 'CAG information Subscription Change Indication', 'target': 'AMF', 'type': 'sent via'}, {'source': 'AMF', 'target': 'UE', 'type': 'updates'}, {'source': 'UE', 'target': 'AN', 'type': 'context stored at', 'attribute': 'UE-AMBR'}, {'source': 'UE', 'target': 'RAN', 'type': 'context stored at', 'attribute': 'UE-Slice-MBR'}, {'source': 'UE', 'target': 'S-NSSAI', 'type': 'modifies', 'attribute': 'UE-Slice-MBR'}, {'source': 'UDM', 'target': 'SUPI', 'type': 'manages'}, {'source': 'UDM', 'target': 'PEI association', 'type': 'manages'}]}

# print(normalize_extraction(raw_extraction, doc_id=raw_extraction["doc_id"]))




async def extract_entities_and_relations(llm, document):
    response = await asyncio.to_thread(
        llm.run,
        "extraction",
        input_text=document.page_content
    )

    if not response or not response.strip():
        print("[WARN] Empty LLM response, skipping doc")
        return {
            "doc_id": document.metadata.get("doc_id", f"doc_{uuid.uuid4().hex[:8]}"),
            "entities": [],
            "relationships": []
        }

    # Strip markdown fences if present
    cleaned = response.strip()
    cleaned = re.sub(r"^```json|```$", "", cleaned, flags=re.IGNORECASE).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        print("[ERROR] Invalid JSON from LLM:")
        print(cleaned[:500])
        return {
            "doc_id": document.metadata.get("doc_id", f"doc_{uuid.uuid4().hex[:8]}"),
            "entities": [],
            "relationships": []
        }

    entities = []
    relationships = []

    if isinstance(parsed, list):
        for item in parsed:
            if isinstance(item, dict):
                entities.extend(item.get("entities", []))
                relationships.extend(item.get("relationships", []))

    elif isinstance(parsed, dict):
        entities = parsed.get("entities", [])
        relationships = parsed.get("relationships", [])

    return {
        "doc_id": document.metadata.get("doc_id", f"doc_{uuid.uuid4().hex[:8]}"),
        "entities": entities,
        "relationships": relationships
    }