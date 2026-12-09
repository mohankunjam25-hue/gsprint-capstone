from app.models.streak import PodStreak, PodStreakEvaluation
from datetime import date, datetime, timezone

import pytest

from app.services.streak_service import StreakService


def test_successful_week_increases_streak():
    result = StreakService.calculate_streak(5, 4, 2, 5)

    assert result["successful"] is True
    assert result["current_streak"] == 3
    assert result["best_streak"] == 5


def test_failed_week_resets_current_streak():
    result = StreakService.calculate_streak(5, 3, 2, 5)

    assert result["successful"] is False
    assert result["current_streak"] == 0
    assert result["best_streak"] == 5


def test_less_than_three_members_fails():
    result = StreakService.calculate_streak(2, 2, 4, 5)

    assert result["successful"] is False
    assert result["current_streak"] == 0


def test_new_best_streak_is_updated():
    result = StreakService.calculate_streak(5, 4, 5, 5)

    assert result["current_streak"] == 6
    assert result["best_streak"] == 6


def test_zero_members_fails():
    result = StreakService.calculate_streak(0, 0, 3, 5)

    assert result["successful"] is False
    assert result["current_streak"] == 0


def test_invalid_member_count_raises_error():
    with pytest.raises(ValueError):
        StreakService.calculate_streak(5, 6, 2, 5)


def test_week_start_uses_ist():
    timestamp = datetime(
        2026, 12, 6, 20, 0,
        tzinfo=timezone.utc,
    )

    assert StreakService.get_week_start(timestamp) == date(2026, 12, 7)


def test_week_bounds_are_correct():
    start, end = StreakService.get_week_bounds_utc(date(2026, 12, 7))

    assert start == datetime(
        2026, 12, 6, 18, 30,
        tzinfo=timezone.utc,
    )

    assert end == datetime(
        2026, 12, 13, 18, 30,
        tzinfo=timezone.utc,
    )


def test_week_start_rejects_timezone_naive_datetime():
    timestamp = datetime(2026, 12, 7, 10, 0)

    with pytest.raises(ValueError):
        StreakService.get_week_start(timestamp)


def test_week_bounds_reject_non_monday():
    with pytest.raises(ValueError):
        StreakService.get_week_bounds_utc(date(2026, 12, 8))


def test_exactly_80_percent_pledge_successful():
    result = StreakService.calculate_streak(10, 8, 2, 5)

    assert result["successful"] is True
    assert result["current_streak"] == 3


def test_below_80_percent_pledge_fails():
    result = StreakService.calculate_streak(10, 7, 2, 5)

    assert result["successful"] is False
    assert result["current_streak"] == 0


def test_best_streak_is_preserved_after_failure():
    result = StreakService.calculate_streak(5, 2, 3, 8)

    assert result["current_streak"] == 0
    assert result["best_streak"] == 8


def test_negative_active_members_rejected():
    with pytest.raises(ValueError):
        StreakService.calculate_streak(-1, 0, 0, 0)


def test_negative_pledge_members_rejected():
    with pytest.raises(ValueError):
        StreakService.calculate_streak(5, -1, 0, 0)


def test_negative_streak_values_rejected():
    with pytest.raises(ValueError):
        StreakService.calculate_streak(5, 4, -1, 0)


def test_pod_streak_table_name():
    assert PodStreak.__tablename__ == "pod_streaks"


def test_pod_streak_evaluation_table_name():
    assert PodStreakEvaluation.__tablename__ == "pod_streak_evaluations"


def test_streak_evaluation_has_unique_pod_week_constraint():
    constraints = PodStreakEvaluation.__table__.constraints

    unique_constraints = [
        constraint
        for constraint in constraints
        if constraint.name == "uq_pod_streak_evaluation_week"
    ]

    assert len(unique_constraints) == 1

    columns = {
        column.name
        for column in unique_constraints[0].columns
    }

    assert columns == {"pod_id", "week_start"}


def test_streak_models_have_pod_foreign_keys():
    pod_streak_fk = next(
        iter(PodStreak.__table__.c.pod_id.foreign_keys)
    )

    evaluation_fk = next(
        iter(PodStreakEvaluation.__table__.c.pod_id.foreign_keys)
    )

    assert pod_streak_fk.target_fullname == "pods.id"
    assert evaluation_fk.target_fullname == "pods.id"
