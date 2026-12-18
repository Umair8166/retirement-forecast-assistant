import os


class AnthropicClient:
    def __init__(self, model: str | None = None):
        import anthropic  # imported lazily so tests run without a key

        self._client = anthropic.Anthropic(timeout=20.0)  # reads ANTHROPIC_API_KEY
        self._model = model or os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")

    def complete(self, system: str, user: str) -> str:
        msg = self._client.messages.create(
            model=self._model,
            max_tokens=500,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
        return "".join(b.text for b in msg.content if b.type == "text")


class DisabledClient:
    """Used when no API key is set: forces the deterministic fallback."""

    def complete(self, system: str, user: str) -> str:
        raise RuntimeError("ANTHROPIC_API_KEY is not set")
