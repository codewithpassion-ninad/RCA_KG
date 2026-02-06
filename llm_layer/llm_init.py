# llm_init.py

def register_all_prompts(llm):

    ###########################################################################
    # 1. CORRECTION PROMPT
    ###########################################################################
    llm.register_prompt(
        "extraction",
        """
        You are a telecom domain expert.

        From the following 3GPP specification text:
        1. Extract all candidate ENTITIES.
        2. Assign each entity a TYPE.
        3. Extract RELATIONSHIPS between entities.

        Rules:
        - Only use information present in the text
        - Do NOT invent entities
        - Output strictly valid JSON
        - Do not include backticks like ```json

        Entity types should be abstract (e.g., NetworkFunction, Procedure, Message, Service).

        Text:
        {input_text}
        """
    )

    # llm.register_prompt(
    #     "cypher_query_generation", 
    #     """
    #     You are an expert Neo4j Cypher generator.

    #     Rules:
    #     - Use MERGE (never CREATE)
    #     - Use node labels exactly as provided
    #     - Use relationship types exactly as provided
    #     - Each node must have a name property
    #     - Do not explain anything
    #     - Output ONLY Cypher statements
    #     - Do not use backticks or other decoration

    #     Schema:
    #     Node Types: {node_types}
    #     Relationship Types: {relationship_types}

    #     Entities:
    #     {entitites}

    #     Relationships:
    #     {relationships}

    #     Generate Cypher now:
    #     """
    # )

    llm.register_prompt(
        "cypher_query_generation", 
        """
        You are an expert Neo4j Cypher generator.

        Rules:
        - Use MERGE (never CREATE)
        - Use node labels exactly as provided
        - Use relationship types exactly as provided
        - Each node must have a name property
        - Do not explain anything
        - Output ONLY Cypher statements
        - Do not use backticks or other decoration

        Schema:
        Node Types: {node_types}
        Relationship Types: {relationship_types}

        Entities:
        {entitites}

        Relationships:
        {relationships}

        Generate Cypher now:
        """
    )

    llm.register_prompt(
        "graph_structure_generation",
        """
        You are an expert knowledge graph extractor.

        Your task is to convert the given entities and relationships into a
        canonical graph structure in JSON.

        STRICT RULES:
        - Output ONLY valid JSON
        - Do NOT include explanations, comments, or markdown
        - Do NOT generate Cypher
        - Do NOT invent new entities or relationships
        - Use ONLY the entities and relationships provided as input
        - Preserve exact names as provided
        - Use relationship types exactly as provided
        - Every node must have:
        - name
        - type
        - Every relationship must have:
        - source
        - source_type
        - target
        - target_type
        - type

        Schema constraints:
        - Allowed node types:
        {node_types}
        - Allowed relationship types:
        {relationship_types}

        Entities:
        {entities}

        Relationships:
        {relationships}

        OUTPUT FORMAT:
        {output_format}
        """
    )
