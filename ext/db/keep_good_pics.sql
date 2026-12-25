-- A rebuild from store listings must not put a refused site's picture back over one that works.
-- Applied to the cpdb database on 2026-12-24. The host list mirrors ext/refused_hosts.txt (barcode_pics.py adds new ones).
CREATE TABLE IF NOT EXISTS cpdb.refused_hosts (host text PRIMARY KEY);
CREATE OR REPLACE FUNCTION cpdb.pic_refused(u text) RETURNS boolean LANGUAGE sql STABLE AS
$$ SELECT EXISTS (SELECT 1 FROM cpdb.refused_hosts r WHERE r.host = lower(substring(u from '^[a-zA-Z]+://([^/:?#]+)'))) $$;
CREATE OR REPLACE FUNCTION cpdb.keep_good_pics() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  -- keep the old picture if the new one is on a refused site, or if the old one was verified by exact barcode
  IF OLD.img1 IS NOT NULL AND NEW.img1 IS NOT NULL AND NEW.img1 IS DISTINCT FROM OLD.img1 AND NOT cpdb.pic_refused(OLD.img1)
     AND (cpdb.pic_refused(NEW.img1) OR EXISTS (SELECT 1 FROM cpdb.img_bak_barcode_pics b WHERE b.ean = OLD.ean AND b.new_img1 = OLD.img1)) THEN
    NEW.img1 := OLD.img1; NEW.img2 := OLD.img2; NEW.img3 := OLD.img3;
  END IF;
  RETURN NEW;
END $$;
DROP TRIGGER IF EXISTS keep_good_pics ON cpdb.products;
CREATE TRIGGER keep_good_pics BEFORE UPDATE OF img1, img2, img3 ON cpdb.products FOR EACH ROW EXECUTE FUNCTION cpdb.keep_good_pics();
