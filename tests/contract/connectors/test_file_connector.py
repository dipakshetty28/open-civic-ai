import json

import pytest
from open_civic_connectors.files import FileConnector


@pytest.mark.asyncio
async def test_file_connector_streams_json(tmp_path) -> None:
    path = tmp_path / "records.json"
    path.write_text(json.dumps([{"id": 1, "county": "Travis"}, {"id": 2, "county": "Hays"}]))
    connector = FileConnector({"path": str(path), "allow_local_path": True, "format": "json"})
    try:
        health = await connector.health()
        assert health.healthy
        rows = [row async for row in connector.iter_records(str(path))]
        assert rows[1]["county"] == "Hays"
    finally:
        await connector.close()
