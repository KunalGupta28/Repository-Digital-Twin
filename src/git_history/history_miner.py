import os
from typing import List, Dict, Any, Tuple
from collections import defaultdict
from pydriller import Repository

class HistoryMiner:
    """
    Mines a git repository using PyDriller to extract commit details,
    authors, and calculate file co-change weightings.
    """

    def __init__(self, repo_path: str):
        self.repo_path = os.path.abspath(repo_path)

    def mine_history(self, max_commits: int = 200) -> Dict[str, Any]:
        """
        Walks recent commits and returns mined metadata:
        - commits list
        - developers list
        - modifications list
        - co_changes list
        """
        commits_data: List[Dict[str, Any]] = []
        developers_map: Dict[str, str] = {}  # email -> name
        modifications: List[Dict[str, Any]] = []
        
        # Track co-occurrence counts to build co-change weightings
        # Key: tuple of sorted file paths, Value: count
        co_occurrences = defaultdict(int)

        # Build repository miner (traverse recent commits first)
        repo = Repository(self.repo_path, order="reverse")
        
        commit_count = 0
        for commit in repo.traverse_commits():
            commit_count += 1
            if commit_count > max_commits:
                break

            author_email = commit.author.email
            author_name = commit.author.name
            if author_email:
                developers_map[author_email] = author_name

            commit_id = commit.hash[:8]
            timestamp_str = commit.author_date.isoformat()

            commits_data.append({
                "commit_id": commit_id,
                "author_email": author_email,
                "timestamp": timestamp_str,
                "message": commit.msg.split("\n")[0]  # First line only
            })

            # Track modified files in click source directory
            modified_source_files = []
            for file in commit.modified_files:
                # We normalize path to relative layout
                # E.g., src/click/core.py
                rel_path = file.new_path if file.new_path else file.old_path
                if rel_path:
                    rel_path = rel_path.replace("\\", "/")
                if rel_path and (rel_path.startswith("src/click/") or rel_path.startswith("tests/")):
                    # Map to the format used in parsing
                    normalized_path = f"reference/click/{rel_path}"
                    modified_source_files.append(normalized_path)

                    if author_email:
                        modifications.append({
                            "email": author_email,
                            "file_path": normalized_path,
                            "timestamp": timestamp_str,
                            "commit_id": commit_id
                        })

            # Calculate pairwise co-occurrences in this commit
            n = len(modified_source_files)
            for i in range(n):
                for j in range(i + 1, n):
                    file_a = modified_source_files[i]
                    file_b = modified_source_files[j]
                    pair = tuple(sorted([file_a, file_b]))
                    co_occurrences[pair] += 1

        # Format developers
        developers = [
            {"email": email, "name": name}
            for email, name in developers_map.items()
        ]

        # Format co-change relationships
        co_changes = [
            {"file_a": pair[0], "file_b": pair[1], "weight": count}
            for pair, count in co_occurrences.items()
        ]

        return {
            "commits": commits_data,
            "developers": developers,
            "modifications": modifications,
            "co_changes": co_changes
        }
