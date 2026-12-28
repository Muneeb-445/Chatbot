"""Document endpoints: PDF upload, retry, status, listing, and deletion."""

from fastapi import APIRouter, BackgroundTasks, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.db.models import User
from app.schemas.documents import DocumentOut
from app.services import documents as document_service

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.get("", response_model=list[DocumentOut])
def list_documents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all uploaded PDF documents for the current user."""
    return document_service.list_documents(db, current_user.id)


@router.post("", response_model=DocumentOut, status_code=status.HTTP_201_CREATED)
def upload_document(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a PDF (max 20 MB), validate it is a real PDF, and process in background."""
    content = file.file.read()
    document = document_service.upload_document(db, current_user.id, file.filename, content)
    background_tasks.add_task(document_service.process_document, document.id)
    return document


@router.post("/{document_id}/retry", response_model=DocumentOut)
def retry_document(
    document_id: int,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Process a failed PDF again, in the background."""
    document = document_service.retry_document(db, current_user.id, document_id)
    background_tasks.add_task(document_service.process_document, document.id)
    return document


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Get metadata and processing status for a single document."""
    return document_service.get_document(db, current_user.id, document_id)


@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Delete a document's file on disk, database row, and text chunks."""
    document_service.delete_document(db, current_user.id, document_id)
    return {"message": "Document deleted."}
