"""Unit tests for the message handler — no Postgres, no SQS."""
from unittest.mock import MagicMock, patch

import worker


def test_handle_message_inserts_name_and_key():
    fake_conn = MagicMock()
    fake_cur = fake_conn.__enter__.return_value.cursor.return_value.__enter__.return_value
    with patch.object(worker.psycopg2, "connect", return_value=fake_conn):
        worker.handle_message({"name": "bob", "s3_key": "images/abc.png"})
    sql, params = fake_cur.execute.call_args.args
    assert "INSERT INTO images" in sql
    assert params == ("bob", "images/abc.png")
