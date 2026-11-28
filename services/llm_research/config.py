from importlib.resources import files

import yaml
from pydantic import BaseModel, ConfigDict

from services.llm_research.provider import Limits


class ResearchConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    version: str
    limits: Limits
    prompts: dict[str, str]


def load_research_config() -> ResearchConfig:
    text = files("libs.config").joinpath("defaults", "research.yaml").read_text(encoding="utf-8")
    return ResearchConfig.model_validate(yaml.safe_load(text))
