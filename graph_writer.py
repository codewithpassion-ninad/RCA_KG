from neo4j import GraphDatabase

class Neo4jWriter:
    def __init__(self, uri, username, password):
        self.driver = GraphDatabase.driver(uri, auth=(username, password))

    def close(self):
        self.driver.close()

    def run_cypher(self, cypher: str):
        with self.driver.session() as session:
            session.run(cypher)
