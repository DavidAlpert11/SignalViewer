"""C1: a .dbc opened by itself is told what it is for - open the CAN log; the .dbc beside it is used by itself
("Unsupported file type (.dbc)" said the opposite)."""
import pytest

from app.filecheck import LoadError, check_file


def test_a_dbc_alone_says_to_open_its_log(tmp_path):
    p = tmp_path / "vehicle.dbc"
    p.write_bytes(b'VERSION ""\n')
    with pytest.raises(LoadError) as e:
        check_file(str(p))
    assert e.value.code == "dbc" and "open the log itself" in str(e.value)
    q = tmp_path / "x.xyz"
    q.write_bytes(b"1")
    with pytest.raises(LoadError) as e:
        check_file(str(q))
    assert e.value.code == "unsupported"
