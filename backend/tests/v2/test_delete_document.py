"""DELETE /api/v2/documents/{case_id}/{doc_id}: the uploader, or anyone
who manages the case, deletes a document (row, facts and stored file).

Run with: pytest tests/v2/test_delete_document.py -v
"""

import uuid

import pytest

from app.db.models import Case, CaseMember, Document
from app.routers.v2 import documents as documents_router


@pytest.fixture
def deleted_files(monkeypatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(documents_router, "delete_files", lambda ids: calls.append(list(ids)) or len(ids))
    return calls


def _advocate_case_with_family(make_case, accounts, db):
    case_id = make_case(created_by=accounts["advocate"]["uid"], owner_type="advocate", document_count=2)
    db.add(CaseMember(case_id=case_id, user_id=accounts["advocate"]["uid"], role="advocate", is_manager=True))
    db.add(CaseMember(case_id=case_id, user_id=accounts["family"]["uid"], role="family", is_manager=False))
    db.commit()
    return case_id


def _document(db, case_id, uploaded_by):
    doc = Document(
        case_id=case_id,
        doc_type="bail_order",
        storage_path=f"cases/{case_id}/documents/{uuid.uuid4()}.pdf",
        uploaded_by=uploaded_by,
        ocr_status="ocr_low_confidence",
        text_source="ocr",
        statutes=[],
    )
    db.add(doc)
    db.commit()
    return doc.id, doc.storage_path


def test_family_deletes_what_they_uploaded(client, auth_headers, accounts, make_case, db, deleted_files):
    case_id = _advocate_case_with_family(make_case, accounts, db)
    doc_id, path = _document(db, case_id, accounts["family"]["uid"])

    response = client.delete(f"/api/v2/documents/{case_id}/{doc_id}", headers=auth_headers("family"))
    assert response.status_code == 204, response.text
    db.expire_all()
    assert db.get(Document, doc_id) is None
    assert db.get(Case, case_id).document_count == 1
    assert deleted_files == [[path]]


def test_family_cannot_delete_the_advocates_upload(client, auth_headers, accounts, make_case, db, deleted_files):
    case_id = _advocate_case_with_family(make_case, accounts, db)
    doc_id, _ = _document(db, case_id, accounts["advocate"]["uid"])

    response = client.delete(f"/api/v2/documents/{case_id}/{doc_id}", headers=auth_headers("family"))
    assert response.status_code == 403
    db.expire_all()
    assert db.get(Document, doc_id) is not None
    assert deleted_files == []


def test_advocate_can_delete_any_document_in_their_case(client, auth_headers, accounts, make_case, db, deleted_files):
    case_id = _advocate_case_with_family(make_case, accounts, db)
    doc_id, _ = _document(db, case_id, accounts["family"]["uid"])

    response = client.delete(f"/api/v2/documents/{case_id}/{doc_id}", headers=auth_headers("advocate"))
    assert response.status_code == 204
    db.expire_all()
    assert db.get(Document, doc_id) is None


def test_outsider_and_wrong_case_are_refused(client, auth_headers, accounts, make_case, db, deleted_files):
    case_id = _advocate_case_with_family(make_case, accounts, db)
    other_case = make_case(created_by=accounts["advocate"]["uid"], owner_type="advocate")
    db.add(CaseMember(case_id=other_case, user_id=accounts["advocate"]["uid"], role="advocate", is_manager=True))
    db.commit()
    doc_id, _ = _document(db, case_id, accounts["advocate"]["uid"])

    # NGO is not a member of this case.
    assert client.delete(f"/api/v2/documents/{case_id}/{doc_id}", headers=auth_headers("ngo")).status_code == 403
    # Right document, wrong case in the URL.
    assert client.delete(f"/api/v2/documents/{other_case}/{doc_id}", headers=auth_headers("advocate")).status_code == 404
    db.expire_all()
    assert db.get(Document, doc_id) is not None
