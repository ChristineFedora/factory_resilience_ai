import networkx as nx

def build(db):
    g = nx.DiGraph()
    g.add_nodes_from(r["id"] for r in db.execute("select id from asset"))
    g.add_edges_from((r["src"], r["dst"]) for r in db.execute("select src,dst from link"))
    return g

def common(g, assets):
    """Dependencies shared by all the given abnormal assets (a clue, not proof)."""
    sets = [nx.ancestors(g, a) for a in assets if a in g]
    if len(sets) < 2:
        return []
    return sorted(set.intersection(*sets))

def lines_for(g, db, order):
    kinds = {r["id"]: r["kind"] for r in db.execute("select id,kind from asset")}
    return sorted(n for n in nx.ancestors(g, order) if kinds.get(n) == "line")

def orders_after(g, db, asset):
    orders = {r["id"] for r in db.execute("select id from asset where kind='order'")}
    return sorted(nx.descendants(g, asset) & orders)
