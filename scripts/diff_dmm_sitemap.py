#!/usr/bin/env python3
import argparse
import datetime
import gzip
import os
import re
import subprocess
from pathlib import Path

INDEX_URL = "https://video.dmm.co.jp/sitemap_index.xml"
DEFAULT_URLSET_OPEN = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:video="http://www.google.com/schemas/sitemap-video/1.1">'
UA = "Mozilla/5.0 (compatible; DmmSitemapSync/1.0)"

RE_URLSET = re.compile(r"<urlset\b[^>]*>")
RE_URL_BLOCK = re.compile(r"<url\b[^>]*>.*?</url>", re.DOTALL)
RE_LOC = re.compile(r"<loc>([^<]+)</loc>")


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

    urlset_open = DEFAULT_URLSET_OPEN
    cur_blocks: dict[str, str] = {}

    for shard_url in shards:
        raw = fetch_bytes(shard_url, proxy)
        if raw[:2] == b"\x1f\x8b":
            raw = gzip.decompress(raw)
        txt = raw.decode("utf-8", errors="replace")
        if urlset_open == DEFAULT_URLSET_OPEN:
            m_us = RE_URLSET.search(txt)
            if m_us:
                urlset_open = m_us.group(0)
        for m in RE_URL_BLOCK.finditer(txt):
            block = m.group(0)
            m_loc = RE_LOC.search(block)
            if not m_loc:
                continue
            loc = m_loc.group(1).strip()
            if loc and loc not in cur_blocks:
                cur_blocks[loc] = block

    added_locs = sorted(u for u in cur_blocks if u not in prev_urls)
    removed = sorted(prev_urls - set(cur_blocks)) if prev_urls else []

    delta_file = work / f"video_sitemap_delta_{today}.xml.gz"
    with gzip.open(delta_file, "wt", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
        f.write(urlset_open + "\n")
        for u in added_locs:
            f.write("  " + cur_blocks[u] + "\n")
        f.write("</urlset>\n")

    removed_file = work / f"removed_{today}.txt.gz"
    with gzip.open(removed_file, "wt", encoding="utf-8") as f:
        for u in removed:
            f.write(u + "\n")

    new_baseline = work / "baseline_urls_new.txt.gz"
    with gzip.open(new_baseline, "wt", encoding="utf-8") as f:
        for u in sorted(cur_blocks):
            f.write(u + "\n")

    summary = (
        f"Date: {today}\n"
        f"Shards fetched: {len(shards)}\n"
        f"Total URLs: {len(cur_blocks)}\n"
        f"Added URLs: {len(added_locs)}\n"
        f"Removed URLs: {len(removed)}\n"
    )
    (work / "summary.txt").write_text(summary, encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    main()
