from asgiref.sync import sync_to_async

from agents.models import ModelCost


_MODEL_COSTS: dict[str, tuple[float, float]] | None = None


def _get_model_costs() -> dict[str, tuple[float, float]]:
    global _MODEL_COSTS
    if _MODEL_COSTS is None:
        _MODEL_COSTS = {
            row.model_name: (float(row.input_cost_per_1k), float(row.output_cost_per_1k))
            for row in ModelCost.objects.all()
        }
    return _MODEL_COSTS


def _apply_model_rates(
    costs: dict[str, tuple[float, float]],
    model_name: str,
    input_tokens: int,
    output_tokens: int,
) -> float:
    if model_name not in costs:
        return 0.0
    input_rate, output_rate = costs[model_name]
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000


def compute_cost(model_name: str, input_tokens: int, output_tokens: int) -> float:
    costs = _get_model_costs()
    return _apply_model_rates(costs, model_name, input_tokens, output_tokens)


_get_model_costs_async = sync_to_async(_get_model_costs)


async def compute_cost_async(
    model_name: str, input_tokens: int, output_tokens: int,
) -> float:
    """Same as compute_cost but safe to await from async code (ORM runs in a worker thread)."""
    costs = await _get_model_costs_async()
    return _apply_model_rates(costs, model_name, input_tokens, output_tokens)


def reload_model_costs():
    """Call this if you update prices in the DB without restarting."""
    global _MODEL_COSTS
    _MODEL_COSTS = None