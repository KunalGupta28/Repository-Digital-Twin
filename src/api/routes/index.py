import os
import subprocess
from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel

router = APIRouter()

class IndexRequest(BaseModel):
    repo_path: str = "reference/click"


def run_indexing_pipeline(repo_path: str):
    """Executes the decoupled indexing pipeline CLI stages sequentially in background."""
    try:
        logger_file = "docs/indexing.log"
        os.makedirs("docs", exist_ok=True)
        
        # Get python path from virtualenv or fallback
        python_exe = sys.executable if sys.executable else "python"
        
        with open(logger_file, "w", encoding="utf-8") as log:
            # Stage 1: AST Parser
            log.write("--- STAGE 1: AST PARSER ---\n")
            res1 = subprocess.run(
                [python_exe, "scripts/run_parser.py", "--repo-path", repo_path, "--output", "docs/ast_entities.json"],
                stdout=log, stderr=log, text=True
            )
            
            if res1.returncode != 0:
                log.write("FAILED STAGE 1\n")
                return

            # Stage 2: Graph Seeder
            log.write("\n--- STAGE 2: GRAPH SEEDER ---\n")
            res2 = subprocess.run(
                [python_exe, "scripts/build_graph.py", "--repo-path", repo_path, "--entities-path", "docs/ast_entities.json"],
                stdout=log, stderr=log, text=True
            )
            
            if res2.returncode != 0:
                log.write("FAILED STAGE 2\n")
                return

            # Stage 3: Embedding Loader
            log.write("\n--- STAGE 3: EMBEDDING LOADER ---\n")
            res3 = subprocess.run(
                [python_exe, "scripts/run_embedder.py", "--entities-path", "docs/ast_entities.json"],
                stdout=log, stderr=log, text=True
            )
            
            if res3.returncode != 0:
                log.write("FAILED STAGE 3\n")
                return

            # Stage 4: Validator
            log.write("\n--- STAGE 4: VALIDATOR ---\n")
            subprocess.run(
                [python_exe, "scripts/validate_index.py"],
                stdout=log, stderr=log, text=True
            )
            
    except Exception as e:
        print(f"Background indexing error: {e}")


# Helper sys import for background indexing process
import sys

@router.post("/index")
def trigger_index(payload: IndexRequest, background_tasks: BackgroundTasks):
    """Triggers decoupled codebase indexing in the background."""
    repo_absolute = os.path.abspath(payload.repo_path)
    if not os.path.exists(repo_absolute):
        raise HTTPException(status_code=400, detail=f"Target repository path '{payload.repo_path}' does not exist.")

    background_tasks.add_task(run_indexing_pipeline, payload.repo_path)
    return {
        "status": "started",
        "message": "Repository indexing pipeline initiated in background.",
        "log_file": "docs/indexing.log"
    }
