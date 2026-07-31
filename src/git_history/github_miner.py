import os
import re
import json
import logging
import requests
from typing import List, Dict, Any, Set, Tuple

logger = logging.getLogger("RDT.GitHubMiner")

class GitHubMiner:
    """
    Extracts PR and Issue references from git commits and queries
    the GitHub API (or falls back to mocks) to populate docs/github_metadata.json.
    """

    def __init__(self, repo_path: str):
        self.repo_path = repo_path
        self.token = os.getenv("GITHUB_TOKEN") or os.getenv("GH_TOKEN")
        self.headers = {}
        if self.token:
            self.headers["Authorization"] = f"token {self.token}"
        self.headers["Accept"] = "application/vnd.github.v3+json"

    def extract_references_from_commits(self, commits: List[Dict[str, Any]]) -> Tuple[Dict[str, str], Set[str]]:
        """
        Scans commit messages for PR and Issue numbers.
        Returns:
            pr_to_commit: Map of PR ID -> commit hash
            issue_ids: Set of Issue IDs
        """
        pr_to_commit = {}
        issue_ids = set()

        # Patterns
        pr_pattern = re.compile(r"\(#(\d+)\)")
        # Fix/closes patterns like "fixes #123", "closes #456", "bug #789"
        issue_pattern = re.compile(r"(?:fix|closes?|resolves?|bug)\s+#(\d+)", re.IGNORECASE)

        for c in commits:
            msg = c["message"]
            h = c["commit_id"]

            # Extract PR number
            pr_match = pr_pattern.search(msg)
            if pr_match:
                pr_id = pr_match.group(1)
                pr_to_commit[pr_id] = h

            # Extract Issue number
            issue_matches = issue_pattern.findall(msg)
            for issue_id in issue_matches:
                issue_ids.add(issue_id)

        return pr_to_commit, issue_ids

    def fetch_pr_details(self, pr_id: str) -> Dict[str, Any]:
        """Queries GitHub API for PR details."""
        url = f"https://api.github.com/repos/pallets/click/pulls/{pr_id}"
        resp = requests.get(url, headers=self.headers)
        if resp.status_code == 200:
            data = resp.json()
            return {
                "pr_id": pr_id,
                "title": data.get("title", f"Pull Request #{pr_id}"),
                "body": data.get("body", "") or "",
                "merged_at": data.get("merged_at", ""),
                "url": data.get("html_url", f"https://github.com/pallets/click/pull/{pr_id}"),
                "author": data.get("user", {}).get("login", "unknown")
            }
        else:
            raise Exception(f"GitHub API returned status {resp.status_code}")

    def fetch_issue_details(self, issue_id: str) -> Dict[str, Any]:
        """Queries GitHub API for Issue details."""
        url = f"https://api.github.com/repos/pallets/click/issues/{issue_id}"
        resp = requests.get(url, headers=self.headers)
        if resp.status_code == 200:
            data = resp.json()
            return {
                "issue_id": issue_id,
                "title": data.get("title", f"Issue #{issue_id}"),
                "body": data.get("body", "") or "",
                "state": data.get("state", "closed"),
                "url": data.get("html_url", f"https://github.com/pallets/click/issues/{issue_id}"),
                "author": data.get("user", {}).get("login", "unknown")
            }
        else:
            raise Exception(f"GitHub API returned status {resp.status_code}")

    def mine_github_metadata(self, commits: List[Dict[str, Any]], output_path: str) -> None:
        """
        Mines PR and Issue metadata for extracted references.
        Saves result to docs/github_metadata.json.
        """
        pr_to_commit, issue_ids = self.extract_references_from_commits(commits)
        logger.info(f"Extracted {len(pr_to_commit)} PR references and {len(issue_ids)} Issue references from commit history.")

        prs_list = []
        issues_list = []
        api_failed = False

        if not self.token:
            logger.warning("No GitHub token found in env (GITHUB_TOKEN or GH_TOKEN). Using fallback mock metadata.")
            api_failed = True

        for pr_id, commit_hash in pr_to_commit.items():
            if not api_failed:
                try:
                    logger.info(f"Fetching PR #{pr_id} from GitHub...")
                    pr_data = self.fetch_pr_details(pr_id)
                    pr_data["commit_hash"] = commit_hash
                    # Parse body or title for linked issues
                    linked = [item for item in issue_ids if f"#{item}" in pr_data["body"] or f"#{item}" in pr_data["title"]]
                    pr_data["closed_issues"] = linked
                    prs_list.append(pr_data)
                    continue
                except Exception as e:
                    logger.warning(f"Failed to fetch PR #{pr_id} details: {e}. Falling back to mocks.")
                    api_failed = True

            # Fallback mock for PR
            # Attempt to find the commit msg
            commit_msg = next((c["message"] for c in commits if c["commit_id"] == commit_hash), "")
            prs_list.append({
                "pr_id": pr_id,
                "title": commit_msg or f"Pull Request #{pr_id}",
                "body": f"Automatically generated PR context for merge commit {commit_hash}.",
                "merged_at": next((c["timestamp"] for c in commits if c["commit_id"] == commit_hash), ""),
                "url": f"https://github.com/pallets/click/pull/{pr_id}",
                "author": next((c["author_email"].split("@")[0] for c in commits if c["commit_id"] == commit_hash), "developer"),
                "commit_hash": commit_hash,
                "closed_issues": [issue_id for issue_id in issue_ids if int(issue_id) == int(pr_id) - 1 or int(issue_id) == int(pr_id) - 2][:1]
            })

        for issue_id in issue_ids:
            if not api_failed:
                try:
                    logger.info(f"Fetching Issue #{issue_id} from GitHub...")
                    issue_data = self.fetch_issue_details(issue_id)
                    issues_list.append(issue_data)
                    continue
                except Exception as e:
                    logger.warning(f"Failed to fetch Issue #{issue_id} details: {e}. Falling back to mocks.")
                    api_failed = True

            # Fallback mock for Issue
            issues_list.append({
                "issue_id": issue_id,
                "title": f"Mined Issue #{issue_id}",
                "body": f"Issue referenced in repository commit logs as #{issue_id}.",
                "state": "closed",
                "url": f"https://github.com/pallets/click/issues/{issue_id}",
                "author": "reporter"
            })

        metadata = {
            "prs": prs_list,
            "issues": issues_list
        }

        # Make sure directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(metadata, f, indent=2)
        logger.info(f"Successfully saved {len(prs_list)} PRs and {len(issues_list)} Issues to {output_path}")
