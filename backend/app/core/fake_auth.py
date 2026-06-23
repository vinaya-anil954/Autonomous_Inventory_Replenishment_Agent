'''
This file exists ONLY for local development and testing before Member 1's
real JWT + RBAC middleware is ready.
 
HOW TO USE:
- Change `role` below to test different permission paths
- Valid roles: "EMPLOYEE", "ADMIN", "SUPER_ADMIN", "SUPPLIER"
- For SUPPLIER role testing, also set a supplier_id UUID
 
HOW TO REMOVE:
- Once Member 1's auth is merged into dev, delete this file
- In routers/notifications.py and routers/orders.py, replace:
    from app.core.fake_auth import get_current_user
  with:
    from app.core.rbac import get_current_user   # Member 1's real dependency
 
NEVER commit this file to dev — add to .gitignore if needed.
'''

from uuid import UUID
from dataclasses import dataclass
from typing import Optional

@dataclass #decorator automatically generates the background machinery to let developers initialize this class with data.
class CurrentUser:
    """
    Expected shape of CurrentUser from Member1 files
    user_id: UUID - from JWT sub claim
    role: str     - from JWT role claim (EMPLOYEE|ADMIN|SUPER_ADMIN|SUPPLIER)
    supplier_id: UUID | None - onnly set when role is supplier
    """

    user_id: UUID
    role: str
    supplier_id: Optional[UUID] = None

def get_current_user()->CurrentUser:
    """
    FastAPI dependency — swap this import in routers once Member 1 is ready.
 
    To test SUPPLIER role locally:
        return CurrentUser(
            user_id=UUID("00000000-0000-0000-0000-000000000002"),
            role="SUPPLIER",
            supplier_id=UUID("00000000-0000-0000-0000-000000000099"),
        )
    """

    return CurrentUser(
        user_id=UUID("00000000-0000-0000-0000-000000000001"),
        role="ADMIN",
        supplier_id=None,
    ) #decorator automatically generates the background machinery to let developers initialize this class with data.

