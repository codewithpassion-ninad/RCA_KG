# pipeline.py
import os
import asyncio
from dotenv import load_dotenv

from llm_layer.llm_client import LLMClient
from llm_layer.llm_init import register_all_prompts
from chunker import TelecomSpecChunker
from extractor import extract_entities_and_relations, normalize_extraction, normalize_entity, normalize_relationship
from schema_induction import induce_schema_from_extraction
from validator import validate_schema, validate_query
from filter_valid import prune_extraction, filter_new_graph_elements
# from storage import append_validated_result
from storage import append_graph_docs
from graph_builder import build_graph, build_cypher_from_graph

load_dotenv(override=True)

NEO4J_URI = os.environ["NEO4J_URI"]
NEO4J_USERNAME = os.environ["NEO4J_USERNAME"]
NEO4J_PASSWORD = os.environ["NEO4J_PASSWORD"]

instance_name = "rca1"
instance_pass = "ninadrca1"


async def run_pipeline(spec_text):
    llm = LLMClient()
    register_all_prompts(llm)

    # Step 1: Chunk
    chunker = TelecomSpecChunker(chunk_size=2000)
    docs = chunker.chunk_spec(spec_text, "TS 23.502")
    # print(docs)

    validated_path = "validated_results.jsonl"
    graph_docs_path = "graph_docs.jsonl"

    for doc in docs:
        # Step 2: Extract the entities and relations
        raw_extraction = await extract_entities_and_relations(llm, doc)
        print("Raw extraction: ", raw_extraction)
        extraction = normalize_extraction(raw_extraction, doc_id=raw_extraction["doc_id"])

        print("Extracted content: ", extraction)
        # Step 3: Induce Schema
        schema = induce_schema_from_extraction(extraction)
        print("Schema Induced: ", schema)

        invalid_node_types = []
        invalid_relationship_types = []

        # Step 4: Validate Schema
        validation = validate_schema(schema, doc)

        # Step 5: Remove invalid nodes and relationships
        if validation is not None:
            invalid_node_types = validation.get("invalid_node_types", [])
            invalid_relationship_types = validation.get("invalid_relationship_types", [])
        else:
            print(f"[WARN] No invalid node types and relationship types for {extraction['doc_id']}")
        
        cleaned = prune_extraction(
            extraction,
            invalid_node_types,
            invalid_relationship_types
        )

        # norm_entities = [normalize_entity(e) for e in cleaned["entities"]]
        # norm_rels = [normalize_relationship(r) for r in cleaned["relationships"]]

        # # Deduplicate globally
        # new_entities, new_rels = filter_new_graph_elements(norm_entities, norm_rels)

        # if not new_entities and not new_rels:
        #     print(f"[SKIP] No new graph elements in {extraction['doc_id']}")
        #     continue

        validated_doc = {
            "doc_id": extraction["doc_id"],
            "schema": schema,
            "entities": cleaned["entities"],
            "relationships": cleaned["relationships"]
        }

        # Step 6: Store the validated doc in the json file, later will be used for Graph Transformer 
        # append_validated_result(validated_path, validated_doc)

        # Build graph only if a valid schema exists
        if not schema:
            print(f"[SKIP] No schema generated for {extraction['doc_id']}")
        elif not schema.get("node_types") and not schema.get("relationship_types"):
            print(f"[SKIP] Empty schema for {extraction['doc_id']}")
        else:
            graph_json = await build_graph(
                llm=llm,
                validated_doc=validated_doc,
            )
            cypher_query = build_cypher_from_graph(graph_json)
            validated_query = validate_query(cypher_query, validated_doc)
            append_graph_docs(graph_docs_path, validated_query)
            # TODO: push to Neo4j here
            # insert_into_neo4j(graph_docs)

            print(f"[OK] Graph built for {extraction['doc_id']}")

    print("\n[PIPELINE COMPLETE]")

if __name__ == "__main__":
    SPEC_TEXT = open("ts_23502_excerpt.txt").read()
    asyncio.run(run_pipeline(SPEC_TEXT))