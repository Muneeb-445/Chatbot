from pathlib import Path

from app.core.config import BACKEND_DIR, get_settings
from app.integrations import file_storage


def test_saves_under_a_relative_key_and_deletes(isolated_db):
    key = file_storage.save(7, "report.pdf", b"data")

    assert key.startswith("7/") and key.endswith("_report.pdf")
    path = file_storage.resolve(key)
    assert path.parent == Path(get_settings().UPLOAD_DIR) / "7"
    assert path.read_bytes() == b"data"

    file_storage.delete(key)
    assert not path.exists()


def test_absolute_paths_from_older_uploads_still_resolve(isolated_db, tmp_path):
    old_file = tmp_path / "old.pdf"
    old_file.write_bytes(b"old")

    assert file_storage.resolve(str(old_file)) == old_file
    file_storage.delete(str(old_file))
    assert not old_file.exists()


def test_backend_relative_paths_from_oldest_uploads_still_resolve(isolated_db):
    expected = BACKEND_DIR / "data" / "uploads" / "1" / "old.pdf"

    assert file_storage.resolve("data/uploads/1/old.pdf") == expected
