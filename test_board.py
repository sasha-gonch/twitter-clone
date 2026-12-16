import re
from fastapi.testclient import TestClient
from app import create_app


def login(client, username="quail", password="acorn"):
    return client.post("/login", data={"username": username, "password": password})


def publish(client, text, markdown=False):
    data = {"message": text}
    if markdown:
        data["markdown"] = "yes"
    return client.post("/create_message", data=data, follow_redirects=False)


def test_signed_in_member_can_post(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        response = client.post("/create_user", data={
            "username": "mapvolunteer", "password": "demo-only", "confirm": "demo-only"
        })
        assert response.status_code == 200
        login(client, "mapvolunteer", "demo-only")
        assert client.get("/create_message").status_code == 200
        assert publish(client, 'What\'s the plan for "Friday"?').status_code == 303
        page = client.get("/").text
        assert "What&#39;s the plan for &#34;Friday&#34;?" in page
        assert "@mapvolunteer" in page
        assert '<time datetime=' in page


def test_visitor_and_signed_out_member_cannot_post(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        assert client.get("/create_message", follow_redirects=False).status_code in (303, 403)
        assert publish(client, "Visitor post must not appear").status_code == 403
        login(client)
        client.get("/logout")
        assert publish(client, "Logged-out post must not appear").status_code == 403
        assert "must not appear" not in client.get("/").text


def test_blank_post_is_rejected(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        login(client)
        assert publish(client, "  ").status_code == 400


def test_credentials_treat_sql_metacharacters_as_text(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        rejected = [
            {"username": "quail' --", "password": "wrong"},
            {"username": "quail", "password": "' OR '1'='1"},
        ]
        for credentials in rejected:
            assert client.post("/login", data=credentials).status_code == 400
        assert 'href="/logout"' not in client.get("/").text
        assert login(client).status_code == 200
        assert 'href="/logout"' in client.get("/").text


def test_posts_survive_app_restart(tmp_path):
    path = tmp_path / "test.db"
    with TestClient(create_app(path)) as client:
        login(client)
        assert publish(client, "Map revision survives restart").status_code == 303
    with TestClient(create_app(path)) as client:
        assert "Map revision survives restart" in client.get("/").text


def message_ids(html):
    return re.findall(r'data-message-id="(\d+)"', html)


def test_unrecognized_ids_are_rejected(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        login(client)
        for value in ("not-a-number", "999999999999999999999", "-999999999999999999999"):
            assert client.get("/edit", params={"id": value}).status_code == 403
            assert client.get("/profile", params={"id": value}).status_code == 404
            assert client.post("/reply", data={"id": value, "reply": "Hello"}).status_code == 404


def test_search_matches_only_post_text(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        login(client)
        publish(client, "Bike rack map ready")
        publish(client, "Community garden checklist")
        result = client.get("/search", params={"q": "rack"})
        assert "Bike rack map ready" in result.text
        assert "Community garden checklist" not in result.text
        assert "No matching posts" in client.get("/search", params={"q": "zqx"}).text


def test_reply_stays_with_parent(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        ids_before = message_ids(client.get("/").text)
        message_id = ids_before[0]
        assert client.post("/reply", data={"id": message_id, "reply": "Not signed in"}).status_code == 403
        login(client)
        assert client.post("/reply", data={"id": message_id, "reply": "I can review that"},
                           follow_redirects=False).status_code == 303
        html = client.get("/").text
        parent = html.split(f'data-message-id="{message_id}"', 1)[1].split("</article>", 1)[0]
        assert "I can review that" in parent
        assert message_ids(html) == ids_before


def test_owner_can_edit_and_delete_but_other_member_cannot(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        login(client)
        publish(client, "Original handoff")
        message_id = message_ids(client.get("/").text)[0]
        client.get("/logout")
        login(client, "wren", "thistle")
        assert client.get("/edit", params={"id": message_id}).status_code == 403
        assert client.post("/edit", data={"id": message_id, "message": "Not the owner"}).status_code == 403
        assert client.post("/delete", data={"id": message_id}).status_code == 403
        client.post("/reply", data={"id": message_id, "reply": "Reply to removed post"})
        client.get("/logout")
        login(client)
        assert client.get("/edit", params={"id": message_id}).status_code == 200
        assert client.post("/edit", data={"id": message_id, "message": "Revised handoff"},
                           follow_redirects=False).status_code == 303
        assert "Revised handoff" in client.get("/").text
        assert "Edited" in client.get("/").text
        assert client.post("/delete", data={"id": message_id}, follow_redirects=False).status_code == 303
        publish(client, "Replacement post")
        page = client.get("/").text
        assert "Revised handoff" not in page
        assert "Reply to removed post" not in page
        assert "Edited" not in page


def test_only_profile_owner_can_edit_bio(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        assert 'href="/profile?id=1"' in client.get("/").text
        login(client, "wren", "thistle")
        assert client.post("/profile", data={"id": "1", "bio": "Not mine"}).status_code == 403
        client.get("/logout")
        login(client)
        publish(client, "Quail's current work")
        assert client.post("/profile", data={"id": "1", "bio": "I review campus maps."}).status_code == 200
        page = client.get("/profile", params={"id": "1"}).text
        assert "I review campus maps." in page
        assert "current work" in page
        assert "Not mine" not in page


def test_pagination_shows_every_post_once(tmp_path):
    with TestClient(create_app(tmp_path / "test.db", demo_pages=True)) as client:
        pages = [client.get("/pages", params={"page": n}).text for n in (1, 2, 3)]
        first, second, third = [message_ids(html) for html in pages]
        assert len(first) == len(second) == 50
        assert len(third) >= 1
        assert first + second + third == message_ids(client.get("/").text)
        assert len(set(first + second + third)) == len(first + second + third)
        assert "Previous" not in pages[0] and "Next" in pages[0]
        assert "Previous" in pages[2] and "Next" not in pages[2]


def test_markdown_formats_posts_but_never_runs_raw_html(tmp_path):
    with TestClient(create_app(tmp_path / "test.db")) as client:
        login(client)
        text = "### Review\n\n*draft* [map](https://example.com) `ready`\n\n<b>literal</b>"
        assert publish(client, text, markdown=True).status_code == 303
        html = client.get("/").text
        assert "<h3>Review</h3>" in html
        assert "<em>draft</em>" in html
        assert '<a href="https://example.com">map</a>' in html
        assert "<code>ready</code>" in html
        assert "&lt;b&gt;literal&lt;/b&gt;" in html
        assert "<b>literal</b>" not in html
