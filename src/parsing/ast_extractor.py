import os
from typing import List, Dict, Any, Optional
from tree_sitter import Language, Parser, Query, QueryCursor, Node
import tree_sitter_python as tspython

# Load Python grammar
PY_LANGUAGE = Language(tspython.language())

# Declarative SCM query to identify classes, functions, and import statements
SCM_QUERY = """
(class_definition) @class_def
(function_definition) @function_def
(import_statement) @import
(import_from_statement) @import_from
"""

class ASTExtractor:
    """
    Parses Python source files using Tree-sitter and extracts structural code entities,
    inheritance, import maps, and direct callable call sites.
    """

    def __init__(self):
        self.parser = Parser(PY_LANGUAGE)

    def parse_file(self, file_path: str) -> Dict[str, Any]:
        """
        Parses a single python file and returns its classes, functions, imports, and file details.
        """
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"File not found: {file_path}")

        with open(file_path, "r", encoding="utf-8") as f:
            code = f.read()

        code_bytes = code.encode("utf-8")
        tree = self.parser.parse(code_bytes)
        root_node = tree.root_node

        query = Query(PY_LANGUAGE, SCM_QUERY)
        cursor = QueryCursor(query)
        captures = cursor.captures(root_node)

        classes = []
        functions = []
        imports = []

        for node in captures.get("class_def", []):
            class_info = self._extract_class_info(node)
            if class_info:
                classes.append(class_info)

        for node in captures.get("function_def", []):
            func_info = self._extract_function_info(node)
            if func_info:
                functions.append(func_info)

        # Collect imports
        for node in captures.get("import", []) + captures.get("import_from", []):
            imports.extend(self._extract_imports(node))

        return {
            "file_path": file_path,
            "size_bytes": len(code_bytes),
            "classes": classes,
            "functions": functions,
            "imports": imports
        }

    def _extract_class_info(self, node: Node) -> Optional[Dict[str, Any]]:
        """Extracts properties and superclasses from a class_definition node."""
        name_node = node.child_by_field_name("name")
        if not name_node:
            for child in node.children:
                if child.type == "identifier":
                    name_node = child
                    break
        
        if not name_node:
            return None

        class_name = name_node.text.decode("utf-8")
        start_line = node.start_point[0] + 1  # 1-indexed
        end_line = node.end_point[0] + 1

        # Extract superclasses (inheritance)
        superclasses = []
        arg_list = node.child_by_field_name("superclasses")
        if not arg_list:
            for child in node.children:
                if child.type == "argument_list":
                    arg_list = child
                    break
        if arg_list:
            for arg in arg_list.children:
                if arg.type in ["identifier", "attribute"]:
                    superclasses.append(arg.text.decode("utf-8"))

        return {
            "name": class_name,
            "start_line": start_line,
            "end_line": end_line,
            "superclasses": superclasses
        }

    def _extract_function_info(self, node: Node) -> Optional[Dict[str, Any]]:
        """Extracts properties and recursively traverses internal code calls inside function body."""
        name_node = node.child_by_field_name("name")
        if not name_node:
            for child in node.children:
                if child.type == "identifier":
                    name_node = child
                    break

        if not name_node:
            return None

        func_name = name_node.text.decode("utf-8")
        start_line = node.start_point[0] + 1
        end_line = node.end_point[0] + 1

        # Determine class context by walking up parent tree
        parent_class_name: Optional[str] = None
        parent = node.parent
        while parent:
            if parent.type == "class_definition":
                p_name_node = parent.child_by_field_name("name")
                if p_name_node:
                    parent_class_name = p_name_node.text.decode("utf-8")
                break
            parent = parent.parent

        # Recursively find call sites inside function body
        calls = []
        self._find_calls(node, calls)

        # Retrieve raw body code snippet for semantic embeddings chunking
        body_node = node.child_by_field_name("body")
        body_code = ""
        if body_node:
            body_code = body_node.text.decode("utf-8")

        return {
            "name": func_name,
            "start_line": start_line,
            "end_line": end_line,
            "parent_class": parent_class_name,
            "calls": calls,
            "body_code": body_code
        }

    def _find_calls(self, node: Node, calls_list: List[Dict[str, Any]]):
        """Recursively walks subnodes to locate function/method call sites."""
        if node.type == "call":
            func_node = node.child_by_field_name("function")
            if func_node:
                if func_node.type == "identifier":
                    calls_list.append({
                        "name": func_node.text.decode("utf-8"),
                        "type": "direct",
                        "line": node.start_point[0] + 1
                    })
                elif func_node.type == "attribute":
                    obj_node = func_node.child_by_field_name("object")
                    attr_node = func_node.child_by_field_name("attribute")
                    if attr_node:
                        obj_name = obj_node.text.decode("utf-8") if obj_node else ""
                        calls_list.append({
                            "name": attr_node.text.decode("utf-8"),
                            "object": obj_name,
                            "type": "attribute",
                            "line": node.start_point[0] + 1
                        })
        for child in node.children:
            self._find_calls(child, calls_list)

    def _extract_imports(self, node: Node) -> List[Dict[str, Any]]:
        """Extracts modules and names imported inside the file."""
        imports = []
        if node.type == "import_statement":
            for child in node.children:
                if child.type == "dotted_name":
                    imports.append({"module": child.text.decode("utf-8"), "names": []})
                elif child.type == "aliased_import":
                    name_node = child.child_by_field_name("name")
                    if name_node:
                        imports.append({"module": name_node.text.decode("utf-8"), "names": []})
        elif node.type == "import_from_statement":
            module_node = node.child_by_field_name("module_name")
            if module_node:
                module_name = module_node.text.decode("utf-8")
                names = []
                for child in node.children:
                    if child.type == "dotted_name" and child != module_node:
                        names.append(child.text.decode("utf-8"))
                    elif child.type == "aliased_import":
                        name_node = child.child_by_field_name("name")
                        if name_node:
                            names.append(name_node.text.decode("utf-8"))
                    elif child.type == "identifier":
                        names.append(child.text.decode("utf-8"))
                imports.append({"module": module_name, "names": names})
        return imports
