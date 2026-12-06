import json
import sqlite3

import sqlite_vec
from trial_common import OLLAMA_URL, request

DOCS = {
    1: "For a corrupted backup, restore a verified copy to an isolated folder before replacing production files.",
    2: "Rotate service credentials every 90 days using the secret manager.",
    3: "Call the accounting team when an invoice has been paid twice.",
    4: "Record a tracking number before dispatching a package.",
    5: "Reconcile the stock count before the warehouse opens.",
    6: "Notify the duty manager when a customer reports recurring latency.",
}
QUERIES = {"keyword": "corrupted backup", "paraphrase": "recover a damaged archive safely"}
model = "nomic-embed-text"
def embed(texts, prefix):
    return request(OLLAMA_URL, "/api/embed", {
        "model": model, "input": [f"{prefix}: {text}" for text in texts],
    })["embeddings"]

conn = sqlite3.connect(":memory:")
conn.execute("CREATE VIRTUAL TABLE notes USING fts5(note)")
conn.executemany("INSERT INTO notes(rowid,note) VALUES (?,?)", DOCS.items())
conn.enable_load_extension(True)
try:
    sqlite_vec.load(conn)
finally:
    conn.enable_load_extension(False)
vectors = embed(DOCS.values(), "search_document")
dimension = len(vectors[0])
assert dimension == 768
conn.execute(f"CREATE VIRTUAL TABLE vec_notes USING vec0(embedding float[{dimension}] distance_metric=cosine)")
conn.executemany("INSERT INTO vec_notes(rowid,embedding) VALUES (?,?)",
                 [(key, sqlite_vec.serialize_float32(vec)) for key, vec in zip(DOCS, vectors)])
query_vectors = embed(QUERIES.values(), "search_query")
out = {}
for (name, phrase), vector in zip(QUERIES.items(), query_vectors):
    terms = " ".join(f'"{w}"' for w in phrase.split())
    lexical = conn.execute("SELECT rowid FROM notes WHERE notes MATCH ? ORDER BY bm25(notes)", (terms,)).fetchall()
    semantic = conn.execute(
        "SELECT rowid, distance FROM vec_notes WHERE embedding MATCH ? AND k = 3 ORDER BY distance",
        (sqlite_vec.serialize_float32(vector),),
    ).fetchall()
    out[name] = {"fts": [row[0] for row in lexical], "vec": semantic}
assert out["keyword"]["fts"][:1] == [1], out
assert not out["paraphrase"]["fts"], out
assert out["paraphrase"]["vec"][0][0] == 1, out
print(json.dumps({"dimensions": dimension, "queries": out}))
