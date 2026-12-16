"""A benchmark scenario with its known right answer, loaded from `bench/scenarios.yaml`."""

from enum import StrEnum

from pydantic import Field

from pagerless.domain.base import DomainModel, LongText, ShortText


class ScenarioId(StrEnum):
    CACHE_DOWN = "cache-down"
    N_PLUS_ONE = "n-plus-one"
    POOL_EXHAUSTION = "pool-exhaustion"
    TTL_CHANGE = "ttl-change"
    SLOW_QUERY = "slow-query"
    TRAFFIC_SPIKE = "traffic-spike"
    NOISY_NEIGHBOUR = "noisy-neighbour"


class ScenarioType(StrEnum):
    INFRA = "infra"
    CODE = "code"
    CONFIG = "config"
    TRAFFIC = "traffic"


class Scenario(DomainModel):
    """Commands are argv lists, run without a shell, against the user's own lab only."""

    id: ScenarioId
    type: ScenarioType
    break_command: tuple[ShortText, ...] = Field(min_length=1)
    heal_command: tuple[ShortText, ...] = Field(min_length=1)
    expected_cause: LongText
    expected_file: ShortText | None = None
    expected_function: ShortText | None = None
