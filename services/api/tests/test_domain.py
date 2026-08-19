import pytest

from insightpilot.domain import InvalidTransition, TaskStatus, ensure_transition


@pytest.mark.parametrize(
    ("current", "target"),
    [
        (TaskStatus.CREATED, TaskStatus.PLANNING),
        (TaskStatus.PLANNING, TaskStatus.AWAITING_APPROVAL),
        (TaskStatus.AWAITING_APPROVAL, TaskStatus.RUNNING),
        (TaskStatus.RUNNING, TaskStatus.SYNTHESIZING),
        (TaskStatus.SYNTHESIZING, TaskStatus.COMPLETED),
        (TaskStatus.RUNNING, TaskStatus.CANCELLED),
    ],
)
def test_allows_expected_transitions(current, target):
    ensure_transition(current, target)


def test_rejects_terminal_state_transition():
    with pytest.raises(InvalidTransition):
        ensure_transition(TaskStatus.COMPLETED, TaskStatus.RUNNING)
