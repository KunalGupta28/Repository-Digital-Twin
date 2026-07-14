import os
from typing import List, Dict, Any, Optional

class EntityBuilder:
    """
    Transforms raw AST extraction details into standard knowledge graph node and edge dictionaries,
    performing static path and identifier resolution.
    """

    @staticmethod
    def build_entities(raw_data: Dict[str, Any], workspace_root: str) -> Dict[str, List[Dict[str, Any]]]:
        """
        Transforms parsed file, class, and function structures into lists of normalized nodes and edges.
        Returns a dict: {"nodes": [...], "edges": [...]}
        """
        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []
        
        file_path = raw_data["file_path"]
        rel_path = os.path.relpath(file_path, workspace_root).replace("\\", "/")

        # 1. File Node Entity
        nodes.append({
            "type": "File",
            "id": rel_path,
            "properties": {
                "path": rel_path,
                "size_bytes": raw_data["size_bytes"]
            }
        })

        # Track local classes and functions for local lookup resolution
        local_classes = {cls["name"]: cls for cls in raw_data["classes"]}
        local_functions = {func["name"]: func for func in raw_data["functions"] if not func["parent_class"]}

        # 2. Class Node Entities & DEFINED_IN relationships
        for cls in raw_data["classes"]:
            class_id = f"{rel_path}::{cls['name']}"
            nodes.append({
                "type": "Class",
                "id": class_id,
                "properties": {
                    "name": cls["name"],
                    "start_line": cls["start_line"],
                    "end_line": cls["end_line"]
                }
            })
            
            # (Class)-[:DEFINED_IN]->(File)
            edges.append({
                "type": "DEFINED_IN",
                "src_id": class_id,
                "tgt_id": rel_path
            })

            # (Class)-[:INHERITS_FROM]->(Class)
            for super_name in cls.get("superclasses", []):
                # Resolve base class
                if super_name in local_classes:
                    tgt_id = f"{rel_path}::{super_name}"
                else:
                    # Resolve base class via imports
                    resolved_tgt = EntityBuilder._resolve_imported_symbol(super_name, raw_data["imports"], rel_path)
                    tgt_id = resolved_tgt if resolved_tgt else f"external::{super_name}"

                edges.append({
                    "type": "INHERITS_FROM",
                    "src_id": class_id,
                    "tgt_id": tgt_id
                })

        # 3. Function/Method Node Entities & DEFINED_IN relationships
        for func in raw_data["functions"]:
            parent_class = func["parent_class"]
            if parent_class:
                func_id = f"{rel_path}::{parent_class}.{func['name']}"
            else:
                func_id = f"{rel_path}::{func['name']}"

            nodes.append({
                "type": "Function",
                "id": func_id,
                "properties": {
                    "name": func["name"],
                    "start_line": func["start_line"],
                    "end_line": func["end_line"],
                    "parent_class": parent_class,
                    "body_code": func.get("body_code", "")
                }
            })

            # (Function)-[:DEFINED_IN]->(File)
            edges.append({
                "type": "DEFINED_IN",
                "src_id": func_id,
                "tgt_id": rel_path
            })

            # Resolve function call sites: (Function)-[:CALLS]->(Function)
            for call in func.get("calls", []):
                call_tgt_id = EntityBuilder._resolve_call_target(
                    call=call,
                    rel_path=rel_path,
                    current_class=parent_class,
                    local_classes=local_classes,
                    local_functions=local_functions,
                    imports=raw_data["imports"]
                )
                if call_tgt_id:
                    edges.append({
                        "type": "CALLS",
                        "src_id": func_id,
                        "tgt_id": call_tgt_id,
                        "properties": {
                            "line": call["line"]
                        }
                    })

        # 4. File-to-File IMPORTS relationships
        for imp in raw_data["imports"]:
            tgt_file = EntityBuilder._resolve_imported_file(imp["module"], rel_path)
            if tgt_file:
                edges.append({
                    "type": "IMPORTS",
                    "src_id": rel_path,
                    "tgt_id": tgt_file
                })

        return {"nodes": nodes, "edges": edges}

    @staticmethod
    def _resolve_imported_symbol(symbol: str, imports: List[Dict[str, Any]], current_file: str) -> Optional[str]:
        """Tries to resolve an imported class/function to its defining file-qualified ID."""
        for imp in imports:
            # Check if symbol is explicitly in imported names: E.g. from click.core import Context
            if symbol in imp["names"]:
                tgt_file = EntityBuilder._resolve_imported_file(imp["module"], current_file)
                if tgt_file:
                    return f"{tgt_file}::{symbol}"
            # Check if package is imported directly and symbol is sub-property: E.g., import click; click.core.Command
            elif imp["module"].endswith(symbol) or symbol.startswith(imp["module"]):
                tgt_file = EntityBuilder._resolve_imported_file(imp["module"], current_file)
                if tgt_file:
                    return f"{tgt_file}::{symbol.split('.')[-1]}"
        return None

    @staticmethod
    def _resolve_imported_file(module: str, current_file: str) -> Optional[str]:
        """Resolves a Python module import path into a relative file path in the workspace."""
        # Convert absolute click package imports
        # E.g., click.core -> reference/click/src/click/core.py
        if module.startswith("click.") or module == "click":
            # Match click sub-modules
            sub = module[6:] if module.startswith("click.") else ""
            if not sub:
                return "reference/click/src/click/__init__.py"
            # Replace dots with slashes
            sub_path = sub.replace(".", "/")
            # Test direct file
            candidate = f"reference/click/src/click/{sub_path}.py"
            if os.path.exists(candidate) or candidate.endswith(".py"):
                return candidate
            # Test directory module
            candidate_dir = f"reference/click/src/click/{sub_path}/__init__.py"
            if os.path.exists(candidate_dir):
                return candidate_dir

        # Convert relative imports (starting with dots)
        # E.g., from .core import Command inside decorators.py
        elif module.startswith("."):
            depth = len(module) - len(module.lstrip("."))
            sub_mod = module.lstrip(".")
            # Walk up directories
            parts = current_file.split("/")
            base_dir = "/".join(parts[:-depth])
            if sub_mod:
                sub_path = sub_mod.replace(".", "/")
                candidate = f"{base_dir}/{sub_path}.py"
                if os.path.exists(candidate) or candidate.endswith(".py"):
                    return candidate
                candidate_dir = f"{base_dir}/{sub_path}/__init__.py"
                if os.path.exists(candidate_dir):
                    return candidate_dir
            else:
                return f"{base_dir}/__init__.py"

        return None

    @staticmethod
    def _resolve_call_target(
        call: Dict[str, Any],
        rel_path: str,
        current_class: Optional[str],
        local_classes: Dict[str, Any],
        local_functions: Dict[str, Any],
        imports: List[Dict[str, Any]]
    ) -> Optional[str]:
        """Tries to resolve a function call site to its defining fully-qualified ID."""
        name = call["name"]

        # A. Direct local function call
        if call["type"] == "direct" and name in local_functions:
            return f"{rel_path}::{name}"

        # B. Direct local class method call (e.g. self.main())
        elif call["type"] == "attribute" and call["object"] == "self" and current_class:
            # Check if method exists in current class (implied by static walk or assume)
            return f"{rel_path}::{current_class}.{name}"

        # C. Call on Click Context object (e.g. ctx.invoke(), ctx.forward())
        # Custom static resolution rule for Click contexts to build rich links
        elif call["type"] == "attribute" and call["object"] in ["ctx", "self"] and name in ["invoke", "forward", "fail", "exit"]:
            return f"reference/click/src/click/core.py::Context.{name}"

        # D. Direct call on imported function/class symbol
        elif call["type"] == "direct":
            resolved = EntityBuilder._resolve_imported_symbol(name, imports, rel_path)
            if resolved:
                return resolved

        # E. Call on an imported module attribute (e.g. click.echo())
        elif call["type"] == "attribute":
            obj = call["object"]
            resolved_module = EntityBuilder._resolve_imported_symbol(obj, imports, rel_path)
            if resolved_module:
                # E.g., if click was resolved to reference/click/src/click/__init__.py,
                # then click.echo() maps to reference/click/src/click/__init__.py::echo or termui.py::echo
                # For simplicity, resolve directly under that file
                tgt_file = resolved_module.split("::")[0]
                return f"{tgt_file}::{name}"

        return None
