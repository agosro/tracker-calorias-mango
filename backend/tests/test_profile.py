URL = "/api/profile/preferences"


def test_the_theme_is_cream_until_one_is_chosen(client):
    assert client.get(URL).json() == {"theme": "cream"}


def test_the_chosen_theme_is_kept(client):
    assert client.put(URL, json={"theme": "green"}).status_code == 200
    assert client.get(URL).json() == {"theme": "green"}

    client.put(URL, json={"theme": "cream"})
    assert client.get(URL).json() == {"theme": "cream"}


def test_an_unknown_theme_is_rejected(client):
    assert client.put(URL, json={"theme": "fucsia"}).status_code == 422
    assert client.get(URL).json() == {"theme": "cream"}
