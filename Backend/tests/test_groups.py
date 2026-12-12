from __future__ import annotations

import json
import uuid

from fastapi.testclient import TestClient

from app.db import SessionLocal
from app.models import Document, DocumentGroup, GroupDocument, Workspace, WorkspaceGroup


def _parse_sse(response) -> list[dict[str, str]]:
    """Parse SSE events from a StreamingResponse text body."""
    events: list[dict[str, str]] = []
    for block in response.text.split("\n\n"):
        event: dict[str, str] = {}
        for line in block.split("\n"):
            if line.startswith("event:"):
                event["event"] = line[len("event:"):].strip()
            elif line.startswith("data:"):
                event["data"] = line[len("data:"):].strip()
        if event:
            events.append(event)
    return events


def _sse_done(events: list[dict[str, str]]) -> dict:
    for event in events:
        if event.get("event") == "done":
            return json.loads(event["data"])
    raise AssertionError(f"No 'done' event found in SSE events: {events}")


def _sse_error(events: list[dict[str, str]]) -> dict[str, str]:
    for event in events:
        if event.get("event") == "error":
            return json.loads(event["data"])
    raise AssertionError(f"No 'error' event found in SSE events: {events}")


def test_create_group(client: TestClient) -> None:
    response = client.post("/v1/groups", json={"name": "Research"})
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["name"] == "Research"
    assert "id" in body
    assert "created_at" in body


def test_create_group_requires_non_empty_name(client: TestClient) -> None:
    response = client.post("/v1/groups", json={"name": "   "})
    assert response.status_code == 422, response.text


def test_list_groups(client: TestClient) -> None:
    client.post("/v1/groups", json={"name": "Alpha"})
    client.post("/v1/groups", json={"name": "Beta"})
    response = client.get("/v1/groups")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 2
    assert {item["name"] for item in body["items"]} == {"Alpha", "Beta"}


def test_get_group(client: TestClient) -> None:
    created = client.post("/v1/groups", json={"name": "Gamma"}).json()
    group_id = created["id"]
    response = client.get(f"/v1/groups/{group_id}")
    assert response.status_code == 200
    assert response.json()["id"] == group_id
    assert response.json()["name"] == "Gamma"


def test_get_group_not_found(client: TestClient) -> None:
    response = client.get(f"/v1/groups/{uuid.uuid4()}")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "document_group_not_found"


def test_delete_group(client: TestClient) -> None:
    group_id = client.post("/v1/groups", json={"name": "Temp"}).json()["id"]
    response = client.delete(f"/v1/groups/{group_id}")
    assert response.status_code == 204
    assert client.get(f"/v1/groups/{group_id}").status_code == 404


def test_add_document_to_group(client: TestClient, ingest: callable) -> None:
    document_id = ingest("group document content", "group.pdf")
    group_id = client.post("/v1/groups", json={"name": "G"}).json()["id"]

    response = client.post(
        f"/v1/groups/{group_id}/documents",
        json={"document_id": document_id},
    )
    assert response.status_code == 200, response.text
    assert response.json()["id"] == group_id

    # Adding the same document again is idempotent.
    response = client.post(
        f"/v1/groups/{group_id}/documents",
        json={"document_id": document_id},
    )
    assert response.status_code == 200


def test_add_document_to_group_requires_existing_document(client: TestClient) -> None:
    group_id = client.post("/v1/groups", json={"name": "G"}).json()["id"]
    response = client.post(
        f"/v1/groups/{group_id}/documents",
        json={"document_id": str(uuid.uuid4())},
    )
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "document_not_found"


def test_remove_document_from_group(client: TestClient, ingest: callable) -> None:
    document_id = ingest("removable content", "removable.pdf")
    group_id = client.post("/v1/groups", json={"name": "G"}).json()["id"]
    client.post(
        f"/v1/groups/{group_id}/documents",
        json={"document_id": document_id},
    )

    response = client.delete(f"/v1/groups/{group_id}/documents/{document_id}")
    assert response.status_code == 204

    # Removing an already-removed link is idempotent.
    response = client.delete(f"/v1/groups/{group_id}/documents/{document_id}")
    assert response.status_code == 204


def test_get_group_documents(client: TestClient, ingest: callable) -> None:
    document_id = ingest("members content", "members.pdf")
    group_id = client.post("/v1/groups", json={"name": "G"}).json()["id"]
    client.post(
        f"/v1/groups/{group_id}/documents",
        json={"document_id": document_id},
    )

    response = client.get(f"/v1/groups/{group_id}/documents")
    assert response.status_code == 200, response.text
    body = response.json()
    assert isinstance(body, list)
    assert len(body) == 1
    assert body[0]["id"] == document_id


def test_get_group_documents_empty(client: TestClient) -> None:
    group_id = client.post("/v1/groups", json={"name": "Empty G"}).json()["id"]
    response = client.get(f"/v1/groups/{group_id}/documents")
    assert response.status_code == 200
    assert response.json() == []


def test_link_group_to_workspace(client: TestClient) -> None:
    workspace_id = client.post("/v1/workspaces", json={"name": "WS"}).json()["id"]
    group_id = client.post("/v1/groups", json={"name": "G"}).json()["id"]

    response = client.post(f"/v1/groups/{group_id}/workspace/{workspace_id}")
    assert response.status_code == 204

    linked = client.get(f"/v1/groups/{group_id}/workspace/{workspace_id}/linked")
    assert linked.status_code == 200
    assert linked.json() is True


def test_unlink_group_from_workspace(client: TestClient) -> None:
    workspace_id = client.post("/v1/workspaces", json={"name": "WS"}).json()["id"]
    group_id = client.post("/v1/groups", json={"name": "G"}).json()["id"]
    client.post(f"/v1/groups/{group_id}/workspace/{workspace_id}")

    response = client.delete(f"/v1/groups/{group_id}/workspace/{workspace_id}")
    assert response.status_code == 204

    linked = client.get(f"/v1/groups/{group_id}/workspace/{workspace_id}/linked")
    assert linked.status_code == 200
    assert linked.json() is False


def test_list_workspace_groups(client: TestClient) -> None:
    workspace_id = client.post("/v1/workspaces", json={"name": "WS"}).json()["id"]
    g1 = client.post("/v1/groups", json={"name": "G1"}).json()["id"]
    g2 = client.post("/v1/groups", json={"name": "G2"}).json()["id"]
    client.post(f"/v1/groups/{g1}/workspace/{workspace_id}")
    # G2 is not linked to the workspace.

    response = client.get(f"/v1/groups/workspace/{workspace_id}")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["id"] == g1


def test_list_workspace_groups_with_documents(client: TestClient, ingest: callable) -> None:
    workspace_id = client.post("/v1/workspaces", json={"name": "WS"}).json()["id"]
    document_id = ingest("with docs content", "wd.pdf")
    group_id = client.post("/v1/groups", json={"name": "G"}).json()["id"]
    client.post(
        f"/v1/groups/{group_id}/documents",
        json={"document_id": document_id},
    )
    client.post(f"/v1/groups/{group_id}/workspace/{workspace_id}")

    response = client.get(f"/v1/groups/workspace/{workspace_id}/with-documents")
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == group_id
    assert len(body[0]["documents"]) == 1
    assert body[0]["documents"][0]["id"] == document_id


def test_chat_with_only_linked_group_document(client: TestClient, ingest: callable) -> None:
    document_id = ingest("Paris is the capital of France.", "paris.pdf")
    workspace_id = client.post("/v1/workspaces", json={"name": "Paris"}).json()["id"]

    group_id = client.post("/v1/groups", json={"name": "Paris docs"}).json()["id"]
    client.post(
        f"/v1/groups/{group_id}/documents",
        json={"document_id": document_id},
    )
    client.post(f"/v1/groups/{group_id}/workspace/{workspace_id}")

    # The document must NOT be directly linked to the workspace; it is only
    # reachable through the linked doc group.
    ws_docs = client.get(f"/v1/workspaces/{workspace_id}/documents")
    assert ws_docs.json()["total"] == 0

    session_id = client.post(
        f"/v1/workspaces/{workspace_id}/chat-sessions", json={}
    ).json()["id"]
    answer = client.post(
        f"/v1/chat-sessions/{session_id}/messages",
        json={"content": "What is the capital of France?"},
    )
    assert answer.status_code == 200, answer.text
    payload = _sse_done(_parse_sse(answer))
    assert payload["citations"]
    assert all(
        citation["document_id"] == document_id
        for citation in payload["citations"]
    )


def test_chat_409_when_linked_group_has_no_ready_documents(client: TestClient) -> None:
    workspace_id = client.post("/v1/workspaces", json={"name": "Empty"}).json()["id"]
    group_id = client.post("/v1/groups", json={"name": "Empty G"}).json()["id"]
    # Group is linked to the workspace but has no documents.
    client.post(f"/v1/groups/{group_id}/workspace/{workspace_id}")

    session_id = client.post(
        f"/v1/workspaces/{workspace_id}/chat-sessions", json={}
    ).json()["id"]
    response = client.post(
        f"/v1/chat-sessions/{session_id}/messages",
        json={"content": "Anything?"},
    )
    assert response.status_code == 200
    error = _sse_error(_parse_sse(response))
    assert error["code"] == "no_ready_documents"


def test_chat_409_when_workspace_has_no_documents_at_all(client: TestClient) -> None:
    workspace_id = client.post("/v1/workspaces", json={"name": "Empty"}).json()["id"]
    session_id = client.post(
        f"/v1/workspaces/{workspace_id}/chat-sessions", json={}
    ).json()["id"]
    response = client.post(
        f"/v1/chat-sessions/{session_id}/messages",
        json={"content": "Anything?"},
    )
    assert response.status_code == 200
    error = _sse_error(_parse_sse(response))
    assert error["code"] == "no_ready_documents"
