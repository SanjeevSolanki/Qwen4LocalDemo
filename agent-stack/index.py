"""Index a code repo into a SQLite vector store using nomic-embed (served by llama-server --embedding).
Usage:  python index.py [REPO_DIR]   (defaults to repo root = parent of this file's dir)
Requires the embed server running:  bash agent-stack/serve-embed.sh   (port 8082)
"""
import os, sys, json, sqlite3, urllib.request, struct, time

EMBED_URL = "http://127.0.0.1:8082/v1/embeddings"
DB = os.path.join(os.path.dirname(__file__), "code_index.db")
EXTS = {".py", ".md", ".sh", ".js", ".ts", ".toml"}  # no .json: bench outputs are huge/noisy
SKIP = {".git", "__pycache__", "node_modules", ".venv", "venv", "marker-out", "marker-out-gpu5",
        "marker-out-win5", "pdfs", "pdfs_gpu5", "data", "outputs", "agent-stack"}
MAXFILE = 150_000           # skip files bigger than this (bytes)
CHARS, OVERLAP_LN = 1500, 10  # nomic-embed native ctx is 2048 tok; ~1500 chars ≈ ~400 tok keeps quality high

def embed(texts):
    body = json.dumps({"model": "nomic-embed", "input": texts}).encode()
    r = json.load(urllib.request.urlopen(urllib.request.Request(EMBED_URL, body, {"Content-Type": "application/json"}), timeout=300))
    return [d["embedding"] for d in r["data"]]

def chunks(lines):
    """Char-budget chunks (~CHARS each) so no chunk exceeds nomic's 2048-tok window."""
    i, n = 0, len(lines)
    while i < n:
        acc, j = 0, i
        while j < n and (acc == 0 or acc + len(lines[j]) <= CHARS):
            acc += len(lines[j]); j += 1
        text = "".join(lines[i:j])[:1800]  # hard safety cap
        yield i + 1, j, text
        if j >= n:
            break
        i = max(j - OVERLAP_LN, i + 1)

def walk(root):
    for dp, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        for f in files:
            if os.path.splitext(f)[1] in EXTS:
                yield os.path.join(dp, f)

def main():
    root = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    con = sqlite3.connect(DB); cur = con.cursor()
    cur.execute("DROP TABLE IF EXISTS chunks")
    cur.execute("CREATE TABLE chunks (path TEXT, s INT, e INT, text TEXT, emb BLOB)")
    t0 = time.time(); nfiles = nchunks = 0; batch = []
    def flush(batch):
        if not batch: return
        embs = embed([f"search_document: {t}" for _, _, _, t in batch])
        for (p, s, e, t), v in zip(batch, embs):
            cur.execute("INSERT INTO chunks VALUES (?,?,?,?,?)", (p, s, e, t, struct.pack(f"{len(v)}f", *v)))
    for path in walk(root):
        try:
            if os.path.getsize(path) > MAXFILE:
                continue
            lines = open(path, encoding="utf-8", errors="replace").readlines()
        except Exception:
            continue
        if not any(l.strip() for l in lines):
            continue
        rel = os.path.relpath(path, root)
        nfiles += 1
        for s, e, text in chunks(lines):
            if not text.strip():
                continue
            batch.append((rel, s, e, text)); nchunks += 1
            if len(batch) >= 8:
                flush(batch); batch = []
    flush(batch); con.commit()
    dim = len(embed(["search_document: probe"])[0])
    print(f"indexed {nfiles} files -> {nchunks} chunks (dim {dim}) in {time.time()-t0:.0f}s -> {DB}")
    con.close()

if __name__ == "__main__":
    main()
