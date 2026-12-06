"""Baseline tests for TaskFlow Engine."""

from taskflow.retry import RetryPolicy, compute_backoff_delay
from taskflow.scheduler import TaskNode, resolve_execution_order


def test_basic_order():
    tasks = [
        TaskNode(name="deploy", dependencies=["build"]),
        TaskNode(name="build", dependencies=["lint"]),
        TaskNode(name="lint", dependencies=[]),
    ]
    assert resolve_execution_order(tasks) == ["lint", "build", "deploy"]


def test_retry_cap():
    policy = RetryPolicy(base_delay=1.0, max_delay=5.0, multiplier=2.0)
    assert compute_backoff_delay(10, policy) == 5.0
