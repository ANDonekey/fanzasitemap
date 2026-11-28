# fanzasitemap

Daily DMM video sitemap delta publisher via GitHub Actions & Releases.

- `.github/workflows/daily-dmm-sitemap.yml`: Runs daily at `17:00 UTC` (`02:00 JST`), fetches DMM `video_sitemap_*.xml.gz`, diffs against the rolling `baseline` release, and publishes `video_sitemap_delta_YYYY-MM-DD.xml.gz` + `removed_YYYY-MM-DD.txt.gz` to a dated Release.
- Optional repository secret: `DMM_PROXY` (`http://...` or `socks5://...`) if GitHub runner IPs are geo-blocked by DMM.
