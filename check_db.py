import sqlite3

conn = sqlite3.connect("tourist.db")
c = conn.cursor()

print("=== Tourists (Logged-in Accounts) ===")
for row in c.execute("SELECT * FROM tourists"):
    print(row)

print("\n=== Locations (Shared by Tourists) ===")
for row in c.execute("SELECT * FROM locations"):
    print(row)

print("\n=== SOS Alerts ===")
for row in c.execute("SELECT * FROM sos"):
    print(row)

print("\n=== Dispatches (Police Teams) ===")
for row in c.execute("SELECT * FROM dispatches"):
    print(row)

conn.close()