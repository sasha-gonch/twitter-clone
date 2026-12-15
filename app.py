"""Server setup is supplied. Add your routes inside create_app."""
from contextlib import asynccontextmanager, contextmanager
from datetime import datetime
from pathlib import Path
import os
import secrets
import sqlite3
from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markdown_it import MarkdownIt
from db_create import initialize_database

HERE = Path(__file__).resolve().parent
# SQLite INTEGER values are signed 64-bit numbers.
MAX_SQLITE_ID = 2 ** 63 - 1


@contextmanager
def connect(request):
    """Use with connect(request) as db to save changes and close the connection."""
    connection = sqlite3.connect(request.app.state.database_path)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def create_app(database_path="social.db", demo_pages=False):
    # Initialization waits until the server or TestClient starts this app.
    # Importing this module does not open the normal database.
    @asynccontextmanager
    async def lifespan(app):
        initialize_database(app.state.database_path, demo_pages)
        yield

    app = FastAPI(lifespan=lifespan)
    app.state.database_path = Path(database_path).resolve()
    app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
    templates = Jinja2Templates(directory=HERE / "templates")
    # The final-project rubric allows a Markdown library. Raw HTML stays text.
    markdown = MarkdownIt("commonmark", {"html": False})
    templates.env.filters["render_markdown"] = markdown.render
    sessions = {}

    def signed_in_user(request):
        return sessions.get(request.cookies.get("session"))

    def secure_cookie(request):
        # Render terminates HTTPS before forwarding the request to the app.
        return os.getenv("RENDER") == "true" or request.url.scheme == "https"

    def page(request, name, context=None, status_code=200):
        if context is None:
            context = {}
        context["user_id"] = signed_in_user(request)
        context["signed_in"] = context["user_id"] is not None
        return templates.TemplateResponse(request, name, context, status_code=status_code)

    def error_page(request, message, status_code):
        return page(request, "error.html", {"error": message}, status_code)

    def read_id(value):
        try:
            number = int(value)
        except ValueError:
            return None
        if 1 <= number <= MAX_SQLITE_ID:
            return number
        return None

    def owns_post(db, message_id, user_id):
        return db.execute("SELECT id FROM messages WHERE id = ? AND sender_id = ?",
                          (message_id, user_id)).fetchone() is not None

    @app.get("/health")
    def health():
        return {"status": "ready"}

    def readable_time(value):
        """Turn '2026-11-23 13:05:00' into 'Nov 23, 2026 at 1:05 PM'."""
        moment = datetime.fromisoformat(str(value))
        hour = moment.strftime("%I").lstrip("0")
        return f"{moment:%b} {moment.day}, {moment:%Y} at {hour}:{moment:%M %p}"

    def iso_time(value):
        """Turn '2026-11-23 13:05:00' into '2026-11-23T13:05:00'."""
        return datetime.fromisoformat(str(value)).isoformat()

    templates.env.filters["readable_time"] = readable_time
    templates.env.filters["iso_time"] = iso_time

    # These two SQL fragments are constant. All values go through placeholders.
    feed_columns = """
        SELECT messages.id, messages.sender_id, messages.message, messages.created_at,
               users.username, users.age, post_options.markdown, post_options.edited
        FROM messages
        JOIN users ON messages.sender_id = users.id
        LEFT JOIN post_options ON messages.id = post_options.message_id
    """
    newest_first = " ORDER BY messages.created_at DESC, messages.id DESC "

    def find_replies(db):
        replies = {}
        rows = db.execute("""
            SELECT replies.message_id, replies.sender_id, replies.body, users.username
            FROM replies JOIN users ON replies.sender_id = users.id
            ORDER BY replies.id
        """).fetchall()
        for row in rows:
            message_id = row["message_id"]
            if message_id not in replies:
                replies[message_id] = []
            replies[message_id].append(row)
        return replies

    @app.get("/")
    def index(request: Request):
        with connect(request) as db:
            messages = db.execute(feed_columns + newest_first).fetchall()
            replies = find_replies(db)
        return page(request, "index.html", {"messages": messages, "replies": replies, "heading": "Home"})

    @app.get("/search")
    def search(request: Request):
        term = request.query_params.get("q", "").strip()
        with connect(request) as db:
            messages = []
            if term:
                messages = db.execute("""
                    SELECT messages.id, messages.sender_id, messages.message, messages.created_at,
                           users.username, users.age, post_options.markdown, post_options.edited
                    FROM messages
                    JOIN users ON messages.sender_id = users.id
                    LEFT JOIN post_options ON messages.id = post_options.message_id
                    WHERE messages.message LIKE ?
                    ORDER BY messages.created_at DESC, messages.id DESC
                """, ("%" + term + "%",)).fetchall()
            replies = find_replies(db)
        return page(request, "index.html", {
            "messages": messages, "replies": replies, "heading": "Search", "q": term
        })

    @app.get("/pages")
    def paginated_feed(request: Request):
        try:
            number = int(request.query_params.get("page", "1"))
        except ValueError:
            number = 0
        with connect(request) as db:
            total = db.execute("SELECT COUNT(*) FROM messages").fetchone()[0]
            last_page = max(1, (total + 49) // 50)
            if not 1 <= number <= last_page:
                return error_page(request, "Page not found.", 404)
            messages = db.execute(feed_columns + newest_first + " LIMIT 50 OFFSET ?",
                                  ((number - 1) * 50,)).fetchall()
            replies = find_replies(db)
        return page(request, "index.html", {
            "messages": messages, "replies": replies, "heading": "Browse by page",
            "number": number, "last_page": last_page,
        })

    @app.get("/login")
    def login(request: Request):
        return page(request, "login.html")

    @app.post("/login")
    def check_login(request: Request, username: str = Form(""), password: str = Form("")):
        with connect(request) as db:
            user = db.execute(
                "SELECT id FROM users WHERE username = ? AND password = ?",
                (username.strip(), password),
            ).fetchone()
        if user is None:
            return page(request, "login.html", {"error": "Incorrect username or password."}, 400)

        old_token = request.cookies.get("session")
        if old_token in sessions:
            del sessions[old_token]
        token = secrets.token_urlsafe(32)
        sessions[token] = user["id"]
        response = RedirectResponse("/", status_code=303)
        response.set_cookie("session", token, httponly=True, samesite="lax", secure=secure_cookie(request))
        return response

    @app.get("/logout")
    def logout(request: Request):
        token = request.cookies.get("session")
        if token in sessions:
            del sessions[token]
        response = RedirectResponse("/", status_code=303)
        response.delete_cookie("session", httponly=True, samesite="lax", secure=secure_cookie(request))
        return response

    @app.get("/create_message")
    def create_message(request: Request):
        if signed_in_user(request) is None:
            return RedirectResponse("/login", status_code=303)
        return page(request, "create_message.html")

    @app.post("/create_message")
    def save_message(request: Request, message: str = Form(""), markdown: str = Form("")):
        user_id = signed_in_user(request)
        if user_id is None:
            return page(request, "login.html", {"error": "Log in to post."}, 403)
        if not message.strip():
            return page(request, "create_message.html", {"error": "Write a message first."}, 400)
        with connect(request) as db:
            cursor = db.execute("INSERT INTO messages (sender_id, message) VALUES (?, ?)", (user_id, message))
            if markdown == "yes":
                db.execute("INSERT INTO post_options VALUES (?, 1, 0)", (cursor.lastrowid,))
        return RedirectResponse("/", status_code=303)

    @app.post("/reply")
    def reply_to_message(request: Request, id: str = Form(""), reply: str = Form("")):
        message_id = read_id(id)
        user_id = signed_in_user(request)
        if user_id is None:
            return error_page(request, "Log in to reply.", 403)
        if not reply.strip():
            return error_page(request, "Write a reply first.", 400)
        if message_id is None:
            return error_page(request, "Post not found.", 404)
        try:
            with connect(request) as db:
                db.execute("INSERT INTO replies (message_id, sender_id, body) VALUES (?, ?, ?)",
                           (message_id, user_id, reply))
        except sqlite3.IntegrityError:
            return error_page(request, "Post not found.", 404)
        return RedirectResponse(f"/#post-{message_id}", status_code=303)

    @app.get("/edit")
    def edit_message(request: Request):
        message_id = read_id(request.query_params.get("id", ""))
        with connect(request) as db:
            message = db.execute("""
                SELECT messages.id, messages.message, post_options.markdown
                FROM messages LEFT JOIN post_options ON messages.id = post_options.message_id
                WHERE messages.id = ? AND messages.sender_id = ?
            """, (message_id, signed_in_user(request))).fetchone()
        if message is None:
            return error_page(request, "You can only edit your own posts.", 403)
        return page(request, "create_message.html", {"edit": message})

    @app.post("/edit")
    def save_edit(request: Request, id: str = Form(""), message: str = Form(""), markdown: str = Form("")):
        message_id = read_id(id)
        user_id = signed_in_user(request)
        if user_id is None:
            return error_page(request, "Log in to edit.", 403)
        if not message.strip():
            return error_page(request, "Write a message first.", 400)
        with connect(request) as db:
            if not owns_post(db, message_id, user_id):
                return error_page(request, "You can only edit your own posts.", 403)
            db.execute("UPDATE messages SET message = ? WHERE id = ? AND sender_id = ?",
                       (message, message_id, user_id))
            db.execute("DELETE FROM post_options WHERE message_id = ?", (message_id,))
            db.execute("INSERT INTO post_options VALUES (?, ?, 1)", (message_id, markdown == "yes"))
        return RedirectResponse(f"/#post-{message_id}", status_code=303)

    @app.post("/delete")
    def delete_message(request: Request, id: str = Form("")):
        message_id = read_id(id)
        user_id = signed_in_user(request)
        with connect(request) as db:
            if not owns_post(db, message_id, user_id):
                return error_page(request, "You can only delete your own posts.", 403)
            db.execute("DELETE FROM replies WHERE message_id = ?", (message_id,))
            db.execute("DELETE FROM post_options WHERE message_id = ?", (message_id,))
            db.execute("DELETE FROM messages WHERE id = ? AND sender_id = ?", (message_id, user_id))
        return RedirectResponse("/", status_code=303)

    @app.get("/profile")
    def show_profile(request: Request):
        user_id = read_id(request.query_params.get("id", ""))
        with connect(request) as db:
            profile = db.execute("""
                SELECT users.id, users.username, profiles.bio
                FROM users LEFT JOIN profiles ON users.id = profiles.user_id WHERE users.id = ?
            """, (user_id,)).fetchone()
            if profile is None:
                return error_page(request, "Profile not found.", 404)
            messages = db.execute(feed_columns + " WHERE messages.sender_id = ? " + newest_first + " LIMIT 10",
                                  (user_id,)).fetchall()
            replies = find_replies(db)
        return page(request, "index.html", {
            "heading": "Profile", "profile": profile, "messages": messages, "replies": replies
        })

    @app.post("/profile")
    def save_profile(request: Request, id: str = Form(""), bio: str = Form("")):
        user_id = read_id(id)
        if user_id is None or signed_in_user(request) != user_id:
            return error_page(request, "You can only edit your own profile.", 403)
        if len(bio) > 200:
            return error_page(request, "Keep your description to 200 characters.", 400)
        with connect(request) as db:
            db.execute("DELETE FROM profiles WHERE user_id = ?", (user_id,))
            db.execute("INSERT INTO profiles VALUES (?, ?)", (user_id, bio.strip()))
        return RedirectResponse(f"/profile?id={user_id}", status_code=303)

    @app.get("/create_user")
    def create_user(request: Request):
        return page(request, "create_user.html")

    @app.post("/create_user")
    def save_user(
        request: Request, username: str = Form(""), password: str = Form(""),
        confirm: str = Form("")
    ):
        username = username.strip()
        if not username or not password:
            return page(request, "create_user.html", {"error": "Enter a username and password."}, 400)
        if password != confirm:
            return page(request, "create_user.html", {"error": "Passwords do not match."}, 400)
        try:
            with connect(request) as db:
                db.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
        except sqlite3.IntegrityError:
            return page(request, "create_user.html", {"error": "Username is already taken."}, 400)
        return RedirectResponse("/login", status_code=303)

    return app


app = create_app(demo_pages=True)
