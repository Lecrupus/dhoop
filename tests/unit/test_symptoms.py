import pytest

from dhoop.symptoms import find_symptoms


@pytest.mark.parametrize("text,expected", [
    ("सीने में दर्द हो रहा है", ["chest_pain"]),
    ("saans phool rahi hai", ["breathless"]),
    ("दाएँ हाथ में सुन्नपन है, एक तरफ कमज़ोरी", ["one_side_weak"]),
    ("सिर में बहुत तेज़ दर्द है", ["severe_headache"]),
    ("आँखों के आगे अंधेरा आ गया", ["vision_loss"]),
    ("आज ठीक लग रहा है, ठंड बहुत है", []),
])
def test_find_symptoms(text, expected):
    assert find_symptoms(text) == expected
