"""Real addresses are messy. Nothing may be lost, and nothing may reach the AI."""

import pytest

import pii

# message, line1, landmark, and pieces the AI must never see
MESSY = [
    ("#45, 2nd cross, Indiranagar, opp metro station, 560038", "#45, 2nd cross, Indiranagar", "metro station", ["45", "Indiranagar"]),
    ("H.No 8-2-293, Road No 10, Banjara Hills, Hyderabad 500034, beside KFC", "H No 8-2-293, Road No 10, Banjara Hills, Hyderabad", "KFC", ["8-2-293", "KFC"]),
    ("C/O Ramesh Kumar, Village Rampur, Post Bishanpur, 845401", "C/O Ramesh Kumar, Village Rampur, Post Bishanpur", None, ["Ramesh", "Rampur"]),
    ("எண் 12, காந்தி தெரு, மதுரை 625001, பேருந்து நிலையம் அருகில்", "எண் 12, காந்தி தெரு, மதுரை", "பேருந்து நிலையம்", ["12", "காந்தி"]),
    ("flat 12 sunrise apartments andheri east mumbai 400069 near metro", "flat 12 sunrise apartments andheri east mumbai", "metro", ["12", "sunrise"]),
    ("mera naya address hai 221 MG Road Pune 411001 SBI bank ke paas", "221 MG Road Pune", "SBI bank", ["221", "SBI"]),
    ("wrong address, correct one is 14/3 Lake View Road, Kolkata - 700029, landmark Lake Kali Bari", "14/3 Lake View Road, Kolkata", "Lake Kali Bari", ["14/3"]),
    ("Flat 9 Lake Road near City Mall please come tomorrow, 560003", "Flat 9 Lake Road", "City Mall", ["Lake", "City Mall"]),
    ("12 Park Street 700016 kal shaam ko bhej dena", "12 Park Street", None, ["12", "Park"]),
]


@pytest.mark.parametrize("text, line1, landmark, secret", MESSY)
def test_messy_address_is_read_whole_and_hidden_from_the_ai(text, line1, landmark, secret):
    found = pii.read_address(text)
    assert (found.get("line1"), found.get("landmark")) == (line1, landmark)
    assert len(found["pincode"]) == 6
    seen_by_ai = pii.mask(text)
    assert not [piece for piece in secret + [found["pincode"]] if piece in seen_by_ai]


@pytest.mark.parametrize("text", [
    "kal shaam ko 6 baje aana", "come on 28/12 after 5", "my pincode is 560038",
    "deliver after 6, pincode 560038", "I am not at home tomorrow",
    "my wife already bought from shop, no need now", "the door was locked, nobody was in the house",
    "card payment possible at door?", "main road par khada tha, koi nahi aaya",
])
def test_ordinary_words_are_not_an_address(text):
    assert "line1" not in pii.read_address(text)


def test_a_house_number_inside_a_sentence_is_hidden():
    for text in ("i live in flat 302 come tomorrow", "please come to 3rd floor tomorrow", "house no 45 kal aana"):
        assert not any(number in pii.mask(text) for number in ("302", "3rd", "45")), pii.mask(text)


def test_ordinary_words_reach_the_ai_unchanged():
    text = "my wife already bought from shop, no need now"
    assert pii.mask(text) == text
