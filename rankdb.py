import sqlite3

conn = sqlite3.connect(
    "rankbot.db",
    check_same_thread=False
)

cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS lists(
 id INTEGER PRIMARY KEY,
 name TEXT UNIQUE,
 creator_id TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS items(
 id INTEGER PRIMARY KEY,
 list_id INTEGER,
 name TEXT,
 UNIQUE(list_id, name),
 FOREIGN KEY(list_id) REFERENCES lists(id)
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS rankings(
 user_id TEXT,
 list_id INTEGER,
 item_id INTEGER,
 position INTEGER,
 PRIMARY KEY(user_id,item_id)
 UNIQUE(user_id,list_id,position),
 FOREIGN KEY(item_id)
  REFERENCES items(id),
 FOREIGN KEY(list_id)
  REFERENCES lists(id)
)
""")

conn.commit()
