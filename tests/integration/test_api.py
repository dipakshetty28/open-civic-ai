def test_health_and_workspace_lifecycle(client, auth_headers) -> None:
    assert client.get("/api/v1/health").json()["status"] == "ok"
    created = client.post(
        "/api/v1/workspaces", headers=auth_headers, json={"name": "Civic Lab", "slug": "civic-lab"}
    )
    assert created.status_code == 201, created.text
    workspace_id = created.json()["id"]
    listed = client.get("/api/v1/workspaces", headers=auth_headers)
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == workspace_id


def test_cross_tenant_source_access_is_denied(client, auth_headers) -> None:
    first = client.post(
        "/api/v1/workspaces", headers=auth_headers, json={"name": "First", "slug": "first-ws"}
    ).json()
    second = client.post(
        "/api/v1/workspaces", headers=auth_headers, json={"name": "Second", "slug": "second-ws"}
    ).json()
    source = client.post(
        f"/api/v1/workspaces/{first['id']}/sources",
        headers=auth_headers,
        json={
            "name": "File",
            "source_type": "file",
            "config": {"path": "missing.json", "allow_local_path": True},
        },
    )
    assert source.status_code == 201, source.text
    result = client.patch(
        f"/api/v1/workspaces/{second['id']}/sources/{source.json()['id']}",
        headers=auth_headers,
        json={"name": "stolen", "version": 1},
    )
    assert result.status_code == 404
