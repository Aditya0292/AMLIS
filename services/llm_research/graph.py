from collections.abc import Callable
from importlib import import_module
from typing import TypedDict

from libs.contracts.models import AnalystReport


class GraphState(TypedDict):
    history: tuple[AnalystReport, ...]


def compile_research(
    stages: tuple[tuple[str, Callable[[tuple[AnalystReport, ...]], AnalystReport | None]], ...],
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
