import os
import sys

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.parsing.ast_extractor import ASTExtractor
from src.parsing.entity_builder import EntityBuilder

GOLDEN_FILE = os.path.abspath("reference/click/src/click/core.py")

def test_ast_extractor_on_golden_file():
    """Asserts that ASTExtractor correctly parses click's core.py golden file."""
    assert os.path.exists(GOLDEN_FILE), f"Golden file not found at: {GOLDEN_FILE}"

    extractor = ASTExtractor()
    raw_data = extractor.parse_file(GOLDEN_FILE)

    # Check structure
    assert raw_data["file_path"] == GOLDEN_FILE
    assert raw_data["size_bytes"] > 0
    assert len(raw_data["classes"]) > 0
    assert len(raw_data["functions"]) > 0

    # Verify well-known Click classes are parsed
    class_names = [cls["name"] for cls in raw_data["classes"]]
    assert "Context" in class_names
    assert "Command" in class_names
    assert "Group" in class_names
    assert "Parameter" in class_names

    # Verify well-known Click methods are parsed with parent class linkages
    methods = {
        (func["name"], func["parent_class"])
        for func in raw_data["functions"]
    }
    assert ("invoke", "Context") in methods
    assert ("main", "Command") in methods
    assert ("get_default", "Option") in methods


def test_entity_builder_output():
    """Asserts that EntityBuilder creates correct node dictionary mappings."""
    workspace_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    extractor = ASTExtractor()
    raw_data = extractor.parse_file(GOLDEN_FILE)

    entities = EntityBuilder.build_entities(raw_data, workspace_root)

    # Ensure we got node structures
    assert len(entities["nodes"]) > 0
    assert len(entities["edges"]) > 0

    types = {e["type"] for e in entities["nodes"]}
    assert "File" in types
    assert "Class" in types
    assert "Function" in types

    # Check ID patterns
    ids = {e["id"] for e in entities["nodes"]}
    assert "reference/click/src/click/core.py" in ids
    assert "reference/click/src/click/core.py::Context" in ids
    assert "reference/click/src/click/core.py::Context.invoke" in ids
