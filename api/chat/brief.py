from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

BRIEF_TOOL_NAME = "submit_research_brief"


class ResearchBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(max_length=120, description="Short title for the research.")
    objective: str = Field(
        min_length=20,
        description="One or two sentences: what the user wants to learn and why.",
    )
    key_questions: list[str] = Field(
        min_length=2,
        max_length=8,
        description="Specific questions the research must answer.",
    )
    in_scope: list[str] = Field(
        default_factory=list, description="Topics explicitly included."
    )
    out_of_scope: list[str] = Field(
        default_factory=list, description="Topics explicitly excluded."
    )
    audience: str = Field(
        description="Who the report is for and their level of expertise."
    )
    depth: Literal["overview", "standard", "deep"] = Field(
        description="overview: a few pages; standard: a thorough report; deep: exhaustive."
    )
    time_horizon: str | None = Field(
        default=None, description="Time period of interest, e.g. 'since 2020'."
    )
    source_urls: list[HttpUrl] = Field(
        default_factory=list, description="URLs the user asked to include."
    )


TOOL_CONFIG = {
    "tools": [
        {
            "toolSpec": {
                "name": BRIEF_TOOL_NAME,
                "description": (
                    "Submit the final research brief. Call this only when every required field "
                    "can be filled from what the user said, without guessing."
                ),
                "inputSchema": {"json": ResearchBrief.model_json_schema()},
            }
        }
    ],
    "toolChoice": {"auto": {}},
}
