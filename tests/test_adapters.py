from numbertwo.adapters import DoorAdapter


def test_plain_text():
    door = DoorAdapter(["open", "on"], ["closed", "off"])
    assert door.read(b"OPEN") == "open"
    assert door.read(b"off") == "closed"


def test_json_and_nested_json():
    assert DoorAdapter([False], [True], "contact").read(b'{"contact": false}') == "open"
    assert DoorAdapter([False], [True], "contact").read(b'{"contact": true}') == "closed"
    assert DoorAdapter(json_key="door.state").read(b'{"door": {"state": "open"}}') == "open"


def test_unrelated_messages_are_not_the_door():
    door = DoorAdapter([False], [True], "contact")
    assert door.read(b'{"battery": 90}') is None
    assert door.read(b"not json") is None


def test_esp32_only_ever_sends_open():
    door = DoorAdapter()
    assert door.just_opened(b"open")
    assert door.just_opened(b"open")


def test_repeated_open_counts_once():
    door = DoorAdapter([False], [True], "contact")
    messages = [b'{"contact": true}', b'{"contact": false}', b'{"contact": false}',
                b'{"battery": 90}', b'{"contact": false}', b'{"contact": true}',
                b'{"contact": false}']
    assert [door.just_opened(m) for m in messages] == [
        False, True, False, False, False, False, True]


def test_sensor_dropping_offline_is_not_the_door_closing():
    door = DoorAdapter()
    messages = [b"closed", b"open", b"unavailable", b"open", b"closed", b"open"]
    assert [door.just_opened(m) for m in messages] == [False, True, False, False, False, True]
