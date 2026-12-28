import ast, gzip, json, os
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_cut_file_keeps_rows(tmp_path):
    src = open(os.path.join(HERE, "discovery_loop.py")).read()
    fn = next(n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == "whole_lines")
    ns = {"gzip": gzip, "json": json}
    exec(compile(ast.Module([fn], []), "x", "exec"), ns)
    p = str(tmp_path / "a.jsonl.gz")
    with gzip.open(p, "wt", encoding="utf-8") as g:
        g.writelines(json.dumps({"i": i, "t": os.urandom(40).hex()}) + "\n" for i in range(5000))
    b = open(p, "rb").read()
    open(p, "wb").write(b[: len(b) // 2])
    rows = ns["whole_lines"](p)
    assert 1000 < len(rows) < 5000 and rows[7]["i"] == 7
    assert len(ns["whole_lines"](p)) == len(rows)          # the file is whole again
