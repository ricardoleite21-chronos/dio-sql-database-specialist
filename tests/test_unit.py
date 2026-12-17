from pathlib import Path

import pytest

from scripts.db import Config, _cnf_value, client_options, identifier
from scripts.validate import digest


@pytest.mark.parametrize("bad", ["a.b", "a;DROP", "a-b", "", "5schema", "a" * 65])
def test_invalid_identifiers(bad):
    with pytest.raises(ValueError):
        identifier(bad)


def test_identifier_and_hash():
    assert identifier("partsops_123") == "`partsops_123`"
    assert digest([(1, "a")]) == digest([(1, "a")])
    assert digest([(1, "a")]) != digest([(1, "b")])


def test_safe_options():
    config = Config("127.0.0.1", 3306, "root", 'a"b\\c', "mysql", "mysqldump")
    with client_options(config) as opt:
        path = Path(opt.split("=", 1)[1])
        text = path.read_text()
        assert "protocol=" in text and 'password="a\\"b\\\\c"' in text
        assert path.stat().st_mode & 0o777 == 0o600
    assert not path.exists()
    with pytest.raises(ValueError):
        _cnf_value("bad\nvalue")
