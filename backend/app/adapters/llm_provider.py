from typing import Any, Protocol


class LLMProvider(Protocol):
    model_name: str

    def next_step(self, context: dict[str, Any]) -> dict[str, Any]:
        """Return either:
        - {"action": "tool_call", "tool_name": str, "tool_input": dict}
        - {"action": "final", "findings": dict}
        """
        ...
