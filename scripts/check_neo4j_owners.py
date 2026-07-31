from neo4j import GraphDatabase
import os

uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
user = os.getenv("NEO4J_USER", "neo4j")
pw = os.getenv("NEO4J_PASSWORD", "password123")

driver = GraphDatabase.driver(uri, auth=(user, pw))
with driver.session() as session:
    res = session.run("MATCH (d:Developer)-[r:PRIMARY_OWNER_OF]->(f:File) RETURN d.name as name, f.id as file, r.percentage as percentage LIMIT 20")
    print("--- PRIMARY OWNERS IN NEO4J ---")
    for r in res:
        print(f"Developer: {r['name']}, File: {r['file']}, Percentage: {r['percentage']}")
driver.close()
