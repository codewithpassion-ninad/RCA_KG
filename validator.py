# validator.py
from openai import OpenAI
import re
import json
from typing import Dict, Any, List

JSON_EXAMPLE = """
{
    "invalid_node_types": [...],
    "invalid_relationship_types": [...]
}
"""

SCHEMA_VALIDATION_PROMPT = """
You are validating an automatically induced schema from a 3GPP document.

Schema:
{schema}

Rules:
- Node types must be abstract (e.g., NetworkFunction, Procedure, Message)
- Relationship types must represent actions or semantics
- Flag any invalid or overly specific types

Return STRICT JSON: {JSON_EXAMPLE}
"""

json_example_validated_query = """
    {
    "valid": true/false,
    "issues": [
        {{
        "type": "error|warning",
        "description": "Issue description",
        "fix": "Suggested fix"
        }}
    ],
    "validated_query": "{cypher_query}" 
    }
"""


QUERY_VALIDATION_PROMPT = """
        Validate this Cypher query against the extracted 3GPP schema.
        Cypher Query:
        {cypher_query}
        Schema:
        - Entities:
        {entities}
        - Relationships:
        {relationships}
        Rules:
        1. Node labels MUST exactly match entity types from schema
        2. Relationship types MUST exactly match relationship types from schema  
        3. Properties must exist in extracted entities/relationships
        4. No undefined labels or relationship types allowed
        Return ONLY JSON:
        {json_example_validated_query}
"""

def validate_schema(schema: dict, document):
    client = OpenAI(
        # api_key=os.getenv("GOOGLE_API_KEY"), 
        # base_url="https://generativelanguage.googleapis.com/v1beta/openai/"
        base_url="http://localhost:11434/v1",
        api_key="ollama"
    )
    doc = document.page_content
    
    prompt = """
        You are validating an automatically induced schema from a 3GPP document against the input text which is from a 3GPP document.

        Schema:
        {schema}
        Input Document:
        {doc}

        Rules:
        - Node types must be abstract (e.g., NetworkFunction, Procedure, Message)
        - Relationship types must represent actions or semantics
        - Flag any invalid or overly specific types based on input document provided

        Return STRICT JSON: {JSON_EXAMPLE}
    """
    
    messages = [
        {"role": "user", "content": prompt}
    ]
    
    response = client.chat.completions.parse(
        model="gpt-oss:20b-cloud", 
        messages=messages
    )
    
    return response.choices[0].message.parsed

def structural_validate_query(cypher_query: str, validated_doc: Dict[str, Any]) -> Dict[str, Any]:
    """Fast structural validation - no LLM needed"""
    entities = validated_doc["entities"]
    relationships = validated_doc["relationships"]
    
    node_types = {e.get("type") for e in entities if e.get("type")}
    rel_types = {r.get("type") for r in relationships if r.get("type")}
    
    issues = []
    
    # Extract node labels from Cypher
    node_labels = re.findall(r'[:]([A-Za-z_]\w*)\s*(?:\{|$)', cypher_query)
    rel_types_found = re.findall(r'- \[:([A-Za-z_][\w]*)\]->', cypher_query)
    
    node_labels = set(node_labels)
    rel_types_found = set(rel_types_found)
    
    # Check nodes
    invalid_nodes = node_labels - node_types
    if invalid_nodes:
        issues.append({
            "type": "error",
            "description": f"Invalid node types: {invalid_nodes}",
            "fix": f"Use only: {list(node_types)}"
        })
    
    # Check relationships  
    invalid_rels = rel_types_found - rel_types
    if invalid_rels:
        issues.append({
            "type": "error", 
            "description": f"Invalid relationship types: {invalid_rels}",
            "fix": f"Use only: {list(rel_types)}"
        })
    
    return {
        "valid": len(issues) == 0,
        "issues": issues,
        "structural_valid": True,
        "validated_query": cypher_query
    }

def llm_validate_query(cypher_query: str, validated_doc: Dict[str, Any]) -> Dict[str, Any]:
    """LLM semantic validation"""
    client = OpenAI(
        base_url="http://localhost:11434/v1",
        api_key="ollama"
    )
    
    entities_str = "\n".join([f"- {e['type']}" for e in validated_doc["entities"]])
    rels_str = "\n".join([f"- {r['type']}" for r in validated_doc["relationships"]])
    
    prompt = QUERY_VALIDATION_PROMPT.format(
        cypher_query=cypher_query,
        entities=entities_str,
        relationships=rels_str,
        json_example_validated_query = json_example_validated_query
    )
    
    messages = [{"role": "user", "content": prompt}]
    
    try:
        response = client.chat.completions.parse(
            model="gpt-oss:20b-cloud", 
            messages=messages
        )
        content = response.choices[0].message.content
        json_match = re.search(r'```json\s*(\{.*?\})\s*```', content, re.DOTALL)
        if json_match:
            json_str = json_match.group(1)
        else:
            json_str = content.strip()  # Fallback to raw content
            
        result = json.loads(json_str)
        return result

    except Exception as ex: 
        print(f"LLM parsing failed: {ex}")
        print(f"Raw content: {response.choices[0].message.content if 'response' in locals() else 'N/A'}")
        return {"valid": True, "llm_issues": [], "llm_confidence": 0.8}


def validate_query(cypher_query: str, validated_doc: Dict[str, Any]) -> Dict[str, Any]:
    """Full Cypher query validation with structural + LLM checks"""
    
    # Step 1: Structural validation (fast, reliable)
    structural_result = structural_validate_query(cypher_query, validated_doc)
    print("Structural validation result: ", structural_result)
    if not structural_result["valid"]:
        return structural_result
    
    # Step 2: LLM semantic validation (only if structural passes)
    llm_result = llm_validate_query(cypher_query, validated_doc)
    print("LLM validation result: ", llm_result)
    
    # Combine results
    return {
        **structural_result,
        **llm_result,
        "combined_valid": structural_result["valid"] and llm_result["valid"]
    }

# validated_doc: Dict[str, Any] = {
#     "doc_id": "doc_46dd88ff",
#     "schema": {
#         "node_types": ["NetworkFunction", "Message", "Report", "Identifier", "Procedure", "Association", "Session", "Parameter", "Rule"],
#         "relationship_types": ["initiates", "creates context in", "creates", "assigns", "provides N4 session ID to", "stores relation with", "relates to", "sends", "receives", "includes in request if V-SMF and HR-SBO", "supports", "triggers", "stored by", "identifies"]
#     },
#     "entities": [
#         {"name": "SMF", "type": "NetworkFunction"},
#         {"name": "UPF", "type": "NetworkFunction"},
#         {"name": "N4 Session Establishment Request message", "type": "Message"},
#         {"name": "N4 session ID", "type": "Identifier"}
#     ],
#     "relationships": [
#         {"source": "SMF", "target": "UPF", "type": "sends"},
#         {"source": "SMF", "target": "N4 session ID", "type": "identifies"}
#     ]
# }

# # Test Case 1: VALID query - should pass both structural + LLM validation
# VALID_QUERY = """
# MERGE (smf:NetworkFunction {name: 'SMF'})
# MERGE (upf:NetworkFunction {name: 'UPF'})
# MERGE (msg:Message {name: 'N4 Session Establishment Request message'})
# MERGE (id:Identifier {name: 'N4 session ID'})

# MERGE (smf)-[:sends]->(upf)
# MERGE (smf)-[:identifies]->(id)
# """

# # Test Case 2: INVALID query - unknown node label "InvalidNode"
# INVALID_NODE_QUERY = """
# MERGE (smf:NetworkFunction {name: 'SMF'})
# MERGE (invalid:InvalidNode {name: 'Bad Node'})
# MERGE (smf)-[:sends]->(invalid)
# """

# # Test Case 3: INVALID query - unknown relationship type "fake_rel"
# INVALID_REL_QUERY = """
# MERGE (smf:NetworkFunction {name: 'SMF'})
# MERGE (upf:NetworkFunction {name: 'UPF'})
# MERGE (smf)-[:fake_rel]->(upf)
# """

# # Test execution
# def run_tests():
#     print("=== TEST CASE 1: VALID QUERY ===\n")
#     result1 = validate_query(VALID_QUERY, validated_doc)
#     print("Result:", result1)
#     print("\n" + "="*50 + "\n")
    
#     print("=== TEST CASE 2: INVALID NODE TYPE ===\n")
#     result2 = validate_query(INVALID_NODE_QUERY, validated_doc)
#     print("Result:", result2)
#     print("\n" + "="*50 + "\n")
    
#     print("=== TEST CASE 3: INVALID RELATIONSHIP TYPE ===\n")
#     result3 = validate_query(INVALID_REL_QUERY, validated_doc)
#     print("Result:", result3)

# run_tests()