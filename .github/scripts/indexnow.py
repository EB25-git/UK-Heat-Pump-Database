"""Submit new/changed/removed URLs to IndexNow after the site is deployed.

Compares sitemap.xml in this commit with the previous commit (BEFORE env var) and
submits every URL that is new, whose <lastmod> changed, or that was removed.
MODE=all (or no previous sitemap) submits every URL in the sitemap.
Standard library only. Run locally with:  python3 .github/scripts/indexnow.py --dry-run
"""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error

HOST = "www.heatpumpdatabase.com"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENDPOINTS = ["https://api.indexnow.org/indexnow", "https://www.bing.com/indexnow"]
UA = "heatpumpdatabase-indexnow/1.1 (+https://www.heatpumpdatabase.com/)"
BATCH = 1000
DRY = "--dry-run" in sys.argv


def key():
    src = open(os.path.join(ROOT, "build.py"), encoding="utf-8").read()
    return re.search(r'^INDEXNOW_KEY = "([0-9a-f]{8,128})"', src, re.M).group(1)


def parse(xml):
    return dict(re.findall(r"<loc>([^<]+)</loc>\s*<lastmod>([^<]+)</lastmod>", xml))


def previous_sitemap(before):
    if not before or set(before) == {"0"}:
        return None
    try:
        return subprocess.check_output(["git", "show", f"{before}:sitemap.xml"], cwd=ROOT, text=True,
                                       stderr=subprocess.DEVNULL)
    except subprocess.CalledProcessError:
        return None


def wait_for_key(k, minutes=12):
    url = f"https://{HOST}/{k}.txt"
    deadline = time.time() + minutes * 60
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=20) as r:
                if r.read().decode().strip() == k:
                    print(f"Key file is live: {url}")
                    return True
        except Exception as e:  # not deployed yet
            print(f"Waiting for {url} ({e})")
        time.sleep(30)
    return False


def main():
    k = key()
    new = parse(open(os.path.join(ROOT, "sitemap.xml"), encoding="utf-8").read())
    mode = os.environ.get("MODE", "diff")
    old_xml = None if mode == "all" else previous_sitemap(os.environ.get("BEFORE", ""))
    if old_xml is None:
        urls = list(new)
        print(f"Submitting all {len(urls)} sitemap URLs (mode={mode}).")
    else:
        old = parse(old_xml)
        changed = [u for u, d in new.items() if old.get(u) != d]
        removed = [u for u in old if u not in new]
        urls = changed + removed
        print(f"{len(changed)} new/changed and {len(removed)} removed URLs since the previous upload.")
    urls = [u for u in urls if u.startswith(f"https://{HOST}/")]
    if not urls:
        print("Nothing to submit.")
        return
    if DRY:
        print("Dry run - first URLs:", *urls[:10], sep="\n  ")
        return
    time.sleep(int(os.environ.get("INITIAL_WAIT", "90")))  # let GitHub Pages finish deploying
    if not wait_for_key(k):
        sys.exit("Key file never became reachable - is the site deployed?")
    failures = 0
    for i in range(0, len(urls), BATCH):
        batch = urls[i:i + BATCH]
        body = json.dumps({"host": HOST, "key": k, "keyLocation": f"https://{HOST}/{k}.txt",
                           "urlList": batch}).encode()
        if not submit(body, i // BATCH + 1, len(batch)):
            failures += 1
        time.sleep(2)
    if failures:
        sys.exit(f"{failures} batch(es) were rejected by every IndexNow endpoint - see the messages above.")
    print("Done: all batches accepted.")


MEANING = {400: "bad request (invalid format)", 403: "key not valid (key file missing or content does not match)",
           422: "URLs do not belong to the host, or key/host mismatch", 429: "too many requests (rate limited)"}


def submit(body, n, size):
    """Try each endpoint; retry rate limits and server errors. Returns True if accepted."""
    for ep in ENDPOINTS:
        for attempt in range(1, 4):
            req = urllib.request.Request(ep, data=body, method="POST",
                                         headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA})
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    print(f"Batch {n} ({size} URLs) -> {ep}: HTTP {r.status} accepted")
                    return True
            except urllib.error.HTTPError as e:
                detail = e.read()[:400].decode("utf-8", "replace")
                print(f"Batch {n} -> {ep}: HTTP {e.code} {MEANING.get(e.code, '')} {detail}")
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(20 * attempt)
                    continue
                break
            except Exception as e:  # network error / timeout
                print(f"Batch {n} -> {ep}: {type(e).__name__}: {e}")
                time.sleep(10 * attempt)
    return False

if __name__ == "__main__":
    main()
