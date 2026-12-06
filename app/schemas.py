"""Typed API contracts and validated routing intent."""

from pydantic import BaseModel, Field, model_validator


class HardConstraints(BaseModel):
    """Conditions that make an edge categorically infeasible."""

    step_free: bool = False
    require_elevator: bool = False
    minimum_width_m: float | None = Field(default=None, ge=0.6, le=3.0)

    @model_validator(mode="after")
    def elevator_implies_step_free(self) -> "HardConstraints":
        if self.require_elevator:
            self.step_free = True
        return self


class SoftPreferences(BaseModel):
    """Stable cost modifiers; they never override hard constraints."""

    prefer_elevator: bool = False
    avoid_narrow: bool = False
    avoid_stairs: bool = False


class ParsedIntent(BaseModel):
    start_code: str
    destination_code: str
    hard_constraints: HardConstraints
    soft_preferences: SoftPreferences
    matched_phrases: list[str]
    assumptions: list[str]


class RouteRequest(BaseModel):
    query: str = Field(min_length=3, max_length=500)


class RouteResponse(BaseModel):
    route_id: int
    graph_version: int
    parsed_intent: ParsedIntent
    nodes: list[dict]
    edges: list[dict]
    total_distance_m: float
    total_cost: float
    verified: bool
    verification: dict
    explanation: list[str]
    limitations: list[str]


class EdgeStateUpdate(BaseModel):
    is_open: bool
    reason: str = Field(min_length=3, max_length=300)
    actor: str = Field(default="local-admin", min_length=2, max_length=120)
