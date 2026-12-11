"""DELETE /api/v2/cases/{case_id}: a family deletes the case they created
(with its documents, hearings and stored files), or leaves an advocate's
case they joined by invite. Nobody else can delete a case.

Run with: pytest tests/v2/test_delete_case.py -v
"""

import uuid
from datetime import datetime, timezone

import pytest

from app.db.models import Case, CaseMember, Document, Hearing
from app.routers.v2 import cases as cases_router


@pytest.fixture
def deleted_files(monkeypatch):
    calls: list[list[str]] = []
    monkeypatch.setattr(cases_router, "delete_files", lambda ids: calls.append(list(ids)) or len(ids))
    return calls


def test_family_deletes_their_own_case_with_everything_in_it(client, auth_headers, accounts, db, deleted_files):
    created = client.post(
        "/api/v2/cases", json={"undertrialName": "Delete Me"}, headers=auth_headers("family")
    )
    assert created.status_code == 200, created.text
    case_id = uuid.UUID(created.json()["caseId"])
    db.add(Hearing(case_id=case_id, date=datetime(2027, 1, 5, tzinfo=timezone.utc), court="Pune", status="scheduled"))
    db.add(
        Document(
            case_id=case_id,
            doc_type="fir",
            storage_path=f"cases/{case_id}/documents/x.pdf",
            uploaded_by=accounts["family"]["uid"],
            ocr_status="extracted",
            text_source="text_layer",
            statutes=[],
        )
    )
    db.commit()

    response = client.delete(f"/api/v2/cases/{case_id}", headers=auth_headers("family"))
    assert response.status_code == 200, response.text
    assert response.json() == {"action": "deleted"}

    db.expire_all()
    assert db.get(Case, case_id) is None
    assert db.query(Hearing).filter(Hearing.case_id == case_id).count() == 0
    assert db.query(Document).filter(Document.case_id == case_id).count() == 0
    assert db.query(CaseMember).filter(CaseMember.case_id == case_id).count() == 0
    assert deleted_files == [[f"cases/{case_id}/documents/x.pdf"]]
    # Gone for the family too.
    assert client.get(f"/api/v2/cases/{case_id}", headers=auth_headers("family")).status_code in (403, 404)


def test_family_who_joined_an_advocates_case_only_leaves_it(client, auth_headers, accounts, make_case, db, deleted_files):
    case_id = make_case(created_by=accounts["advocate"]["uid"], owner_type="advocate")
    db.add(CaseMember(case_id=case_id, user_id=accounts["advocate"]["uid"], role="advocate", is_manager=True))
    db.add(CaseMember(case_id=case_id, user_id=accounts["family"]["uid"], role="family", is_manager=False))
    db.commit()

    response = client.delete(f"/api/v2/cases/{case_id}", headers=auth_headers("family"))
    assert response.status_code == 200, response.text
    assert response.json() == {"action": "left"}

    db.expire_all()
    assert db.get(Case, case_id) is not None  # the advocate's record stays
    members = {str(m.user_id) for m in db.query(CaseMember).filter(CaseMember.case_id == case_id)}
    assert members == {str(accounts["advocate"]["uid"])}
    assert deleted_files == []
    assert client.get(f"/api/v2/cases/{case_id}", headers=auth_headers("family")).status_code == 403


def test_advocate_cannot_delete_a_case_here(client, auth_headers, accounts, make_case, db):
    case_id = make_case(created_by=accounts["advocate"]["uid"], owner_type="advocate")
    db.add(CaseMember(case_id=case_id, user_id=accounts["advocate"]["uid"], role="advocate", is_manager=True))
    db.commit()

    response = client.delete(f"/api/v2/cases/{case_id}", headers=auth_headers("advocate"))
    assert response.status_code == 403
    db.expire_all()
    assert db.get(Case, case_id) is not None


def test_non_member_cannot_delete_or_leave(client, auth_headers, accounts, make_case, db):
    case_id = make_case(created_by=accounts["advocate"]["uid"], owner_type="advocate")
    db.add(CaseMember(case_id=case_id, user_id=accounts["advocate"]["uid"], role="advocate", is_manager=True))
    db.commit()

    response = client.delete(f"/api/v2/cases/{case_id}", headers=auth_headers("family"))
    assert response.status_code == 403
    db.expire_all()
    assert db.get(Case, case_id) is not None


def test_delete_requires_sign_in(client, make_case, accounts):
    case_id = make_case(created_by=accounts["advocate"]["uid"], owner_type="advocate")
    assert client.delete(f"/api/v2/cases/{case_id}").status_code == 401
