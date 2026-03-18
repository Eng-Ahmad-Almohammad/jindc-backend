"""Tests for audit snapshot and diff utilities."""

from __future__ import annotations

import datetime
import decimal
import uuid

import pytest
from django.db import models
from django.db.models.fields.files import FieldFile

from audit.diff import MAX_STRING_LENGTH, build_audit_snapshot, diff_snapshots, serialize_for_audit


class TestSerializeForAudit:
    """Tests for serialize_for_audit."""

    def test_none(self):
        assert serialize_for_audit(None) is None

    def test_bool(self):
        assert serialize_for_audit(True) is True
        assert serialize_for_audit(False) is False

    def test_int_and_float(self):
        assert serialize_for_audit(42) == 42
        assert serialize_for_audit(3.14) == 3.14

    def test_short_string(self):
        assert serialize_for_audit("hello") == "hello"

    def test_long_string_truncated(self):
        long_str = "x" * (MAX_STRING_LENGTH + 100)
        result = serialize_for_audit(long_str)
        assert len(result) < len(long_str)
        assert result.endswith("…[truncated]")
        assert result.startswith("x" * 100)

    def test_datetime(self):
        dt = datetime.datetime(2025, 6, 15, 12, 30, 0, tzinfo=datetime.timezone.utc)
        assert serialize_for_audit(dt) == dt.isoformat()

    def test_date(self):
        d = datetime.date(2025, 6, 15)
        assert serialize_for_audit(d) == "2025-06-15"

    def test_decimal(self):
        assert serialize_for_audit(decimal.Decimal("99.99")) == "99.99"

    def test_uuid(self):
        uid = uuid.uuid4()
        assert serialize_for_audit(uid) == str(uid)

    def test_list(self):
        result = serialize_for_audit([1, "two", decimal.Decimal("3")])
        assert result == [1, "two", "3"]

    def test_dict(self):
        result = serialize_for_audit({"key": decimal.Decimal("1.5")})
        assert result == {"key": "1.5"}

    def test_fallback_to_str(self):
        class Custom:
            def __str__(self):
                return "custom_value"

        assert serialize_for_audit(Custom()) == "custom_value"


class TestDiffSnapshots:
    """Tests for diff_snapshots."""

    def test_identical_dicts(self):
        data = {"a": 1, "b": "hello"}
        before, after = diff_snapshots(data, data.copy())
        assert before == {}
        assert after == {}

    def test_changed_fields_only(self):
        old = {"name": "Alice", "age": 30, "email": "alice@x.com"}
        new = {"name": "Bob", "age": 30, "email": "alice@x.com"}
        before, after = diff_snapshots(old, new)
        assert before == {"name": "Alice"}
        assert after == {"name": "Bob"}

    def test_added_field(self):
        old = {"a": 1}
        new = {"a": 1, "b": 2}
        before, after = diff_snapshots(old, new)
        assert before == {"b": None}
        assert after == {"b": 2}

    def test_removed_field(self):
        old = {"a": 1, "b": 2}
        new = {"a": 1}
        before, after = diff_snapshots(old, new)
        assert before == {"b": 2}
        assert after == {"b": None}

    def test_multiple_changes(self):
        old = {"x": 1, "y": 2, "z": 3}
        new = {"x": 10, "y": 2, "z": 30}
        before, after = diff_snapshots(old, new)
        assert before == {"x": 1, "z": 3}
        assert after == {"x": 10, "z": 30}

    def test_empty_dicts(self):
        before, after = diff_snapshots({}, {})
        assert before == {}
        assert after == {}


@pytest.mark.django_db
class TestBuildAuditSnapshot:
    """Tests for build_audit_snapshot using a real Django model."""

    def test_snapshot_excludes_base_fields(self):
        from audit.models import AuditLog

        entry = AuditLog.objects.create(
            action="test",
            module="users",
        )
        snapshot = build_audit_snapshot(entry)
        assert "created_at" not in snapshot
        assert "updated_at" not in snapshot
        assert "action" in snapshot

    def test_snapshot_with_explicit_fields(self):
        from audit.models import AuditLog

        entry = AuditLog.objects.create(
            action="test",
            module="kpi",
            result="success",
        )
        snapshot = build_audit_snapshot(entry, fields=["action", "module"])
        assert set(snapshot.keys()) == {"action", "module"}
        assert snapshot["action"] == "test"
        assert snapshot["module"] == "kpi"

    def test_snapshot_with_exclude(self):
        from audit.models import AuditLog

        entry = AuditLog.objects.create(
            action="test",
            module="kpi",
        )
        snapshot = build_audit_snapshot(entry, exclude={"action"})
        assert "action" not in snapshot
        assert "module" in snapshot

    def test_sensitive_fields_excluded(self):
        """Fields containing 'password', 'token', 'secret' should be excluded."""
        from audit.diff import _is_sensitive

        assert _is_sensitive("password")
        assert _is_sensitive("auth_token")
        assert _is_sensitive("user_password_hash")
        assert _is_sensitive("secret_key")
        assert not _is_sensitive("username")
        assert not _is_sensitive("email")


@pytest.mark.django_db
class TestAuditLogServiceWithDiffs:
    """Smoke test: audit.services.log() persists data_before/data_after."""

    def test_log_with_data_before_after(self):
        from audit.models import AuditLog
        from audit.services import log

        entry = log(
            action="updated",
            module="kpi",
            data_before={"name": "old"},
            data_after={"name": "new"},
        )
        assert entry is not None
        assert entry.data_before == {"name": "old"}
        assert entry.data_after == {"name": "new"}

        refreshed = AuditLog.objects.get(pk=entry.pk)
        assert refreshed.data_before == {"name": "old"}
        assert refreshed.data_after == {"name": "new"}

    def test_log_without_diffs_defaults_to_empty(self):
        from audit.services import log

        entry = log(action="created", module="faq")
        assert entry is not None
        assert entry.data_before == {}
        assert entry.data_after == {}

    def test_log_create_with_data_after_only(self):
        from audit.services import log

        entry = log(
            action="created",
            module="topic",
            data_after={"name_en": "My Topic", "name_ar": "موضوعي"},
        )
        assert entry is not None
        assert entry.data_before == {}
        assert entry.data_after == {"name_en": "My Topic", "name_ar": "موضوعي"}

    def test_log_delete_with_data_before_only(self):
        from audit.services import log

        entry = log(
            action="deleted",
            module="dashboard",
            data_before={"id": "abc123", "name_en": "Old Dashboard"},
        )
        assert entry is not None
        assert entry.data_before == {"id": "abc123", "name_en": "Old Dashboard"}
        assert entry.data_after == {}
