"""
One field of data the framework does not control, with the type the reader needs (orchestrator/utils/fields.py;
DESIGN round 140): a missing field or one of another type reads as empty, and the value is read once.
"""

from orchestrator.utils.fields import dict_field, list_field


class Counting(dict):
    """A dict that counts its reads."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.reads = 0

    def get(self, key, default=None):
        self.reads += 1
        return super().get(key, default)


def test_a_list_field_is_the_list_or_a_new_empty_list():
    items = [1, 2]
    assert list_field({"items": items}, "items") is items
    assert list_field({}, "items") == []
    assert list_field({"items": "not a list"}, "items") == []
    assert list_field({"items": {"a": 1}}, "items") == []
    assert list_field({"items": None}, "items") == []
    first, second = list_field({}, "items"), list_field({}, "items")
    first.append(1)
    assert second == [], "each empty list is a new one"


def test_a_dict_field_is_the_dict_or_a_new_empty_dict():
    summary = {"ok": True}
    assert dict_field({"summary": summary}, "summary") is summary
    assert dict_field({}, "summary") == {}
    assert dict_field({"summary": ["not", "a", "dict"]}, "summary") == {}
    assert dict_field({0: {"x": 1}}, 0) == {"x": 1}, "any key, as dict.get takes it"


def test_the_field_is_read_once():
    data = Counting(summary={"ok": True}, items=[1])
    dict_field(data, "summary")
    list_field(data, "items")
    assert data.reads == 2
