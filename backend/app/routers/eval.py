"""Evaluation Sandbox and Transparency / Disclosure API endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.engine.evaluator import get_transparency_report, run_isolated_eval
from app.schemas import EvalAggregateSummary, EvalRunRequest, TransparencyResponse

router = APIRouter(prefix="/api/eval", tags=["evaluation-and-transparency"])


@router.post("/run", response_model=EvalAggregateSummary)
async def execute_eval_benchmark(
    req: EvalRunRequest | None = None,
    db: Session = Depends(get_db),
) -> EvalAggregateSummary:
    """Run isolated read-only benchmark across all stress-test scenarios vs. Do-Nothing & Naive baselines."""
    return await run_isolated_eval(db, req or EvalRunRequest())


@router.get("/transparency", response_model=TransparencyResponse)
def read_transparency_report() -> TransparencyResponse:
    """Return all live data source citations, DEFRA/DESNZ Scope 3 factors, assumptions & disclosures."""
    return get_transparency_report()
