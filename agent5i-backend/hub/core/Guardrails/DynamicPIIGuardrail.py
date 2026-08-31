import re
import hashlib
from typing import Any, List, Dict


class DynamicPIIGuardrail:
    """
    Dynamic PII Guardrail Engine
    Accepts policies from UI and applies them at runtime.
    """

    ALLOWED_STRATEGIES = {"redact", "mask", "reject", "hash"}
    ALLOWED_CONTEXTS = {"input", "output", "tool_result"}

    def __init__(self, policies: List[Dict]):
        """
        policies format:
        [
            {
                "type": "employee_id",
                "pattern_example": "EMP12345",
                "strategy": "mask",
                "apply_to": ["input", "output"],
                "strict": True,
                "case_sensitive": True
            }
        ]
        """
        self.policies = self._validate_and_compile(policies)

    # ---------------------------------------------------
    # Validation + Compilation
    # ---------------------------------------------------

    def _validate_and_compile(self, policies: List[Dict]) -> List[Dict]:
        compiled_policies = []

        for policy in policies:
            pii_type = policy.get("type")
            example = policy.get("pattern_example")
            strategy = policy.get("strategy")
            apply_to = policy.get("apply_to", [])

            strict = policy.get("strict", True)
            case_sensitive = policy.get("case_sensitive", True)

            if not pii_type or not example:
                raise ValueError("Policy must contain 'type' and 'pattern_example'")

            if strategy not in self.ALLOWED_STRATEGIES:
                raise ValueError(f"Invalid strategy: {strategy}")

            for ctx in apply_to:
                if ctx not in self.ALLOWED_CONTEXTS:
                    raise ValueError(f"Invalid context: {ctx}")

            # Generate regex pattern
            pattern = self.generate_pattern_from_example(
                example,
                strict=strict
            )

            # Compile safely
            try:
                flags = 0 if case_sensitive else re.IGNORECASE
                compiled_pattern = re.compile(pattern, flags)
            except re.error as e:
                raise ValueError(f"Invalid regex pattern for {pii_type}: {e}")

            compiled_policies.append({
                "type": pii_type,
                "compiled_pattern": compiled_pattern,
                "strategy": strategy,
                "apply_to": apply_to
            })

        return compiled_policies

    # ---------------------------------------------------
    # Public API
    # ---------------------------------------------------

    def process(self, data: Any, context: str) -> Any:
        """
        context must be one of:
        "input", "output", "tool_result"
        """
        if context not in self.ALLOWED_CONTEXTS:
            raise ValueError(f"Invalid processing context: {context}")

        return self._process_recursive(data, context)

    # ---------------------------------------------------
    # Internal Recursive Processing
    # ---------------------------------------------------

    def _process_recursive(self, data: Any, context: str) -> Any:

        if isinstance(data, str):
            return self._apply_policies(data, context)

        if isinstance(data, list):
            return [self._process_recursive(i, context) for i in data]

        if isinstance(data, dict):
            return {
                k: self._process_recursive(v, context)
                for k, v in data.items()
            }

        return data

    # ---------------------------------------------------
    # Apply Strategies
    # ---------------------------------------------------

    def _apply_policies(self, text: str, context: str) -> str:

        for policy in self.policies:

            if context not in policy["apply_to"]:
                continue

            pattern = policy["compiled_pattern"]
            strategy = policy["strategy"]
            pii_type = policy["type"]

            if strategy == "redact":
                replacement = f"[REDACTED_{pii_type.upper()}]"
                text = pattern.sub(replacement, text)

            elif strategy == "mask":
                text = pattern.sub(
                    lambda m: m.group(0)[:2] + "*" * (len(m.group(0)) - 2),
                    text
                )

            elif strategy == "reject":
                if pattern.search(text):
                    raise ValueError(
                        f"{pii_type} detected in {context}. Blocked by guardrail."
                    )

            elif strategy == "hash":
                text = pattern.sub(
                    lambda m: hashlib.sha256(
                        m.group(0).encode()
                    ).hexdigest(),
                    text
                )

        return text

    # ---------------------------------------------------
    # Advanced Pattern Generator
    # ---------------------------------------------------

    def generate_pattern_from_example(
        self,
        example: str,
        strict: bool = True,
    ) -> str:
        """
        Generate intelligent regex pattern from example.

        strict=True  → exact length blocks
        strict=False → flexible blocks (+)

        Detects:
        - uppercase blocks
        - lowercase blocks
        - digit blocks
        - separators
        """

        pattern = ""
        i = 0

        while i < len(example):

            # UPPERCASE BLOCK
            if example[i].isupper():
                start = i
                while i < len(example) and example[i].isupper():
                    i += 1
                length = i - start

                if strict:
                    pattern += rf"[A-Z]{{{length}}}"
                else:
                    pattern += r"[A-Z]+"

            # LOWERCASE BLOCK
            elif example[i].islower():
                start = i
                while i < len(example) and example[i].islower():
                    i += 1
                length = i - start

                if strict:
                    pattern += rf"[a-z]{{{length}}}"
                else:
                    pattern += r"[a-z]+"

            # DIGIT BLOCK
            elif example[i].isdigit():
                start = i
                while i < len(example) and example[i].isdigit():
                    i += 1
                length = i - start

                if strict:
                    pattern += rf"\d{{{length}}}"
                else:
                    pattern += r"\d+"

            # SPECIAL CHARACTER
            else:
                pattern += re.escape(example[i])
                i += 1

        # Add word boundaries for safety
        return rf"\b{pattern}\b"
