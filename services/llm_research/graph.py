"""Compile the ordered research roles for AMLIS paper decisions.

The graph accumulates typed reports within one decision. The application
supplies evidence, chooses the provider and handles the paper outcome.
The packaged replay uses synthetic evidence and local transport. Earlier
free hosted smoke runs exercised provider calls outside this graph.

For the current handler checkpoints, debate handoffs and follow-up work,
see services/llm_research/README.md and ANTIGRAVITY_HANDOFF.md.
"""

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from importlib import import_module
from typing import TypedDict

from libs.contracts.models import AnalystReport


class GraphState(TypedDict):
    history: tuple[AnalystReport, ...]


StageFn = Callable[[tuple[AnalystReport, ...]], AnalystReport | None]


def compile_research(
    stages: tuple[tuple[str, StageFn], ...],
) -> Callable[[GraphState], GraphState]:
    langgraph = import_module("langgraph.graph")
    graph = langgraph.StateGraph(GraphState)
    previous = langgraph.START
    if not stages or len(stages) > 16:
        raise ValueError("Expected one to sixteen graph stages")

    def node(
        stage: Callable[[tuple[AnalystReport, ...]], AnalystReport | None],
    ) -> Callable[[GraphState], GraphState]:
        def run(state: GraphState) -> GraphState:
            report = stage(state["history"])
            return {"history": state["history"] + ((report,) if report is not None else ())}

        return run

    for name, stage in stages:
        graph.add_node(name, node(stage))
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, langgraph.END)
    compiled = graph.compile()

    def invoke(state: GraphState) -> GraphState:
        with import_module("langsmith").tracing_context(enabled=False):
            result = compiled.invoke(state, {"callbacks": [], "recursion_limit": len(stages) + 2})
        return {"history": tuple(result["history"])}

    return invoke


def compile_research_batched(
    batches: tuple[tuple[tuple[str, StageFn], ...], ...],
    *,
    max_workers: int = 4,
) -> Callable[[GraphState], GraphState]:
    """Run independent stage batches with bounded parallelism and stable output ordering."""
    if not batches or sum(len(batch) for batch in batches) > 16 or not 1 <= max_workers <= 8:
        raise ValueError("Expected non-empty batches up to 16 stages and max_workers in [1, 8]")
    if any(not batch for batch in batches):
        raise ValueError("Each batch must contain at least one stage")

    langgraph = import_module("langgraph.graph")
    graph = langgraph.StateGraph(GraphState)
    previous = langgraph.START

    def make_batch_node(
        batch: tuple[tuple[str, StageFn], ...],
    ) -> Callable[[GraphState], GraphState]:
        def run(state: GraphState) -> GraphState:
            history = state["history"]
            if len(batch) == 1 or max_workers == 1:
                results = [stage(history) for _, stage in batch]
            else:
                workers = min(max_workers, len(batch))
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    futures = [pool.submit(stage, history) for _, stage in batch]
                    results = [future.result() for future in futures]
            produced = tuple(report for report in results if report is not None)
            return {"history": history + produced}

        return run

    for index, batch in enumerate(batches):
        name = batch[0][0] if len(batch) == 1 else f"batch_{index}"
        graph.add_node(name, make_batch_node(batch))
        graph.add_edge(previous, name)
        previous = name
    graph.add_edge(previous, langgraph.END)
    compiled = graph.compile()

    def invoke(state: GraphState) -> GraphState:
        with import_module("langsmith").tracing_context(enabled=False):
            result = compiled.invoke(state, {"callbacks": [], "recursion_limit": len(batches) + 2})
        return {"history": tuple(result["history"])}

    return invoke
