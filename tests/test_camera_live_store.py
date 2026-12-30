from __future__ import annotations

import pytest

from storage import camera_live_store


def test_signed_frame_url_rejects_traversal_before_storage_access(monkeypatch):
    class NoClient:
        def table(self, *_args, **_kwargs):
            raise AssertionError("Storage client must not be called for an invalid path.")

    monkeypatch.setattr(camera_live_store.user_auth, "get_client", lambda: NoClient())
    for path in ("", "/owner/camera/frame.jpg", "owner/../other/frame.jpg"):
        with pytest.raises(ValueError):
            camera_live_store.signed_frame_url(path)


def test_signed_frame_url_uses_private_bucket_and_short_expiry(monkeypatch):
    calls = {}

    class Bucket:
        def create_signed_url(self, path, expiry):
            calls["path"] = path
            calls["expiry"] = expiry
            return {"signedURL": "https://example.invalid/signed"}

    class Storage:
        def from_(self, bucket):
            calls["bucket"] = bucket
            return Bucket()

    class Client:
        storage = Storage()

    monkeypatch.setattr(camera_live_store.user_auth, "get_client", lambda: Client())
    assert camera_live_store.signed_frame_url("owner/camera/frame.jpg") == "https://example.invalid/signed"
    assert calls == {
        "bucket": "camera-live-frames",
        "path": "owner/camera/frame.jpg",
        "expiry": 45,
    }
