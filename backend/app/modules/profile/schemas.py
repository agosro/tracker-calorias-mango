from enum import StrEnum

from pydantic import BaseModel, Field


class Theme(StrEnum):
    CREAM = "cream"
    GREEN = "green"
    DARK = "dark"


class Preferences(BaseModel):
    theme: Theme = Theme.CREAM


class Goals(BaseModel):
    """Objetivos de un día."""

    kcal: int = Field(default=1700, ge=800, le=6000)
    protein: int = Field(default=130, ge=0, le=500)
    carbs: int = Field(default=160, ge=0, le=900)
    fat: int = Field(default=60, ge=0, le=400)
