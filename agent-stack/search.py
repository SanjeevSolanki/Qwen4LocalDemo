"""Semantic code search over code_index.db (built by index.py). Prints top-k file:line hits.
Usage:  python search.py "query text" [K]        -> human-readable hits
        python search.py --files "query" [K]      -> unique file paths only (feed to `aider /add`)
Requires the embed server running (port 8082).
"""
import os, sys, json, sqlite3, urllib.request, struct, math

EMBED_URL = "http://127.0.0.1:8082/v1/embeddings"
DB = os.path.join(os.path.dirname(__file__), "code_index.db")

def embed(text):
    body = json.dumps({"model": "nomic-embed", "input": [f"search_query: {text}"]}).encode()
    r = json.load(urllib.request.urlopen(urllib.request.Request(EMBED_URL, body, {"Content-Type": "application/json"}), timeout=120))
    return r["data"][0]["embedding"]

def cos(a, b):
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)); nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb + 1e-9)

def main():
    args = sys.argv[1:]
    files_only = False
    if args and args[0] == "--files":
        files_only = True; args = args[1:]
    if not args:
        print('usage: python search.py [--files] "query" [K]'); return
    query = args[0]; k = int(args[1]) if len(args) > 1 else 8
    q = embed(query)
    con = sqlite3.connect(DB); cur = con.cursor()
    rows = cur.execute("SELECT path, s, e, text, emb FROM chunks").fetchall()
    scored = []
    for path, s, e, text, emb in rows:
        v = struct.unpack(f"{len(emb)//4}f", emb)
        scored.append((cos(q, v), path, s, e, text))
    scored.sort(reverse=True)
    if files_only:
        seen = []
        for sc, path, s, e, text in scored:
            if path not in seen:
                seen.append(path)
            if len(seen) >= k:
                break
        print(" ".join(seen))
    else:
        for sc, path, s, e, text in scored[:k]:
            head = text.strip().split("\n")[0][:80]
            print(f"{sc:.3f}  {path}:{s}-{e}   {head}")
    con.close()

if __name__ == "__main__":
    main()
