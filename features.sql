-- Separate tables let the final project open a database from the original lab.
CREATE TABLE IF NOT EXISTS post_options (
    message_id INTEGER PRIMARY KEY REFERENCES messages(id),
    markdown INTEGER NOT NULL,
    edited INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS replies (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    sender_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    bio TEXT NOT NULL
);
