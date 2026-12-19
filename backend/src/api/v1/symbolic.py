"""
Symbolic Math API — /api/v1/symbolic endpoints.
Provides direct access to SymPy operations.
"""

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from backend.src.api.limiter import limiter
from backend.src.math.safe_parser import safe_parse_math, safe_parse_equation, validate_variable
from backend.src.math.symbolic_engine import SymbolicMathEngine

router = APIRouter(prefix="/api/v1/symbolic", tags=["symbolic"])


class SymbolicRequest(BaseModel):
    expression: str = Field(..., min_length=1, max_length=500)
    operation: str = Field(..., min_length=1, max_length=32)
    variable: str = Field(default="x", min_length=1, max_length=16)


@router.post("")
@limiter.limit("30/minute")
async def compute_symbolic(request: Request, req: SymbolicRequest):
    engine = SymbolicMathEngine()

    try:
        var_name = validate_variable(req.variable)
        if req.operation == "solve":
            safe_parse_equation(req.expression, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
        elif req.operation in {"differentiate", "integrate", "simplify"}:
            safe_parse_math(req.expression, allowed_variables={var_name, "y", "z", "t", "a", "b", "c", "k", "m", "n"})
        else:
            raise HTTPException(status_code=400, detail="Invalid operation")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=f"Invalid mathematical input: {e}")

    if req.operation == "differentiate":
        result = engine.differentiate(req.expression, var_name)
    elif req.operation == "integrate":
        result = engine.integrate(req.expression, var_name)
    elif req.operation == "solve":
        result = engine.solve_equation(req.expression, var_name)
    else:  # simplify
        result = engine.try_solve(req.expression)

    if result is None:
        raise HTTPException(status_code=400, detail="Expression could not be evaluated safely.")

    return {"result": result}
