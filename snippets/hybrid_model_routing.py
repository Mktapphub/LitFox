"""Sanitized engineering snippet: Hybrid multi-provider LLM routing pattern.

Illustrates how Litfox routes coordinator/specialist reasoning to Groq (via LiteLLM)
while selectively routing live web grounding to Gemini when GOOGLE_API_KEY is available,
conserving API quota on parallel deep-dive pipelines.
"""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelRoute:
    provider: str
    model_id: str
    web_grounding: str


def resolve_agent_route(role: str) -> ModelRoute:
    """Return the model and grounding backend for a given agent role."""
    primary_model = os.getenv("LITPAL_MODEL", "groq/openai/gpt-oss-120b")
    specialist_model = os.getenv("LITPAL_SPECIALIST_MODEL", primary_model)
    has_google_key = bool(os.getenv("GOOGLE_API_KEY", "").strip())

    if role == "coordinator":
        return ModelRoute(provider="groq", model_id=primary_model, web_grounding="none")

    if role == "web_agent" and has_google_key:
        return ModelRoute(
            provider="google",
            model_id=os.getenv("LITPAL_GEMINI_MODEL", "gemini-2.5-flash-lite"),
            web_grounding="google_search",
        )

    if role in {"web_agent", "web_researcher"}:
        return ModelRoute(provider="groq", model_id=specialist_model, web_grounding="duckduckgo")

    return ModelRoute(provider="groq", model_id=specialist_model, web_grounding="none")
