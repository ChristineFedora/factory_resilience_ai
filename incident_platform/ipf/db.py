import sqlite3

SCHEMA = """
create table asset(id text primary key, name text, kind text, plant text);
create table link(src text, dst text, kind text, primary key(src, dst));
create table metric(asset text, name text, t real, value real);
create table orders(id text primary key, qty int, due real);
create table parts(part text, plant text, qty int, transit real);
create table tech(id text primary key, plant text, free_at real);
create table history(id text primary key, asset text, cause text, fix text, ago_d real);
create table plan(line text, t0 real, t1 real, rate real, kind text);
create table production(line text, t0 real, t1 real, out int, rej int, kind text);
create table batch(id text primary key, line text, units int, kind text, status text, owner text);
create table incident(id text primary key, status text, delivery text, order_id text, opened real, closed real, reopen int default 0, esc int default 0);
create table evidence(id integer primary key autoincrement, inc text, label text, text text, asset text, source text, who text, verified_by text, t real);
create table hyp(id integer primary key autoincrement, inc text, name text, band text, calc text, status text, ver int, flag int default 0);
create table action(id text primary key, inc text, kind text, status text, ver int default 1, note text default '', t0 real);
create table approval(id integer primary key autoincrement, action text, ver int, role text, who text, decision text, t real, valid int default 1, unique(action, ver, role));
create table validation(id integer primary key autoincrement, inc text, batch text, pct real, lim real, result text, t real);
create table audit(id integer primary key autoincrement, inc text, t real, actor text, kind text, data text);
create table inbox(key text primary key);
create trigger audit_no_update before update on audit begin select raise(abort, 'audit is append-only'); end;
create trigger audit_no_delete before delete on audit begin select raise(abort, 'audit is append-only'); end;
"""

def connect(path=":memory:"):
    db = sqlite3.connect(path, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db
