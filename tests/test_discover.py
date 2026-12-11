def test_brands_page_loads(client):
    response = client.get("/brands")
    assert response.status_code == 200
    assert b"Explore Brands" in response.data
    assert b'data-page="brands"' in response.data


def test_categories_page_loads(client):
    response = client.get("/categories")
    assert response.status_code == 200
    assert b"All Categories" in response.data
    assert b'data-page="categories"' in response.data
    assert b'id="categoryFilters"' in response.data


def test_new_drops_page_loads(client):
    response = client.get("/new-drops")
    assert response.status_code == 200
    assert b"New Drops" in response.data
    assert b'data-page="new"' in response.data


def test_hot_page_loads(client):
    response = client.get("/hot")
    assert response.status_code == 200
    assert b"Hot!" in response.data
    assert b'data-page="hot"' in response.data


def test_discover_pages_load_discover_css(client):
    response = client.get("/new-drops")
    assert response.status_code == 200
    assert b"css/discover.css" in response.data


def test_discover_pages_load_discover_javascript(client):
    response = client.get("/new-drops")
    assert response.status_code == 200
    assert b"js/discover.js" in response.data


def test_brands_page_has_search_control(client):
    response = client.get("/brands")
    assert b'id="browseSearch"' in response.data


def test_categories_page_has_search_control(client):
    response = client.get("/categories")
    assert b'id="browseSearch"' in response.data


def test_new_drops_page_does_not_show_browse_search(client):
    response = client.get("/new-drops")
    assert b'id="browseSearch"' not in response.data


def test_hot_page_does_not_show_browse_search(client):
    response = client.get("/hot")
    assert b'id="browseSearch"' not in response.data
