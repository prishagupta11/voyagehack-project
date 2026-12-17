import json
from types import SimpleNamespace
from typing import Any


class DemoGeminiClient:
    """Recorded offline Gemini fallback used when DEMO_MODE=1 or Gemini is unavailable."""

    def __init__(self) -> None:
        self.models = self

    def generate_content(self, **kwargs: object) -> SimpleNamespace:
        contents: list[dict[str, Any]] = list(kwargs.get("contents") or [])  # type: ignore[arg-type]
        last = contents[-1] if contents else {}
        parts = last.get("parts") or []
        has_tool_response = any(
            getattr(p, "function_response", None) is not None for p in parts
        )
        if has_tool_response:
            fn_resp = next(
                getattr(p, "function_response", None)
                for p in parts
                if getattr(p, "function_response", None) is not None
            )
            name = getattr(fn_resp, "name", "")
            if name == "build_itinerary":
                return SimpleNamespace(
                    function_calls=[],
                    text=(
                        "I built a route-aware Goa itinerary from offline fixtures "
                        "(data is simulated). Let me know if you want to book or adjust any day."
                    ),
                )
            if name in ("book_trip", "propose_rebooking", "propose_cancellation", "propose_modification"):
                return SimpleNamespace(
                    function_calls=[],
                    text="I prepared a proposal for you—please review and approve or reject it in the card above.",
                )
            return SimpleNamespace(
                function_calls=[],
                text="Here are the results from our offline demo catalog (simulated data).",
            )

        user_text = ""
        for p in parts:
            if isinstance(p, dict) and "text" in p:
                user_text += str(p["text"]).lower()

        if "disruption" in user_text or "cancelled" in user_text:
            return SimpleNamespace(
                function_calls=[],
                text=(
                    "Your flight disruption was logged. Please open the Bookings tab or ask to "
                    "rebook your flight so I can propose ranked alternatives."
                ),
            )
        if "itinerary" in user_text or "plan" in user_text:
            return SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        name="build_itinerary",
                        args={"destination": "Goa", "num_days": 2, "pace": "balanced"},
                    )
                ]
            )
        if "recommend" in user_text or "suggest" in user_text:
            return SimpleNamespace(
                function_calls=[
                    SimpleNamespace(
                        name="recommend_destinations",
                        args={"interests": ["beach", "food"], "season": "winter"},
                    )
                ]
            )
        return SimpleNamespace(
            function_calls=[],
            text=(
                "Demo mode is active (offline). Where would you like to travel, and what is your "
                "approximate budget?"
            ),
        )
