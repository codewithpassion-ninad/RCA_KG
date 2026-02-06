# graph_builder.py
from langchain_core.documents import Document
import asyncio
import json


def canonicalize_name(name: str) -> str:
    return name.strip().lower()


def build_cypher_from_graph(graph):
    statements = []

    for node in graph["nodes"]:
        key = canonicalize_name(node["name"])

        statements.append(f"""
        MERGE (n:Entity {{ key: '{key}', type: '{node["type"]}' }})
        ON CREATE SET n.name = '{node["name"]}'
        """)

    for rel in graph["relationships"]:
        src_key = canonicalize_name(rel["source"])
        tgt_key = canonicalize_name(rel["target"])

        statements.append(f"""
        MATCH (s:Entity {{ key: '{src_key}', type: '{rel["source_type"]}' }})
        MATCH (t:Entity {{ key: '{tgt_key}', type: '{rel["target_type"]}' }})
        MERGE (s)-[:{rel["type"]}]->(t)
        """)

    return "\n".join(statements)

output_format = {
    "nodes": [
        {
        "name": "<string>",
        "type": "<node_type>"
        }
    ],
    "relationships": [
        {
        "source": "<node_name>",
        "source_type": "<node_type>",
        "target": "<node_name>",
        "target_type": "<node_type>",
        "type": "<relationship_type>"
    }]
}


async def build_graph(llm, validated_doc):
    schema = validated_doc["schema"]

    response = await asyncio.to_thread(
        llm.run,
        "graph_structure_generation",
        node_types = schema["node_types"],
        relationship_types = schema["relationship_types"],
        entities = json.dumps(validated_doc["entities"], indent=2),
        relationships = json.dumps(validated_doc["relationships"], indent=2),
        output_format = output_format
    )
    return json.loads(response)
