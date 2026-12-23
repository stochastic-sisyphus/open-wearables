"""MCP tools for querying health scores (recovery, strain, sleep, readiness, ...)."""

import logging
from typing import Literal

from fastmcp import FastMCP

from app.services.api_client import client
from app.services.exceptions import NotFoundError, OpenWearablesError

logger = logging.getLogger(__name__)

# Create router for health score tools
health_scores_router = FastMCP(name="Health Score Tools")

_MAX_RECORDS = 1000

ScoreCategory = Literal[
    "sleep",
    "recovery",
    "readiness",
    "activity",
    "previous_day_activity",
    "stress",
    "resilience",
    "body_battery",
    "strain",
]


@health_scores_router.tool
async def get_health_scores(
    user_id: str,
    start_date: str,
    end_date: str,
    category: ScoreCategory | None = None,
) -> dict:
    """
    Get health scores for a user within a date range, such as Whoop recovery and strain.

    Args:
        user_id: UUID of the user. Use get_users to discover available users.
        start_date: Start date in YYYY-MM-DD format.
        end_date: End date in YYYY-MM-DD format.
        category: Only return this kind of score. Omit for all kinds.

    Returns:
        A dictionary containing:
        - user: Information about the user (id, first_name, last_name)
        - period: The date range queried (start, end)
        - records: Scores as stored, each with category, value, qualifier, recorded_at,
          zone_offset, components and provider
        - total: Number of scores matching the query
        - truncated: True when only part of them is returned; narrow the range or category

    Notes for LLMs:
        - Scales differ by provider and category (Whoop recovery is 0-100, Whoop strain 0-21),
          so never compare or average across them.
        - A day can have several scores of one category (e.g. strain for the day and per workout).
    """
    try:
        try:
            user_data = await client.get_user(user_id)
        except NotFoundError as e:
            return {"error": f"User not found: {user_id}", "details": str(e)}

        response = await client.get_health_scores(
            user_id=user_id,
            start_date=start_date,
            end_date=end_date,
            category=category,
            limit=_MAX_RECORDS,
        )

        fields = ("category", "value", "qualifier", "recorded_at", "zone_offset", "components", "provider")
        records = [{field: score.get(field) for field in fields} for score in response.get("data", [])]
        pagination = response.get("pagination") or {}

        return {
            "user": {
                "id": str(user_data.get("id")),
                "first_name": user_data.get("first_name"),
                "last_name": user_data.get("last_name"),
            },
            "period": {"start": start_date, "end": end_date},
            "records": records,
            "total": pagination.get("total_count", len(records)),
            "truncated": bool(pagination.get("has_more")),
        }

    except OpenWearablesError as e:
        logger.error(f"API error in get_health_scores: {e}")
        return {"error": str(e)}
    except Exception as e:
        logger.exception(f"Unexpected error in get_health_scores: {e}")
        return {"error": f"Failed to fetch health scores: {e}"}
