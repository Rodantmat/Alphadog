import sys, requests, cv2, numpy as np, hashlib
sys.path.insert(0, "../ext")
import ocr_reader
for u in sys.argv[1:]:
    try:
        r = requests.get(u, timeout=30, headers={"User-Agent": "Mozilla/5.0"})
        b = r.content
        a = cv2.imdecode(np.frombuffer(b, np.uint8), cv2.IMREAD_UNCHANGED)
        shape = None if a is None else (a.shape, str(a.dtype))
        alpha_info = ""
        if a is not None and a.ndim == 3 and a.shape[2] == 4:
            al = a[:, :, 3]
            alpha_info = f"alpha min={al.min()} mean={al.mean():.0f} transparent%={100*(al<10).mean():.0f}"
        keep, txt = ocr_reader.quick_gate(b)
        print("URL", u, "| http", r.status_code, r.headers.get("content-type"), len(b), "md5", hashlib.md5(b).hexdigest()[:10], "| final", r.url[:90], "| decoded", shape, alpha_info, "| gate", keep, "| text:", " ".join(txt.split())[:160])
    except Exception as e:
        print("URL", u, "ERR", e)
