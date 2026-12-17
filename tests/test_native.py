import os

import pytest

from scripts.db import Config
from scripts.validate import run


@pytest.mark.skipif(
    os.environ.get("PARTSOPS_NATIVE_TEST") != "1",
    reason="opt-in; dedicated MySQL 8.4 instance required",
)
def test_native_mysql_end_to_end(tmp_path):
    report = run(Config.from_env(), tmp_path, 50000)
    assert report["summary"]["passed"] == report["summary"]["total"]
    assert report["summary"]["total"] >= 25
    assert (tmp_path / "native-backup.sql.gz").is_file()
