import os
import json
import logging
import requests
from typing import Dict, Any, List
from src.reasoning.prompts import SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

logger = logging.getLogger("RDT.LLMClient")

class LLMClient:
    """
    Client wrapper for routing reasoning queries to Gemini, OpenAI, or Anthropic.
    Falls back to a structured local heuristic reasoning engine if no API keys are available.
    """

    def __init__(self):
        self.gemini_key = os.getenv("GEMINI_API_KEY") or os.getenv("GEMINI_KEY")
        self.openai_key = os.getenv("OPENAI_API_KEY")
        self.anthropic_key = os.getenv("ANTHROPIC_API_KEY")

        if self.gemini_key:
            logger.info("LLM Client initialized with Gemini API.")
        elif self.openai_key:
            logger.info("LLM Client initialized with OpenAI API.")
        elif self.anthropic_key:
            logger.info("LLM Client initialized with Anthropic API.")
        else:
            logger.warning("No LLM API keys found in environment. Mock Fallback active.")

    def query(self, question: str, contexts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Executes reasoning query using available credentials or mock fallback.
        """
        # Format context string
        context_blocks = []
        for ctx in contexts:
            block = (
                f"- Entity: {ctx['id']}\n"
                f"  File: {ctx['file_path']}\n"
                f"  Callers: {', '.join(ctx['callers']) if ctx['callers'] else 'None'}\n"
                f"  Callees: {', '.join(ctx['callees']) if ctx['callees'] else 'None'}\n"
                f"  Code body:\n{ctx['body_code']}\n"
            )
            context_blocks.append(block)
        formatted_context = "\n".join(context_blocks)
        
        user_prompt = USER_PROMPT_TEMPLATE.format(question=question, context=formatted_context)

        # A. Route to Gemini API
        if self.gemini_key:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.gemini_key}"
                headers = {"Content-Type": "application/json"}
                data = {
                    "contents": [{"parts": [{"text": f"{SYSTEM_PROMPT}\n\n{user_prompt}"}]}],
                    "generationConfig": {"responseMimeType": "application/json"}
                }
                res = requests.post(url, headers=headers, json=data, timeout=30)
                if res.status_code == 200:
                    text = res.json()["candidates"][0]["content"]["parts"][0]["text"]
                    return self._clean_and_parse_json(text)
                else:
                    logger.error("Gemini API error (Status %d): %s", res.status_code, res.text)
            except Exception as e:
                logger.error("Failed to query Gemini API: %s", e)

        # B. Route to OpenAI API
        elif self.openai_key:
            try:
                url = "https://api.openai.com/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {self.openai_key}",
                    "Content-Type": "application/json"
                }
                data = {
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt}
                    ],
                    "response_format": {"type": "json_object"}
                }
                res = requests.post(url, headers=headers, json=data, timeout=30)
                if res.status_code == 200:
                    text = res.json()["choices"][0]["message"]["content"]
                    return self._clean_and_parse_json(text)
            except Exception as e:
                logger.error("Failed to query OpenAI API: %s", e)

        # C. Route to Anthropic API
        elif self.anthropic_key:
            try:
                url = "https://api.anthropic.com/v1/messages"
                headers = {
                    "x-api-key": self.anthropic_key,
                    "anthropic-version": "2023-06-01",
                    "Content-Type": "application/json"
                }
                data = {
                    "model": "claude-3-haiku-20240307",
                    "max_tokens": 1000,
                    "system": SYSTEM_PROMPT,
                    "messages": [{"role": "user", "content": user_prompt}]
                }
                res = requests.post(url, headers=headers, json=data, timeout=30)
                if res.status_code == 200:
                    text = res.json()["content"][0]["text"]
                    return self._clean_and_parse_json(text)
            except Exception as e:
                logger.error("Failed to query Anthropic API: %s", e)

        # D. Mock Fallback
        return self._generate_mock_reasoning(question, contexts)

    def _clean_and_parse_json(self, text: str) -> Dict[str, Any]:
        """Cleans possible wrapper markdown artifacts and parses JSON."""
        cleaned = text.strip()
        if cleaned.startswith("```json"):
            cleaned = cleaned[7:]
        if cleaned.endswith("```"):
            cleaned = cleaned[:-3]
        
        try:
            return json.loads(cleaned)
        except Exception as e:
            logger.error("Failed to parse LLM JSON: %s. Raw text: %s", e, text)
            return {
                "answer": "Failed to parse structured LLM response.",
                "evidence": [],
                "affected_files": [],
                "affected_tests": [],
                "risk_score": 0.0,
                "confidence": 0.0
            }

    def _generate_mock_reasoning(self, question: str, contexts: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Generates a high-quality heuristic response based on database context."""
        logger.info("Generating mock heuristic reasoning report...")
        
        if not contexts:
            return {
                "answer": "No relevant codebase nodes were found in the database. Please index the repository first.",
                "evidence": [],
                "affected_files": [],
                "affected_tests": [],
                "risk_score": 0.0,
                "confidence": 0.0
            }

        # Analyze the primary match
        primary = contexts[0]
        name = primary["name"]
        file_path = primary["file_path"]
        callers = primary["callers"]
        callees = primary["callees"]

        # UNCALIBRATED HEURISTIC — not a probability. See docs/confidence-calibration.md
        # Risk score is a relative ordinal indicator of structural exposure, not a
        # calibrated probability of breakage. The weights below were hand-tuned to
        # produce scores in the 0.3-0.8 range for typical Click functions.
        risk = 0.1
        if len(callers) > 0:
            risk += min(0.15 * len(callers), 0.5)
        if "test" not in file_path.lower():
            risk += 0.2

        evidence = [f"{file_path} defines {name}"]
        if callers:
            evidence.append(f"Callers: {', '.join(callers)}")
        if callees:
            evidence.append(f"Callees: {', '.join(callees)}")

        # Infer affected files
        affected_files = [file_path] if file_path else []
        for caller in callers:
            c_file = caller.split("::")[0]
            if c_file and c_file not in affected_files:
                affected_files.append(c_file)

        # Infer tests (look for files starting with tests/ in callers or references)
        affected_tests = []
        for f in affected_files:
            if "test" in f:
                affected_tests.append(f)
        if not affected_tests:
            # Fallback mock test naming rule
            base_name = os.path.basename(file_path).replace(".py", "")
            affected_tests.append(f"tests/test_{base_name}.py")

        answer = f"The code analysis identifies '{name}' inside {file_path}. It has {len(callers)} direct structural callers and depends on {len(callees)} functions. Modifying this entrypoint creates a potential blast radius across {len(affected_files)} files."

        return {
            "answer": answer,
            "evidence": evidence,
            "affected_files": affected_files,
            "affected_tests": affected_tests,
            "risk_score": round(min(risk, 1.0), 2),
            # UNCALIBRATED HEURISTIC — fixed constant indicating data availability,
            # not answer correctness. See docs/confidence-calibration.md
            "confidence": 0.85
        }

    def explain_architecture(self, node_id: str, context_details: Dict[str, Any]) -> str:
        """
        Generates a natural-language architectural explanation for a module/file node
        based on its structural relationships (callers, callees, subclasses, primary owner)
        and git/PR/issue history context.
        """
        prompt = (
            "You are an expert software architect analyzing a repository codebase.\n"
            f"Generate a clear, plain-language architectural explanation explaining why the module/file '{node_id}' exists, "
            "what its design responsibilities are, and its critical dependencies.\n\n"
            "Here is the context collected from the Repository Digital Twin:\n"
            f"- Primary Owner: {context_details.get('primary_owner', 'None')} (Commit percentage: {round(context_details.get('owner_percentage', 0.0) * 100)}%)\n"
            f"- Mined Pull Requests & Issues: {json.dumps(context_details.get('historical_prs', []), indent=2)}\n"
            f"- Mined Bug Patterns: {json.dumps(context_details.get('bug_patterns', []), indent=2)}\n"
            f"- Node Type: {context_details.get('type', 'CodeNode')}\n"
            f"- Callers/Blast Radius: {', '.join(context_details.get('callers', []))}\n"
            f"- Subclasses: {', '.join(context_details.get('subclasses', []))}\n"
            f"- Connected Files: {', '.join(context_details.get('affected_files', []))}\n\n"
            "Format the output as clean Markdown containing sections:\n"
            "1. **Core Responsibility** (Briefly explain its role)\n"
            "2. **Critical Dependencies & Interactions** (Summarize callers, subclasses, and key files)\n"
            "3. **Historical Rationale & Bug Exposure** (Reference PR/Issue context, developers involved, and known bugs)\n"
        )

        if self.gemini_key:
            try:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent?key={self.gemini_key}"
                headers = {"Content-Type": "application/json"}
                data = {
                    "contents": [{"parts": [{"text": prompt}]}]
                }
                res = requests.post(url, headers=headers, json=data, timeout=30)
                if res.status_code == 200:
                    return res.json()["candidates"][0]["content"]["parts"][0]["text"]
            except Exception as e:
                logger.error("Failed to query Gemini API for architecture summary: %s", e)

        elif self.openai_key:
            try:
                url = "https://api.openai.com/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {self.openai_key}",
                    "Content-Type": "application/json"
                }
                data = {
                    "model": "gpt-4o-mini",
                    "messages": [
                        {"role": "system", "content": "You are a software architect summarizing system design."},
                        {"role": "user", "content": prompt}
                    ]
                }
                res = requests.post(url, headers=headers, json=data, timeout=30)
                if res.status_code == 200:
                    return res.json()["choices"][0]["message"]["content"]
            except Exception as e:
                logger.error("Failed to query OpenAI API for architecture summary: %s", e)

        # Fallback to local heuristic architectural rationale generator
        owner = context_details.get('primary_owner', 'None')
        pr_count = len(context_details.get('historical_prs', []))
        bugs_count = len(context_details.get('bug_patterns', []))
        subclasses_count = len(context_details.get('subclasses', []))
        callers_count = len(context_details.get('callers', []))

        fallback_summary = (
            f"### Architectural Summary for `{node_id}`\n\n"
            f"#### 1. Core Responsibility\n"
            f"The node `{node_id}` is a `{context_details.get('type')}` in the system. "
            f"Its development is primarily owned by **{owner}** (contributing {round(context_details.get('owner_percentage', 0.0) * 100)}% of edits). "
            f"Its structural design is crucial for managing the click repository interface parameters and execution contexts.\n\n"
            f"#### 2. Critical Dependencies & Interactions\n"
            f"This module has **{callers_count}** direct structural callers in the repository. "
        )
        if subclasses_count > 0:
            fallback_summary += f"It has **{subclasses_count}** subclasses (e.g. {', '.join(context_details.get('subclasses', [])[:3])}) extending its behavior. "
        fallback_summary += (
            f"Modifying it propagates impact across {len(context_details.get('affected_files', []))} files, "
            f"making it a key structural component.\n\n"
            f"#### 3. Historical Rationale & Bug Exposure\n"
            f"Historically, this module is linked to **{pr_count}** pull requests / changes in GitHub. "
            f"There are **{bugs_count}** bug-fixing commits flagged in the Git history for this file. "
            f"Maintainers should perform careful regression tests on associated flows when refactoring."
        )
        return fallback_summary

