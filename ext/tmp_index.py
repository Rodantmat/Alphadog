import os, psycopg
c=psycopg.connect(os.environ["DATABASE_URL"],autocommit=True)
c.execute("create index concurrently if not exists listings_crawled_at on cpdb.listings (crawled_at)")
c.execute("create index concurrently if not exists label_reads_reader on cpdb.label_reads (read_at)")
print("INDEX OK")
