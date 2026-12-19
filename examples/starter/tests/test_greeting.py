from src.greeting import greet


def test_greet_names_the_person():
    assert greet("Ada") == "Hello, Ada!"
