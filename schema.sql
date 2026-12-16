PRAGMA foreign_keys = ON;

CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL,
    age INTEGER
);

CREATE TABLE messages (
    id INTEGER PRIMARY KEY,
    sender_id INTEGER NOT NULL REFERENCES users(id),
    message TEXT NOT NULL,
    created_at TIMESTAMP NOT NULL DEFAULT current_timestamp
);

CREATE TABLE post_options (
    message_id INTEGER PRIMARY KEY REFERENCES messages(id),
    markdown INTEGER NOT NULL,
    edited INTEGER NOT NULL
);

CREATE TABLE replies (
    id INTEGER PRIMARY KEY,
    message_id INTEGER NOT NULL REFERENCES messages(id),
    sender_id INTEGER NOT NULL REFERENCES users(id),
    body TEXT NOT NULL
);

CREATE TABLE profiles (
    user_id INTEGER PRIMARY KEY REFERENCES users(id),
    bio TEXT NOT NULL
);

INSERT INTO users (username, password, age) VALUES
    ('quail', 'acorn', 19),
    ('wren', 'thistle', 21),
    ('finch', 'poppy', 18);

INSERT INTO messages (sender_id, message, created_at) VALUES
    (2, 'Olympic distance · Cape Town, South Africa: Practiced sighting in choppy water today. What helps you stay on line when the buoys are hard to see?', '2026-11-23 12:10:00'),
    (1, '70.3 · Oceanside, USA: First brick of the build done. I am practicing getting off the bike without going out too hard on the run.', '2026-11-23 12:25:00'),
    (3, 'Sprint · Yokohama, Japan: First triathlon next month! Which part of transition do you wish you had practiced before race day?', '2026-11-23 13:05:00');
