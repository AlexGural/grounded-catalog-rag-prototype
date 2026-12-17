from app.domain.exceptions.invalid_llm_output_error import InvalidLLMOutputError


class LLMUnavailableError(InvalidLLMOutputError):
    """The provider call itself failed (auth, network, rate limit) — no output to judge.

    A subclass so the use-cases' single fallback path still catches it; separate so a
    caller that measures output quality (the eval harness) can tell an outage from a
    bad answer instead of scoring a 401 as the model's mistake.
    """
