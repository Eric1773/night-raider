"""Control from the phone, with a made-up service that does what ntfy.sh does."""
import time
from types import SimpleNamespace

import pytest

from cocfarm import phone, web

CHANNEL = "night-raider-" + "a" * 22


def until(true, seconds=5):
    end = time.time() + seconds
    while not true():
        assert time.time() < end
        time.sleep(0.02)


NAMES = ["Raven", "Luna", "", "Go"]


@pytest.mark.parametrize("text, does, who", [
    ("status", "status", None), ("Status?", "status", None), ("how is it going", "status", None), ("Start", "start", None),
    ("STOP", "stop", None), ("stop now", "stop now", None), ("Stop 2", "stop", [2]), ("start 1 and 2", "start", [1, 2]),
    ("stop raven", "stop", [1]), ("Stop Raven and Luna now!", "stop now", [1, 2]), ("start 7", "start", []), ("starting Ravenna", "", None),
    ("hello", "", None), ("", "", None), ("start or stop?", "", None), ("help", "help", None)])
def test_understands_what_the_player_writes(text, does, who):
    assert phone.understand(text, NAMES[:3]) == (does, who)


def test_the_name_of_the_channel_cannot_be_guessed():
    made = {phone.new_channel() for _ in range(50)}
    assert len(made) == 50 and all(phone.clean(one) == one for one in made)
    assert phone.clean("night-raider-1") == phone.clean("https://ntfy.sh/other") == phone.clean(None) == phone.clean(5) == ""


def test_the_code_leads_to_the_channel():
    import cv2
    squares = phone.code(phone.address(CHANNEL))
    picture = cv2.resize(squares, None, fx=5, fy=5, interpolation=cv2.INTER_NEAREST)
    assert cv2.QRCodeDetector().detectAndDecode(picture)[0] == f"https://ntfy.sh/{CHANNEL}"


def test_hears_the_player_and_answers(service):
    service.add(CHANNEL, "start", ago=60)                   # from before the app was opened: too late
    line = phone.Phone(CHANNEL, pauses=(0.05,))
    until(lambda: line.connected)
    status, _ = web.request("POST", service.address, {"topic": CHANNEL, "message": "status"})
    assert status == 200
    until(lambda: not line.words.empty())
    assert line.heard() == ["status"] and line.heard() == []
    line.say("All is well.")
    [answer] = service.answers()
    assert (answer["title"], answer["message"]) == ("Night Raider", "All is well.")
    assert [(b["action"], b["body"], b["url"], b["method"]) for b in answer["actions"]] == [
        ("http", body, f"{service.address}/{CHANNEL}", "POST") for body in ("status", "stop", "start")]
    time.sleep(0.2)
    assert line.heard() == []                               # it does not take its own answer for an order
    line.end()


def test_goes_on_after_a_lost_connection(service):
    line = phone.Phone(CHANNEL, pauses=(0.3,))
    until(lambda: line.connected)
    service.add(CHANNEL, "status")
    until(lambda: not line.words.empty())
    service.drop()
    until(lambda: not line.connected)
    service.add(CHANNEL, "stop")                            # written while nobody listens
    until(lambda: line.connected)
    until(lambda: line.words.qsize() == 2)
    assert line.heard() == ["status", "stop"] and service.asked[1:] == ["m0"]
    line.end()


def test_an_old_message_does_not_count_even_if_the_clock_is_wrong(service):
    service.ahead = -3600                                   # the clock of this PC is an hour ahead
    line = phone.Phone(CHANNEL, pauses=(0.05,))
    until(lambda: line.connected)
    service.add(CHANNEL, "start", ago=phone.OLD + 60)
    service.add(CHANNEL, "stop")
    until(lambda: not line.words.empty())
    time.sleep(0.1)
    assert line.heard() == ["stop"]
    line.end()


def test_says_what_is_wrong_and_tries_again(service):
    service.refuse = 429
    line = phone.Phone(CHANNEL, pauses=(0.05, 0.1))
    line.say("Hello.")
    until(lambda: line.problem)
    assert "429" in line.problem and not line.connected
    service.refuse = 0
    until(lambda: line.connected)
    assert not line.problem and service.answers()[0]["message"] == "Hello."
    line.end()


def farm(name, mode="idle", **more):
    done = []
    session = SimpleNamespace(note=done.append, stop_after_battle=lambda yes: done.append(yes))
    return SimpleNamespace(name=name, title=f"{name}, level 90", mode=mode, farming=mode in ("starting", "running"), session=session, done=done,
                           aim=lambda: None, start=lambda: done.append("started"), stop=lambda: done.append("stopped"), says=lambda: "Not farming",
                           tells=lambda: "Farming, 40 attacks, 88.7 million loot", walls=lambda: "140 walls left at 4 million",
                           comes=lambda: "5 h 54 min left", results=lambda: {"an_hour": 44_350_000}, **more)


def test_does_what_the_player_writes():
    raven, luna = farms = [farm("Raven", "running"), farm("Luna")]
    assert phone.obey("status", farms).startswith(
        "1. Raven, level 90\nFarming, 40 attacks, 88.7 million loot, 44.4 million an hour.\n140 walls left at 4 million.\n5 h 54 min left.\n\n2. Luna")
    assert phone.obey("start luna", farms) == "2. Luna, level 90\nStarts now."
    assert luna.done == ["Your phone says: start.", "started"] and not raven.done
    assert phone.obey("stop", farms) == "1. Raven, level 90\nStops after the battle that is on.\n\n2. Luna, level 90\nNot farming."
    assert raven.done == ["Your phone says: stop after this battle.", True]
    assert phone.obey("stop now 1", farms).endswith("Stops now.") and raven.done[-1] == "stopped"
    assert phone.obey("stop 3", farms) == "There is no such account. 2 are open now."
    assert phone.obey("A report, please", farms, report=lambda: "Nothing.") == "Nothing."
    assert phone.obey("sell the village", farms) == phone.obey("", farms) == phone.HELP and len(raven.done) == 4
