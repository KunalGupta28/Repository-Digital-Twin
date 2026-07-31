from enum import Enum

class NodeLabel(str, Enum):
    FILE = "File"
    CLASS = "Class"
    FUNCTION = "Function"
    COMMIT = "Commit"
    DEVELOPER = "Developer"
    PR = "PR"
    ISSUE = "Issue"
    BUG_PATTERN = "BugPattern"

class RelationshipType(str, Enum):
    DEFINED_IN = "DEFINED_IN"
    IMPORTS = "IMPORTS"
    CALLS = "CALLS"
    INHERITS_FROM = "INHERITS_FROM"
    MODIFIED = "MODIFIED"
    CO_CHANGED_WITH = "CO_CHANGED_WITH"
    PRIMARY_OWNER_OF = "PRIMARY_OWNER_OF"
    BELONGS_TO = "BELONGS_TO"
    CLOSES = "CLOSES"
    AUTHORED_PR = "AUTHORED_PR"
    HAS_BUG_PATTERN = "HAS_BUG_PATTERN"
