# Handoff Board

A message board for fictional campus volunteers. Members share what's ready, what is blocked, and who can help. All sample accounts and updates are fictional.

**Public demo:** Not deployed yet. **Local demo:** http://127.0.0.1:8000/

## Run locally

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python db_create.py
python -m uvicorn app:app --reload
```

Open `http://127.0.0.1:8000/`. Use an invented password; this course demo follows the backend lesson's plaintext SQLite example and is not production authentication.

## Demo checklist

1. Sign up with a fresh username, log in, post a note, and log out. The public Home feed keeps all top-level posts newest first.
2. **Search (5 points):** search `bike rack`, then search for something that doesn't exist. The `search` function sends `%term%` to a `LIKE ?` placeholder; it doesn't insert user text into the SQL statement.
3. **Replies (5 points):** reply under a post as a signed-in account. A reply is stored in `replies` with the parent post's ID; it never gets a separate Home article.
4. **Edit/delete (5 points):** change your own post and look for `Edited`, then delete it. The write query requires both the post ID and your session's user ID.
5. **Extras (up to 4 points total):** click an author's profile and edit your own description; open **Browse by page** and walk through all three pages; write `### Update`, `*draft*`, `[Campus map](https://example.com)`, and backtick-wrapped code in a post with **Format as Markdown** checked. The formatter renders Markdown but shows raw HTML as text.

Keep the **Home** and **Browse by page** views separate: Home meets the assignment's all-posts requirement, while Browse uses `LIMIT`/`OFFSET` and a unique ID tie-breaker for posts with the same timestamp. New posts between page requests may shift offsets; demo with no writes between page clicks.

## Test and show a bug

```sh
python -m pytest
python -m pytest
```

Tests create their own SQLite database under `tmp_path`; they don't touch `social.db`. To show a caught bug, open `save_message` in `app.py` and change only the `INSERT INTO messages` arguments from `(user_id, message)` to `(user_id, "wrong message")`. Run `python -m pytest -q test_board.py::test_signed_in_member_can_post` and watch it fail. Restore `(user_id, message)` and run the same command to show it pass. Keep this change local.

## Demo data and Render

A fresh `social.db` gets 101 fictional posts (three handoffs plus 98 numbered examples), so Browse shows 50, 50, and 1 post. If an old local DB has fewer posts, stop the server, move `social.db` to a backup filename you don't already use, and run `python db_create.py` again. Restarting without moving the file preserves existing data. On Render Free, the samples regenerate if the SQLite file is discarded; create a new disposable account for the demo if needed.

Use the [course deployment guide](https://csci40.rtealwitter.com/projects/05_twitter_clone/deployment.html). Select the `final-project` branch and Free Python service. Build: `python -m pip install -r requirements.txt`. Start: `python -m uvicorn app:app --host 0.0.0.0 --port $PORT`. The repo selects Python 3.12 for Render. Before publishing, confirm the course's expectations for demo-only passwords. After deployment, replace the public-demo text above with the real HTTPS URL, verify the deployed commit matches Gradescope, and check signup, login, posting, and logout with the local app stopped.

Course references: [Backend](https://csci40.rtealwitter.com/backend/reading.html), [SQL](https://csci40.rtealwitter.com/sql/reading.html), [Website Testing](https://csci40.rtealwitter.com/security/reading.html), and the [Final Project rubric](https://csci40.rtealwitter.com/projects/05_twitter_clone/project.html). The rubric expressly allows a Markdown library.
