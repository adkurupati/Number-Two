from numbertwo.dwell import DwellTracker


def walk(path):
    dwell = DwellTracker(radius_px=40, min_s=8, max_s=90, lost_s=2)
    for t, position in path:
        dwell.update(t, position)
    dwell.finish()
    return dwell.spots


def stand(start, end, position):
    return [(t, position) for t in range(start, end + 1)]


def test_long_stop_is_a_spot():
    spots = walk(stand(0, 15, (100, 100)) + stand(16, 18, (400, 100)))
    assert len(spots) == 1
    assert (spots[0].x, spots[0].y, spots[0].seconds) == (100, 100, 15)


def test_sniffing_and_lying_down_are_not():
    assert walk(stand(0, 4, (100, 100))) == []
    assert walk(stand(0, 120, (100, 100))) == []


def test_losing_him_for_a_second_is_fine_but_longer_ends_the_stop():
    assert len(walk(stand(0, 5, (100, 100)) + [(6, None)] + stand(7, 12, (100, 100)))) == 1
    assert walk(stand(0, 5, (100, 100)) + stand(6, 10, None) + stand(11, 16, (100, 100))) == []
