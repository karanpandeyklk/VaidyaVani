import sqlite3

for path in ("data/vaidyavani.db", "data/vaidyavani_backup.db"):
    print("=====", path)
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    tables = [r[0] for r in c.execute("select name from sqlite_master where type='table'")]
    print("tables:", tables)
    for t in tables:
        print(" ", t, c.execute(f"select count(*) from {t}").fetchone()[0])
    if "users" in tables:
        print("users (id, name, role):")
        for r in c.execute("select id, name, role from users"):
            print("  ", r)
    if "reminders" in tables:
        print("reminder times:", [r[0] for r in c.execute("select distinct time from reminders")])
    c.close()