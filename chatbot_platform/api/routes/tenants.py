"""
api/routes/tenants.py
=====================
Auth + tenant management endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from typing import Annotated
from fastapi import Depends

from api.deps import DB, CurrentTenant, create_access_token
from api.schemas import (
    BrandingUpdate,
    LoginRequest,
    RegisterRequest,
    TenantResponse,
    TokenResponse,
)
from services.tenant_service import TenantService

router = APIRouter(prefix="/api/auth", tags=["auth"])
tenant_router = APIRouter(prefix="/api/tenant", tags=["tenant"])


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: DB):
    svc = TenantService(db)
    existing = await svc.get_by_email(body.email)
    if existing:
        raise HTTPException(status_code=409, detail="Email already registered.")
    tenant = await svc.create(name=body.name, email=body.email, password=body.password)
    token = create_access_token(str(tenant.id))
    return TokenResponse(access_token=token, tenant_id=str(tenant.id))


@router.post("/login", response_model=TokenResponse)
async def login(body: LoginRequest, db: DB):
    svc = TenantService(db)
    tenant = await svc.authenticate(body.email, body.password)
    if not tenant:
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    token = create_access_token(str(tenant.id))
    return TokenResponse(access_token=token, tenant_id=str(tenant.id))


# OAuth2PasswordRequestForm support (for Swagger UI)
@router.post("/token", response_model=TokenResponse, include_in_schema=False)
async def token_form(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DB,
):
    svc = TenantService(db)
    tenant = await svc.authenticate(form.username, form.password)
    if not tenant:
        raise HTTPException(status_code=401, detail="Invalid credentials.")
    token = create_access_token(str(tenant.id))
    return TokenResponse(access_token=token, tenant_id=str(tenant.id))


# ---------------------------------------------------------------------------
# Tenant profile & branding
# ---------------------------------------------------------------------------

@tenant_router.get("/me", response_model=TenantResponse)
async def get_me(tenant: CurrentTenant):
    return TenantResponse.model_validate(tenant)


@tenant_router.patch("/branding", response_model=TenantResponse)
async def update_branding(body: BrandingUpdate, tenant: CurrentTenant, db: DB):
    svc = TenantService(db)
    updated = await svc.update_branding(tenant, **body.model_dump(exclude_none=True))
    return TenantResponse.model_validate(updated)
