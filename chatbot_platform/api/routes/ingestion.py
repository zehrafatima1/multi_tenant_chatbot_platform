"""
api/routes/ingestion.py
========================
Document ingestion endpoints — URL, PDF, policy PDF, list, delete.
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, UploadFile, File, status

from api.deps import CurrentTenant, DB, Embed
from api.schemas import DocumentResponse, IngestURLRequest
from services.ingestion_service import IngestionService

router = APIRouter(prefix="/api/ingest", tags=["ingestion"])

_PDF_MIME = {"application/pdf", "application/x-pdf"}
_MAX_PDF_BYTES = 20 * 1024 * 1024  # 20 MB


@router.post("/url", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def ingest_url(
    body: IngestURLRequest,
    tenant: CurrentTenant,
    db: DB,
    embedder: Embed,
):
    svc = IngestionService(db=db, embedder=embedder)
    doc = await svc.ingest_url(tenant_id=str(tenant.id), url=body.url)
    return DocumentResponse.model_validate(doc)


@router.post("/pdf", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def ingest_pdf(
    tenant: CurrentTenant,
    db: DB,
    embedder: Embed,
    file: UploadFile = File(...),
):
    if file.content_type not in _PDF_MIME:
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")
    raw = await file.read()
    if len(raw) > _MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 20 MB limit.")
    svc = IngestionService(db=db, embedder=embedder)
    doc = await svc.ingest_pdf(
        tenant_id=str(tenant.id),
        file_bytes=raw,
        filename=file.filename or "upload.pdf",
        source_type="pdf",
    )
    return DocumentResponse.model_validate(doc)


@router.post("/policy", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def ingest_policy(
    tenant: CurrentTenant,
    db: DB,
    embedder: Embed,
    file: UploadFile = File(...),
):
    """Upload a policy / instructions PDF. Treated as high-priority context."""
    if file.content_type not in _PDF_MIME:
        raise HTTPException(status_code=415, detail="Only PDF files are accepted.")
    raw = await file.read()
    if len(raw) > _MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 20 MB limit.")
    svc = IngestionService(db=db, embedder=embedder)
    doc = await svc.ingest_pdf(
        tenant_id=str(tenant.id),
        file_bytes=raw,
        filename=file.filename or "policy.pdf",
        source_type="policy",
    )
    return DocumentResponse.model_validate(doc)


@router.get("/documents", response_model=list[DocumentResponse])
async def list_documents(tenant: CurrentTenant, db: DB, embedder: Embed):
    svc = IngestionService(db=db, embedder=embedder)
    docs = await svc.get_documents(tenant_id=str(tenant.id))
    return [DocumentResponse.model_validate(d) for d in docs]


@router.delete("/documents/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: str,
    tenant: CurrentTenant,
    db: DB,
    embedder: Embed,
):
    svc = IngestionService(db=db, embedder=embedder)
    deleted = await svc.delete_document(str(tenant.id), document_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Document not found.")
