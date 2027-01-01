from pathlib import Path

import pytest

from wallcycle.images import scan
from wallcycle.library import Library, Sequence


def test_scan_validate_duplicates_and_formats(images):
    folder = Path(images[0]).parent
    (folder / "损坏.png").write_bytes(b"bad")
    (folder / "readme.txt").write_text("not an image")
    assert scan([folder, images[0]], [images[-1]]) == (images[:-1], 1, 2)
    assert scan([folder / "gone.bmp"], []) == ([], 1, 0)


def test_add_limit_move_remove_persist(images, tmp_path):
    lib = Library()
    assert lib.add(images[:6]) == images[:6]
    assert lib.add(images[:6]) == []
    lib.set_count(4)
    lib.chosen.remove(images[0])
    lib.set_count(5)
    assert lib.playlist == images[:5]
    lib.add(images[-2:])
    assert lib.playlist == images[:5]
    lib.move(0, 4)
    lib.current = images[3]
    lib.remove([images[3], images[6]])
    assert lib.current == ""
    assert lib.playlist == [images[1], images[2], images[4], images[0]]
    assert all(Path(path).is_file() for path in images)
    lib.shuffle = True
    lib.amount, lib.unit = 5, 1
    dest = tmp_path / "settings" / "library.json"
    lib.save(dest)
    assert Library.load(dest) == lib
    assert lib.seconds == 300
    lib.set_count(-10)
    assert lib.playlist == []
    lib.set_count(999)
    assert lib.playlist == lib.paths


def test_invalid_configuration_is_preserved(tmp_path):
    dest = tmp_path / "library.json"
    dest.write_text("truncated")
    with pytest.raises(ValueError):
        Library.load(dest)
    assert dest.read_text() == "truncated"


def test_order_and_shuffle():
    queue = Sequence()
    paths = list("ABCDE")
    assert queue.step(paths, "A", -1, False) == "E"
    assert queue.step(paths, "E", 1, False) == "A"
    played = ["A"]
    for _ in range(49):
        played.append(queue.step(paths, played[-1], 1, True))
    for start in range(0, len(played), 5):
        assert set(played[start:start+5]) == set(paths)
    assert all(a != b for a, b in zip(played, played[1:]))
    assert queue.step(paths, played[-1], -1, True) == played[-2]
    assert queue.step(paths, played[-2], 1, True) == played[-1]
