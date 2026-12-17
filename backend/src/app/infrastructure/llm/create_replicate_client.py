import replicate

from app.infrastructure.llm.replicate_client_protocol import ReplicateClientProtocol


def create_replicate_client(api_token: str) -> ReplicateClientProtocol:
    return replicate.Client(api_token=api_token)  # type: ignore[attr-defined]
