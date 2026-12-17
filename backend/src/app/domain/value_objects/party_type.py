from enum import StrEnum


class PartyType(StrEnum):
    ROMANTIC = "romantic"
    FAMILY = "family"
    BUSINESS = "business"

    @property
    def query_hint(self) -> str:
        return _QUERY_HINTS[self]


_QUERY_HINTS: dict[PartyType, str] = {
    PartyType.ROMANTIC: "romantic couple spa relaxation candlelight",
    PartyType.FAMILY: "family friendly kids activities",
    PartyType.BUSINESS: "business traveler convenience late checkout transfer",
}
