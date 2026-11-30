from __future__ import annotations

import json
import logging

from bookshelf.logs import JsonFormatter


def _format(**extra: object) -> dict[str, object]:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, "hello %s", ("world",), None)
    for k, v in extra.items():
        setattr(record, k, v)
    result: dict[str, object] = json.loads(JsonFormatter().format(record))
    return result


def test_json_line_has_core_fields() -> None:
    out = _format(path="/x", status=200)
    assert out["msg"] == "hello world"
    assert out["level"] == "INFO"
    assert out["path"] == "/x"
    assert out["status"] == 200


def test_sensitive_extra_keys_are_redacted() -> None:
    out = _format(password="hunter2", session_key="abc", csrf_token="t", Authorization="b")
    assert out["password"] == "***"
    assert out["session_key"] == "***"
    assert out["csrf_token"] == "***"
    assert out["Authorization"] == "***"
    assert "hunter2" not in json.dumps(out)
