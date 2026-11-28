import logging
import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.core.rbac import require_authenticated, CurrentUser
from app.schemas.agent import (
    AgentRunCreateRequest,
    AgentRunInitiatedResponse,
    AgentRunReportResponse,
)
from app.services import agent_service

logger = logging.getLogger("app.routers.agent")

router = APIRouter(prefix="/agent", tags=["Agent"])


# POST /agent/run
# Starts a new agent scan. Returns immediately (202) with a run_id —
# the actual scan happens afterwards, in the background.
@router.post(
    "/run",
    response_model=AgentRunInitiatedResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def trigger_agent_run(
    request: AgentRunCreateRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_authenticated),
) -> AgentRunInitiatedResponse:

    logger.info(
        f"User {current_user.user_id} requested agent run, scope={request.scope}"
    )

    try:
        # Step 1: create the agent_run row right away (status = RUNNING).
        new_run = agent_service.create_run_record(
            db=db,
            request=request,
            triggered_by=uuid.UUID(current_user.user_id),
        )

        # Step 2: schedule the real scan to run AFTER this response is sent.
        background_tasks.add_task(
            agent_service.execute_scan,
            run_id=new_run.run_id,
            request=request,
        )

        logger.info(f"Agent run {new_run.run_id} queued, scan will run in background")

        # Step 3: respond immediately with the run_id.
        return AgentRunInitiatedResponse.model_validate(new_run)

    except HTTPException:
        raise
    except Exception as exc:
        import traceback
        traceback.print_exc()
        raise HTTPException(
            status_code=500,
            detail=f"Agent run failed: {type(exc).__name__}: {exc}",
        )


# GET /agent/run/{run_id}
# Returns the current status/report of a previously triggered run.
# completed_at will be null if the scan is still in progress.
@router.get(
    "/run/{run_id}",
    response_model=AgentRunReportResponse,
)
def get_agent_run_report(
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: CurrentUser = Depends(require_authenticated),
) -> AgentRunReportResponse:

    logger.info(f"User {current_user.user_id} requested report for run_id={run_id}")

    run = agent_service.get_run_by_id(db=db, run_id=run_id)

    # If no run exists with this ID, tell the caller clearly (404)
    # instead of crashing or returning an empty/confusing response.
    if run is None:
        logger.warning(f"No agent run found for run_id={run_id}")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No agent run found with run_id={run_id}",
        )

    return AgentRunReportResponse.model_validate(run)