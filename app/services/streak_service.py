
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


class StreakService:

    @staticmethod
    def calculate_streak(
        active_member_count: int,
        met_pledge_member_count: int,
        current_streak: int,
        best_streak: int,
    ) -> dict:

        if active_member_count < 0:
            raise ValueError("Active member count cannot be negative.")

        if met_pledge_member_count < 0:
            raise ValueError("Members meeting pledge cannot be negative.")

        if met_pledge_member_count > active_member_count:
            raise ValueError(
                "Members meeting pledge cannot exceed active members."
            )

        if current_streak < 0 or best_streak < 0:
            raise ValueError("Streak values cannot be negative.")

        successful = (
            active_member_count >= 3
            and met_pledge_member_count * 100
            >= active_member_count * 80
        )

        if successful:
            new_current_streak = current_streak + 1
        else:
            new_current_streak = 0

        new_best_streak = max(best_streak, new_current_streak)

        return {
            "successful": successful,
            "active_member_count": active_member_count,
            "met_pledge_member_count": met_pledge_member_count,
            "current_streak": new_current_streak,
            "best_streak": new_best_streak,
        }

    @staticmethod
    def get_week_start(timestamp: datetime) -> date:
        """Return the Monday date of the timestamp's IST week."""

        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            raise ValueError("Timestamp must include timezone information.")

        ist = ZoneInfo("Asia/Kolkata")
        local_time = timestamp.astimezone(ist)

        return local_time.date() - timedelta(
            days=local_time.weekday()
        )

    @staticmethod
    def get_week_bounds_utc(week_start: date) -> tuple:
        """Return Monday-to-next-Monday boundaries in UTC."""

        if week_start.weekday() != 0:
            raise ValueError("Week start must be a Monday.")

        ist = ZoneInfo("Asia/Kolkata")

        start_ist = datetime.combine(
            week_start,
            time.min,
            tzinfo=ist,
        )

        end_ist = start_ist + timedelta(days=7)

        return (
            start_ist.astimezone(timezone.utc),
            end_ist.astimezone(timezone.utc),
        )
