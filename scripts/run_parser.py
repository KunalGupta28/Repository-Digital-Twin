#!/usr/bin/env python3
"""
Step 1: AST Parser.
Parses a Python source file, extracts classes, functions, and file details,
and returns them as normalized node JSON entities.
"""

import os
import sys
import json
import logging
import argparse
from typing import List, Dict, Any

# Ensure workspace root is in sys.path to resolve src.* imports
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.parsing.ast_extractor import ASTExtractor
from src.parsing.entity_builder import EntityBuilder

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("RDT.ParserCLI")


def parse_arguments() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Extract AST entities and relationships from a repository."
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--file-path",
        type=str,
        help="Path to a single python file to parse."
    )
    group.add_argument(
        "--repo-path",
        type=str,
        help="Path to the local repository directory to parse (scans all files)."
    )
    parser.add_argument(
        "--output",
        type=str,
        default="docs/ast_entities.json",
        help="Path to the JSON output file where AST entities will be saved."
    )
    return parser.parse_args()


def main() -> None:
    """Main execution block."""
    args = parse_arguments()
    workspace_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    
    extractor = ASTExtractor()
    all_entities = []

    if args.file_path:
        file_path = os.path.abspath(args.file_path)
        logger.info("Parsing single file: %s", file_path)
        try:
            raw_data = extractor.parse_file(file_path)
            entities = EntityBuilder.build_entities(raw_data, workspace_root)
            all_entities.extend(entities["nodes"])
            all_entities.extend(entities["edges"])
        except Exception as e:
            logger.error("Failed to parse file %s: %s", file_path, e)
            sys.exit(1)
            
    elif args.repo_path:
        repo_path = os.path.abspath(args.repo_path)
        logger.info("Scanning directory: %s", repo_path)
        if not os.path.exists(repo_path):
            logger.error("Repository path '%s' does not exist.", repo_path)
            sys.exit(1)

        # Parse file items
        parsed_count = 0
        for root, _, files in os.walk(repo_path):
            if ".venv" in root or ".git" in root or "__pycache__" in root:
                continue
            # If scanning workspace root, avoid scanning target reference folder recursively
            if args.repo_path == "." and "reference/click" in root:
                continue
                
            for file in files:
                if file.endswith(".py"):
                    file_path = os.path.join(root, file)
                    try:
                        raw_data = extractor.parse_file(file_path)
                        entities = EntityBuilder.build_entities(raw_data, workspace_root)
                        all_entities.extend(entities["nodes"])
                        all_entities.extend(entities["edges"])
                        parsed_count += 1
                    except Exception as e:
                        logger.warning("Skipping parse error in %s: %s", file_path, e)
        logger.info("Total parsed files count: %d", parsed_count)

    # Save to file
    output_path = os.path.abspath(args.output)
    output_dir = os.path.dirname(output_path)
    if output_dir and not os.path.exists(output_dir):
        os.makedirs(output_dir, exist_ok=True)

    try:
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(all_entities, f, indent=2)
        logger.info("Successfully extracted %d entities. Saved to: %s", len(all_entities), output_path)
    except IOError as e:
        logger.error("Failed to write entities to %s: %s", output_path, e)
        sys.exit(1)


if __name__ == "__main__":
    main()
