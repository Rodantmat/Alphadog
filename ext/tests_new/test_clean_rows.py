import gzip, json, os, sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import clean_rows  # noqa: E402


def test_json_ld_objects_become_text(tmp_path):
    p = tmp_path / "a.jsonl.gz"
    rows = [{"source": "s", "source_sku_id": 12, "brand": {"@type": "Brand", "name": "Nivea"}, "seller": {"@type": "Organization"},
             "images": [{"url": "https://x/a.jpg"}, "https://x/b.jpg"], "categories": "Aseo", "price_cop": {"value": 1}},
            {"source": "s", "source_sku_id": "2", "brand": "Ok", "price_cop": 500}, {"source": "s", "source_sku_id": None}]
    with gzip.open(p, "wt", encoding="utf-8") as f:
        f.writelines(json.dumps(r) + "\n" for r in rows)
    clean_rows.main([str(p)])
    with gzip.open(p, "rt", encoding="utf-8") as f:
        out = [json.loads(line) for line in f]
    assert len(out) == 2
    assert out[0] == {"source": "s", "source_sku_id": "12", "brand": "Nivea", "seller": None,
                      "images": ["https://x/a.jpg", "https://x/b.jpg"], "categories": ["Aseo"], "price_cop": None}
    assert out[1] == {"source": "s", "source_sku_id": "2", "brand": "Ok", "price_cop": 500}
