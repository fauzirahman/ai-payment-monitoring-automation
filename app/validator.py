from typing import Literal

from pydantic import BaseModel, Field


RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]


class SuspiciousTransaction(BaseModel):
    reference: str
    risk: RiskLevel
    reason: str
    recommendation: str


class AIAnalysisResult(BaseModel):
    summary: str
    total_transactions: int
    suspicious_transactions: list[SuspiciousTransaction] = Field(
        default_factory=list
    )


def validate_ai_result(data: dict) -> AIAnalysisResult:
    return AIAnalysisResult.model_validate(data)