import sqlite3


def save(payload):
    conn = sqlite3.connect("app.db")
    conn.execute("INSERT INTO orders VALUES (?)", (payload,))
    conn.commit()
