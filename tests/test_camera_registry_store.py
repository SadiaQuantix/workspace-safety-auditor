from __future__ import annotations

import pytest

from storage import camera_registry_store as registry


class FakeResponse:
    def __init__(self, data):
        self.data = data


class FakeQuery:
    def __init__(self, table):
        self.table = table
        self.filters = []
        self.payload = None

    def select(self, *_args, **_kwargs):
        return self

    def order(self, *_args, **_kwargs):
        return self

    def insert(self, payload):
        self.payload = payload
        return self

    def update(self, payload):
        self.payload = payload
        return self

    def delete(self):
        self.payload = {}
        return self

    def eq(self, key, value):
        self.filters.append((key, value))
        return self

    def execute(self):
        if self.table.name == "camera_devices":
            if self.payload and "name" in self.payload:
                return FakeResponse([{"id": "camera-1", **self.payload}])
            return FakeResponse([{"id": "camera-1", "name": "Shop Entrance"}])
        return FakeResponse([])


class FakeTable:
    def __init__(self, name):
        self.name = name

    def select(self, *args, **kwargs):
        return FakeQuery(self).select(*args, **kwargs)

    def insert(self, payload):
        return FakeQuery(self).insert(payload)

    def update(self, payload):
        return FakeQuery(self).update(payload)

    def delete(self):
        return FakeQuery(self).delete()


class FakeClient:
    def table(self, name):
        return FakeTable(name)


def test_save_camera_scopes_record_to_authenticated_owner(monkeypatch):
    monkeypatch.setattr(registry.user_auth, "current_user_id", lambda: "user-123")
    monkeypatch.setattr(registry.user_auth, "get_client", lambda: FakeClient())

    saved = registry.save_camera(
        name="Shop entrance",
        site_label="Main shop",
        source_kind="nvr_dvr",
        protocol="rtsps",
        endpoint_host="192.168.1.50",
        channel_label="Channel 1",
    )

    assert saved["owner_id"] == "user-123"
    assert saved["source_kind"] == "nvr_dvr"
    assert saved["endpoint_host"] == "192.168.1.50"
    assert "password" not in str(saved).lower()


@pytest.mark.parametrize("host", [
    "rtsp://admin:secret@192.168.1.50/stream",
    "192.168.1.50/stream",
    "admin:secret@192.168.1.50",
])
def test_save_camera_rejects_full_urls_and_credentials(host, monkeypatch):
    monkeypatch.setattr(registry.user_auth, "current_user_id", lambda: "user-123")
    monkeypatch.setattr(registry.user_auth, "get_client", lambda: FakeClient())

    with pytest.raises(ValueError):
        registry.save_camera(name="Unsafe", endpoint_host=host)


def test_save_camera_rejects_invalid_device_type(monkeypatch):
    monkeypatch.setattr(registry.user_auth, "current_user_id", lambda: "user-123")
    monkeypatch.setattr(registry.user_auth, "get_client", lambda: FakeClient())

    with pytest.raises(ValueError):
        registry.save_camera(name="Invalid", source_kind="unknown")
