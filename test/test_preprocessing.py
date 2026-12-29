import pytest
from src.preprocessing import TextProcessor

@pytest.fixture
def processor():
    return TextProcessor({
        "skip_substrings": ["реклама"],
        "rm_substrings": ["Подписывайтесь на канал"],
        "obscene_substrings": []
    })

@pytest.mark.parametrize("text, expected", [
    ("Новости рынка 😊", "Новости рынка"),
    ("Новости рынка https://example.com", "Новости рынка"),
    ("Новости рынка @channel", "Новости рынка"),
    ("  Новости   рынка  ", "Новости рынка"),
    ("Рост на 10 процентов.", "Рост на 10%."),
    ("", ""),
    ("Реклама нового продукта", ""),
    ("Новости рынка. Подписывайтесь на канал", "Новости рынка.")
])
def test_clean(processor, text, expected):
    assert processor.clean(text) == expected