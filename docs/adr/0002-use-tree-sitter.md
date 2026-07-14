# ADR-0002: Use Tree-sitter for AST Extraction

## Status
Approved

## Context
To build a structural knowledge graph of a repository, we must parse source code into an Abstract Syntax Tree (AST) to identify declarations (classes, functions), imports, and call sites. 

We considered two primary options:
1. **Python's Native `ast` Module:**
   * *Pros:* Part of the standard library, zero setup, extremely fast for Python.
   * *Cons:* Strictly limited to Python; adding support for other languages in the future would require rewriting the parser layer from scratch. Failures on single files abort execution unless handled manually.
2. **Tree-sitter (`py-tree-sitter`):**
   * *Pros:* Multi-language support (uses pluggable language grammars), incremental parsing, highly fault-tolerant (can parse files with minor syntax errors), supports standardized S-expression pattern queries (`.scm` query files).
   * *Cons:* Requires compiling or downloading language grammars (`.so`/`.dll` binary files or using prebuilt python bindings), slightly steeper learning curve for query files.

## Decision
We will use **Tree-sitter** (`py-tree-sitter` Python bindings) for AST extraction. We will define extraction targets using declarative Tree-sitter query files (`.scm`).

## Consequences

### Positive (Pros)
* **Extensibility:** The parser can easily ingest languages other than Python in future phases by simply dropping in a new `.scm` query and grammar.
* **Resiliency:** Handles syntax-error-ridden code gracefully, allowing indexing to proceed even if developer branches have partial compilation errors.
* **Clean Code:** Declarative Tree-sitter queries separate syntax pattern-matching from procedural node visitor loops, resulting in a cleaner parser module.

### Negative (Cons)
* **Complex Build Pipeline:** Setup requires downloading or building tree-sitter grammars for the host OS.
* **Additional Dependency:** Adds binary-compiled dependencies to the project, requiring compilation tools in the development container.
