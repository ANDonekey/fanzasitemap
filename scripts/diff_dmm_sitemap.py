#!/usr/bin/env python3
import argparse
import datetime
import gzip
import os
import re
import subprocess
from pathlib import Path
from xml.sax.saxutils import escape

INDEX_URL = "https://video.dmm.co.jp/sitemap_index.xml"
UA = "Mozilla/5.0 (compatible; DmmSitemapSync/1.0)"


def fetch_bytes(url: str, proxy: str = "") -> bytes:
    cmd = ["curl", "-fsSL", "--retry", "3", "-m", "300", "-A", UA]
    if proxy:
        cmd += ["-x", proxy]
    cmd.append(url)
    return subprocess.check_output(cmd)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work-dir", default="work")
    args = ap.parse_args()

    work = Path(args.work_dir)
    work.mkdir(parents=True, exist_ok=True)
    proxy = os.environ.get("DMM_PROXY", "").strip()
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

    prev_urls = set()
    baseline_path = work / "baseline_urls.txt.gz"
    if baseline_path.exists():
        with gzip.open(baseline_path, "rt", encoding="utf-8") as f:
            for line in f:
                u = line.strip()
                if u:
                    prev_urls.add(u)

    idx_xml = fetch_bytes(INDEX_URL, proxy).decode("utf-8", errors="replace")
    shards = re.findall(r"<loc>([^<]*video_sitemap[^<]*)</loc>", idx_xml)
    if not shards:
        raise RuntimeError("No video_sitemap shards found (check DMM geo-block / DMM_PROXY)")

    cur_urls = set()
    for shard_url in shards:
        raw = fetch_bytes(shard_url, proxy)
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        txt = raw.decode("utf-8", errors="replace")
        for u in re.findall(r"<loc>([^<]+)</loc>", txt):
            cur_urls.add(u.strip())

    added = sorted(cur_urls - prev_urls)
    removed = sorted(prev_urls - cur_urls) if prev_urls else []

    delta_file = work / f"video_sitemap_delta_{today}.xml.gz"
    with gzip.open(delta_file, "wt", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write('<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for u in added:
            f.write(f"  <url><loc>{escape(u)}</loc></url>\n")
        f.write("</urlset>\n")

    removed_file = work / f"removed_{today}.txt.gz"
    with gzip.open(removed_file, "wt", encoding="utf-8") as f:
        for u in removed:
            f.write(u + "\n")

    new_baseline = work / "baseline_urls_new.txt.gz"
    with gzip.open(new_baseline, "wt", encoding="utf-8") as f:
        for u in sorted(cur_urls):
            f.write(u + "\n")

    summary = (
        f"Date: {today}\n"
        f"Shards fetched: {len(shards)}\n"
        f"Total URLs: {len(cur_urls)}\n"
        f"Added URLs: {len(added)}\n"
        f"Removed URLs: {len(removed)}\n"
    )
    (work / "summary.txt").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
