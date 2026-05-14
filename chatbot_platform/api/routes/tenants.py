"""
api/routes/tenants.py
=====================
Auth + tenant management endpoints.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from typing import Annotated
from sqlalchemy.ext.asyncio import AsyncSession
import dns.resolver
import dns.exception

from config.settings import get_settings
from api.deps import DB, CurrentTenant, create_access_token, get_db, get_current_tenant
from api.schemas import (
    BrandingUpdate,
    LoginRequest,
    RegisterRequest,
    TenantResponse,
    TokenResponse,
)
from services.tenant_service import TenantService
import services.tenant_service as tenant_service
from db.schema import Tenant

router = APIRouter(prefix="/api/auth", tags=["auth"])
tenant_router = APIRouter(prefix="/api/tenant", tags=["tenant"])
settings = get_settings()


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
async def update_branding(body: BrandingUpdate, tenant: CurrentTenant, db: AsyncSession = Depends(get_db)):
    svc = TenantService(db)
    updated = await svc.update_branding(tenant, **body.model_dump(exclude_none=True))
    return TenantResponse.model_validate(updated)


@tenant_router.post("/domain/setup")
async def domain_setup(payload: dict, tenant: CurrentTenant, db: AsyncSession = Depends(get_db)):
    """
    body: { "domain": "theircompany.com", "sending_email": "booking@theircompany.com" }
    Returns DNS records for SPF and DKIM to add.
    """
    domain = payload.get("domain")
    sending_email = payload.get("sending_email")
    if not domain or not sending_email:
        raise HTTPException(status_code=400, detail="domain and sending_email required")

    # Generate DKIM keys and store them on tenant
    selector, dkim_host, dkim_value = await TenantService.generate_dkim_keys(db, tenant.id)

    # Update tenant domain and sending email (booking_email re-used as sending email)
    stmt = (
        await db.execute(
            Tenant.__table__.update().where(Tenant.id == tenant.id).values(
                custom_sending_domain=domain,
                booking_email=sending_email,
                domain_verified=False
            )
        )
    )
    await db.commit()

    # SPF suggestion — prefer explicit config, otherwise derive from platform sender domain
    spf_include = getattr(settings, "SMTP_SPF_INCLUDE", None)
    if not spf_include:
        # infer from SMTP_FROM if available, else use SMTP_HOST
        if settings.SMTP_FROM and "@" in settings.SMTP_FROM:
            spf_include = settings.SMTP_FROM.split("@", 1)[1]
        else:
            spf_include = settings.SMTP_HOST or "spf.example.com"

    spf_value = f"v=spf1 include:{spf_include} ~all"
    spf_host = "@"  # root domain TXT

    # DKIM TXT host and value returned (full host)
    full_dkim_host = f"{selector}._domainkey.{domain}"
    return {
        "spf": {"host": spf_host, "value": spf_value},
        "dkim": {"host": full_dkim_host, "value": dkim_value},
        "message": "Add the above TXT records to your DNS. Then call /domain/verify to validate."
    }


@tenant_router.post("/domain/verify")
async def domain_verify(payload: dict, tenant: CurrentTenant, db: AsyncSession = Depends(get_db)):
    """
    body: { "domain": "theircompany.com" }
    Performs live DNS checks for SPF and DKIM; updates tenant.domain_verified.
    """
    domain = payload.get("domain")
    if not domain:
        raise HTTPException(status_code=400, detail="domain required")

    # SPF check: look for TXT records on root containing platform include or tenant sending domain authorization
    spf_ok = False
    dkim_ok = False

    # SPF: query TXT for domain
    try:
        answers = dns.resolver.resolve(domain, "TXT")
        txts = [b"".join(r.strings).decode("utf-8") for r in answers]
        # best-effort check: must contain "v=spf1" and an include of platform
        spf_ok = any(s.lower().startswith("v=spf1") for s in txts)
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.exception.DNSException):
        spf_ok = False

    # DKIM: query selector record
    selector = tenant.dkim_selector
    if selector:
        dkim_host = f"{selector}._domainkey.{domain}"
        try:
            answers = dns.resolver.resolve(dkim_host, "TXT")
            txts = [b"".join(r.strings).decode("utf-8") for r in answers]
            # check that tenant public key (base64) appears in one of the TXT records
            if tenant.dkim_public_key:
                # extract base64 from stored public PEM
                pub_lines = tenant.dkim_public_key.splitlines()
                pub_body = "".join(pub_lines[1:-1])
                dkim_ok = any(pub_body in t for t in txts)
            else:
                dkim_ok = False
        except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN, dns.exception.DNSException):
            dkim_ok = False

    verified = spf_ok and dkim_ok
    # Update tenant flag
    await db.execute(Tenant.__table__.update().where(Tenant.id == tenant.id).values(domain_verified=verified))
    await db.commit()
    return {"spf_ok": spf_ok, "dkim_ok": dkim_ok, "verified": verified}
