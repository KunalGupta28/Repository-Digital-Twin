import os
import json
import logging
from typing import Dict, Any
from fastapi import APIRouter, HTTPException
from neo4j import GraphDatabase, Driver

router = APIRouter()
logger = logging.getLogger("RDT.ArchitectureAPI")

def get_neo4j_driver() -> Driver:
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    pw = os.getenv("NEO4J_PASSWORD", "password123")
    return GraphDatabase.driver(uri, auth=(user, pw))

@router.get("/architecture/{node_id:path}")
def get_architecture(node_id: str):
    """Generates natural-language architectural explanation and summary of a codebase node."""
    driver = get_neo4j_driver()
    
    # 1. Fetch structural context: type, callers, subclasses, defined file, ownership
    cypher_structure = """
    MATCH (n {id: $id})
    OPTIONAL MATCH (n)-[:DEFINED_IN]->(nFile:File)
    OPTIONAL MATCH (caller:Function)-[:CALLS*1..3]->(n)
    OPTIONAL MATCH (caller)-[:DEFINED_IN]->(callerFile:File)
    OPTIONAL MATCH (subClass:Class)-[:INHERITS_FROM]->(n)
    
    // Ownership
    WITH n, nFile, caller, callerFile, subClass
    OPTIONAL MATCH (owner:Developer)-[ow:PRIMARY_OWNER_OF]->(targetFile:File)
    WHERE targetFile = nFile OR (targetFile = n AND n:File)
    
    RETURN labels(n)[0] AS type,
           coalesce(nFile.id, n.id) AS file_path,
           collect(distinct caller.id) AS callers,
           collect(distinct callerFile.id) AS caller_files,
           collect(distinct subClass.id) AS subclasses,
           owner.name AS primary_owner,
           ow.percentage AS owner_percentage
    """
    
    try:
        with driver.session() as session:
            struct_record = session.run(cypher_structure, id=node_id).single()
            if not struct_record or not struct_record["type"]:
                raise HTTPException(status_code=404, detail="Node not found.")
            
            file_path = struct_record["file_path"]
            
            # 2. Fetch git / bug pattern / PR / Issue context for the file
            cypher_git = """
            MATCH (f:File {id: $file_path})
            OPTIONAL MATCH (dev:Developer)-[mod:MODIFIED]->(f)
            OPTIONAL MATCH (f)<-[:HAS_BUG_PATTERN]-(bug:BugPattern)
            RETURN collect(distinct mod.commit_id) AS commit_ids,
                   collect(distinct {
                       bug_id: bug.bug_id,
                       message: bug.message,
                       commit_id: bug.commit_id
                   }) AS bug_patterns
            """
            git_record = session.run(cypher_git, file_path=file_path).single()
            commit_ids = git_record["commit_ids"] if git_record else []
            bug_patterns = [bp for bp in git_record["bug_patterns"] if bp.get("bug_id")] if git_record else []
            
            # 3. Fetch PRs and Issues connected to those commits
            historical_prs = []
            if commit_ids:
                cypher_prs = """
                MATCH (c:Commit)
                WHERE c.id IN $commit_ids
                MATCH (c)-[:BELONGS_TO]->(pr:PR)
                OPTIONAL MATCH (pr)-[:CLOSES]->(issue:Issue)
                RETURN pr.pr_id AS pr_id,
                       pr.title AS title,
                       pr.url AS url,
                       pr.author AS author,
                       collect(distinct {
                           issue_id: issue.issue_id,
                           title: issue.title,
                           url: issue.url
                       }) AS closed_issues
                """
                pr_records = session.run(cypher_prs, commit_ids=commit_ids)
                for pr in pr_records:
                    historical_prs.append({
                        "pr_id": pr["pr_id"],
                        "title": pr["title"],
                        "url": pr["url"],
                        "author": pr.get("author", "unknown"),
                        "closed_issues": [issue for issue in pr["closed_issues"] if issue.get("issue_id")]
                    })
            
            # Assemble payload
            context_details = {
                "type": struct_record["type"],
                "file_path": file_path,
                "primary_owner": struct_record["primary_owner"] or "None",
                "owner_percentage": struct_record["owner_percentage"] or 0.0,
                "callers": struct_record["callers"] or [],
                "subclasses": struct_record["subclasses"] or [],
                "affected_files": struct_record["caller_files"] or [],
                "bug_patterns": bug_patterns,
                "historical_prs": historical_prs
            }
            
            # Run explainer
            from src.reasoning.llm_client import LLMClient
            llm = LLMClient()
            explanation = llm.explain_architecture(node_id, context_details)
            
            return {
                "node_id": node_id,
                "explanation": explanation,
                "context_details": context_details
            }
            
    except HTTPException as he:
        raise he
    except Exception as e:
        logger.error("Architecture explainer failed: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        driver.close()
