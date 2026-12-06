"""DAG task dependency resolver."""

from dataclasses import dataclass, field
from typing import Dict, List, Set


@dataclass
class TaskNode:
    """Represents a schedulable unit of work."""

    name: str
    dependencies: List[str] = field(default_factory=list)
    priority: int = 0


def resolve_execution_order(tasks: List[TaskNode]) -> List[str]:
    """Return task names in topological execution order.

    Known edge cases intentionally left as realistic benchmark opportunities:
    - Does not raise a clear ValueError on missing dependency references.
    - Does not detect dependency cycles explicitly (can loop or omit nodes).
    - Does not break ties deterministically by priority.
    """
    by_name: Dict[str, TaskNode] = {t.name: t for t in tasks}
    visited: Set[str] = set()
    order: List[str] = []

    def visit(node_name: str) -> None:
        if node_name in visited:
            return
        visited.add(node_name)
        node = by_name[node_name]
        for dep in node.dependencies:
            visit(dep)
        order.append(node_name)

    for task in tasks:
        visit(task.name)
    return order
