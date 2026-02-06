# storage.py
import json

# graph_serializer.py
def serialize_graph_documents(graph_docs):
    serialized = []

    for gd in graph_docs:
        nodes = []
        rels = []

        for n in gd.nodes:
            nodes.append({
                "id": n.id,
                "type": n.type,
                "properties": n.properties or {}
            })

        for r in gd.relationships:
            rels.append({
                "source": r.source.id,
                "target": r.target.id,
                "type": r.type,
                "properties": r.properties or {}
            })

        serialized.append({
            "doc_id": gd.source.metadata.get("doc_id"),
            "nodes": nodes,
            "relationships": rels
        })

    return serialized


def append_validated_result(path, validated_doc):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(validated_doc) + "\n")

def append_graph_docs(path, cypher_query):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(cypher_query) + "\n")