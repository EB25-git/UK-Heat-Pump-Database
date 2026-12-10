"""Submit new/changed/removed URLs to IndexNow after the site is deployed.

Compares sitemap.xml in this commit with the previous commit (BEFORE env var) and
submits every URL that is new, whose <lastmod> changed, or that was removed.
MODE=all (or no previous sitemap) submits every URL in the sitemap.
Standard library only. Run locally with:  python3 .github/scripts/indexnow.py --dry-run
"""
import json, os, re, subprocess, sys, time, urllib.request, urllib.error

HOST = "www.heatpumpdatabase.com"
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
ENDPOINT = "https://api.indexnow.org/indexnow"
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
            with urllib.request.urlopen(url, timeout=20) as r:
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
    for i in range(0, len(urls), 10000):
        body = json.dumps({"host": HOST, "key": k, "keyLocation": f"https://{HOST}/{k}.txt",
                           "urlList": urls[i:i + 10000]}).encode()
        req = urllib.request.Request(ENDPOINT, data=body, method="POST",
                                     headers={"Content-Type": "application/json; charset=utf-8"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                print(f"Batch {i // 10000 + 1}: HTTP {r.status} ({len(urls[i:i + 10000])} URLs)")
        except urllib.error.HTTPError as e:
            # 200/202 = accepted; 400 bad request; 403 key not valid; 422 URLs not on host; 429 too many requests
            sys.exit(f"IndexNow rejected the batch: HTTP {e.code} {e.read()[:300]!r}")


if __name__ == "__main__":
    main()
