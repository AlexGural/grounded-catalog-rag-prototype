from app.domain.exceptions.domain_error import DomainError


class InvalidLLMOutputError(DomainError):
    """Raised on schema-invalid structured extraction output — signal to fall back, not retry."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"LLM structured output failed validation: {reason}")
        self.reason = reason
