"""
app/core/response.py
Shared response envelope — every endpoint in the project uses this.
Format: { success: bool, data: any, message: str | null }
"""

from typing import Any, Optional
from fastapi.responses import JSONResponse


def success_response(data: Any, status_code: int = 200) -> JSONResponse:
    """
    Successful response.
    success = true, data = payload, message = null
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "success": True,
            "data": data,
            "message": None,
        },
    )


def error_response(message: str, status_code: int = 400) -> JSONResponse:
    """
    Error response.
    success = false, data = null, message = error description
    """
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "data": None,
            "message": message,
        },
    )