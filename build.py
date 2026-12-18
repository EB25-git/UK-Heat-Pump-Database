#!/usr/bin/env python3
"""
build.py — Heat Pump Database static-page generator (SEO multi-page architecture).

Reads products.json (the data) and generates individually-rankable static pages:
  products/<slug>/index.html        one page per product
  manufacturers/<slug>/index.html   one page per manufacturer  (+ manufacturers/index.html)
  types/<slug>/index.html           category pages (source type, refrigerant, application)
  sitemap.xml                       lists every URL for search engines
  robots.txt                        points crawlers at the sitemap

The interactive app (index.html) is left untouched; these pages link into it.
Run:  python3 build.py
Requires only the Python standard library.
"""

import json, os, re, html, shutil, datetime, hashlib, urllib.parse
from collections import Counter

# ───────────────────────── Config ─────────────────────────
BASE_URL  = "https://www.heatpumpdatabase.com"   # no trailing slash
SITE_NAME = "Heat Pump Database"
HERO_SUBTITLE = 'Free, independent specifications, performance data and COP test conditions for residential and commercial heat pumps from UK manufacturers.'

# Default social-share image (1200x630) used for og:image / twitter:image on any
# page that doesn't have a more specific picture. OG_IMAGE_BY_MFR is the future
# extension point for per-product-range photos: add {"Manufacturer": "images/...jpg"}
# and rebuild - no other code change needed. See get_og_image() / get_logo_url().
DEFAULT_OG_IMAGE = f"{BASE_URL}/images/og-default.jpg"
OG_IMAGE_BY_MFR = {}
GA_MEASUREMENT_ID = "G-3XMG9G84HQ"   # same GA4 property as the interactive app (index.html),
                                     # so static-page and app traffic land in one place
ROOT      = os.path.dirname(os.path.abspath(__file__))
DATA      = os.path.join(ROOT, "products.json")
NEWS_DATA = os.path.join(ROOT, "news.json")
TODAY     = datetime.date.today().isoformat()

# IndexNow (Bing, Yandex, Seznam, Naver...): the key file must sit at the site
# root as /<key>.txt containing the key. Submissions are made after each upload by
# .github/workflows/indexnow.yml (see .github/scripts/indexnow.py).
INDEXNOW_KEY = "e51767874fe84e3b933f7c749336a42d"
GENERATED_DIRS = ["ranges", "about", "contact", "terms", "privacy-policy", "heat-pump-gallery", "cylinders", "products", "manufacturers", "types", "knowledge", "best", "heat-pump-comparison", "heat-pump-size-calculator", "heat-pump-noise-calculator", "news"]

TYPE_LABEL = {"ASHP": "Air Source (ASHP)", "GSHP": "Ground Source (GSHP)",
              "WSHP": "Water Source (WSHP)"}

# Legacy category-page slugs from an earlier version of the site's refrigerant
# grouping (compound "X/Y option" categories, before it settled on one page
# per single refrigerant value). Google still has some of these indexed from
# years back; rather than let them hard-404, redirect each to today's closest
# equivalent single-refrigerant category page. Checked against GSC's 404
# coverage report (2026-08-05) — every target here is confirmed to still be
# generated. If a target ever stops being generated, main() silently skips
# writing that one redirect rather than pointing at nothing.

# Product URLs that Google indexed before slug_history.json existed (found in the
# Search Console Pages export, Oct 2026: 121 URLs returning 404). Each maps to the
# product it was (by id, so later renames still resolve) or, where the product has
# since been removed, to the manufacturer page. Written as redirect stubs, not in
# the sitemap.
LEGACY_PRODUCT_REDIRECTS = {
    "alpha-innotec-hybrox-21": ("id", 289),
    "alpha-innotec-hybrox-8": ("id", 286),
    "bosch-compress-2000-awf-395": ("id", 395),
    "bosch-compress-7000i-aw-404": ("id", 404),
    "bosch-compress-7000i-aw-407": ("id", 407),
    "carrier-30xwhvze-a-851a": ("id", 505),
    "carrier-61xwh-vze-15": ("id", 597),
    "carrier-61xwh-vze-7": ("id", 596),
    "carrier-aquasnap-30fq-he-ls-110kw": ("id", 477),
    "carrier-aquasnap-30fq-he-ls-150kw": ("id", 480),
    "carrier-aquasnap-30rq-120kw": ("id", 449),
    "carrier-aquasnap-30rq-140kw": ("id", 450),
    "carrier-aquasnap-30rq-160kw": ("id", 451),
    "carrier-aquasnap-30rq-21kw": ("id", 519),
    "carrier-aquasnap-30rq-26kw": ("id", 520),
    "carrier-aquasnap-30rq-33kw": ("id", 521),
    "carrier-aquasnap-30rq-40kw": ("id", 441),
    "carrier-aquasnap-30rq-40kw-522": ("id", 522),
    "carrier-aquasnap-30rq-50kw": ("id", 443),
    "carrier-aquasnap-30rq-60kw": ("id", 444),
    "carrier-aquasnap-30rq-70kw": ("id", 445),
    "carrier-aquasnap-30rq-80kw": ("id", 446),
    "carrier-aquasnap-30rq-90kw": ("id", 447),
    "carrier-aquasnap-30rqp-165kw": ("id", 452),
    "carrier-aquasnap-30rqp-180kw": ("id", 453),
    "carrier-aquasnap-30rqp-210kw": ("id", 454),
    "carrier-aquasnap-30rqp-270kw": ("id", 456),
    "carrier-aquasnap-30rqp-330kw": ("id", 458),
    "carrier-aquasnap-30rqp-370kw": ("id", 459),
    "carrier-aquasnap-30rqp-400kw": ("id", 460),
    "carrier-aquasnap-30rqp-430kw": ("id", 461),
    "carrier-aquasnap-30rqp-520kw": ("id", 463),
    "carrier-aquasnap-30rqp-570kw": ("id", 464),
    "carrier-aquasnap-30rqp-680kw": ("id", 466),
    "carrier-aquasnap-30rqp-740kw": ("id", 467),
    "carrier-aquasnap-30wg-a-060": ("id", 547),
    "carrier-aquasnap-30wg-a-090": ("id", 550),
    "carrier-aquasnap-30wg-a-120": ("id", 552),
    "carrier-aquasnap-61aq-050p": ("id", 434),
    "carrier-aquasnap-61aq-060p": ("id", 435),
    "carrier-aquasnap-61aq-070p": ("id", 436),
    "carrier-aquasnap-61aq-080p": ("id", 437),
    "carrier-aquasnap-61aq-100p": ("id", 438),
    "carrier-aquasnap-61aq-120p": ("id", 439),
    "carrier-aquasnap-61aq-140p": ("id", 440),
    "carrier-aquasnap-61wg-045": ("id", 528),
    "carrier-aquasnap-61wg-080": ("id", 532),
    "carrier-aquasnap-61wg-090": ("id", 533),
    "carrier-aquasnap-61wg-110": ("id", 534),
    "carrier-aquasnap-61wg-140": ("id", 536),
    "carrier-aquasnap-61wg-150": ("id", 537),
    "ciat-aquaciat-caleo-itev-100p": ("id", 408),
    "ciat-aquaciat-caleo-itev-130p": ("id", 409),
    "ciat-aquaciat-caleo-itev-160p": ("id", 410),
    "ciat-aquaciat-caleo-itev-180p": ("id", 411),
    "ciat-aquaciat-caleo-itev-200p": ("id", 412),
    "ciat-aquaciat-caleo-itev-320p": ("id", 414),
    "ciat-aquaciat-caleo-itev-360p": ("id", 415),
    "ciat-dynaciat-lg-080": ("id", 416),
    "ciat-dynaciat-lg-100": ("id", 418),
    "ciat-dynaciat-lg-120": ("id", 419),
    "ciat-dynaciat-lg-130": ("id", 420),
    "ciat-dynaciat-lg-150": ("id", 421),
    "ciat-dynaciat-lg-180": ("id", 422),
    "ciat-dynaciat-lg-200": ("id", 423),
    "ciat-dynaciat-lg-240": ("id", 424),
    "ciat-dynaciat-lg-260": ("id", 425),
    "ciat-dynaciat-lg-300": ("id", 426),
    "ciat-dynaciat-lg-360": ("id", 427),
    "ciat-dynaciat-lg-390": ("id", 428),
    "ciat-dynaciat-lg-600": ("id", 432),
    "ctc-ecoair-700m-1616": ("id", 1616),
    "dimplex-sih-11-me-11-kw": ("mfr", "Dimplex"),
    "gea-redgenium-550": ("id", 1772),
    "gea-redgenium-950": ("id", 1774),
    "glow-worm-geniaair-11kw": ("id", 1598),
    "glow-worm-geniaair-1596": ("id", 1596),
    "haier-au112fycra-hw": ("id", 1695),
    "haier-aw032hsgha": ("mfr", "Haier"),
    "haier-aw052hsgha": ("mfr", "Haier"),
    "haier-aw062hugha": ("id", 1700),
    "haier-aw072mucha": ("id", 1702),
    "haier-aw082mugha": ("id", 1704),
    "haier-aw102hugha": ("id", 1706),
    "haier-aw10nhugha": ("id", 1708),
    "haier-hpm08-nd2": ("id", 1685),
    "hisense-hi-therma-monobloc-10kw-three-phase": ("id", 1577),
    "hisense-hi-therma-monobloc-12kw-single-phase": ("id", 1578),
    "hisense-hi-therma-monobloc-12kw-three-phase": ("id", 1579),
    "hisense-hi-therma-monobloc-14kw-single-phase": ("id", 1580),
    "hisense-hi-therma-monobloc-16kw-three-phase": ("id", 1583),
    "hoval-belaria-fit-70": ("id", 622),
    "ideal-heating-hp290-615": ("id", 615),
    "kensa-shoebox-nx-602": ("id", 602),
    "lg-therma-v-r290-monobloc-12-kw": ("id", 1543),
    "lg-therma-v-r290-monobloc-12-kw-hm123hf-ub60": ("id", 1544),
    "lg-therma-v-r290-monobloc-14-kw": ("id", 1545),
    "lg-therma-v-r32-hydrosplit-16-kw": ("id", 1557),
    "lg-therma-v-r32-monobloc-s-16-kw-1541": ("id", 1541),
    "lg-therma-v-r32-split-9-kw": ("id", 1551),
    "mastertherm-boxair-37-inverter-p": ("id", 668),
    "midea-a-series": ("mfr", "Midea"),
    "midea-a-series-723": ("mfr", "Midea"),
    "midea-a-series-724": ("mfr", "Midea"),
    "midea-a-series-725": ("mfr", "Midea"),
    "midea-a-series-728": ("mfr", "Midea"),
    "midea-a-series-729": ("mfr", "Midea"),
    "midea-a-series-732": ("mfr", "Midea"),
    "midea-a-series-734": ("mfr", "Midea"),
    "midea-a-series-735": ("mfr", "Midea"),
    "midea-m-thermal-r32-monobloc-733": ("mfr", "Midea"),
    "mitsubishi-electric-cahv-z450ya-hpb": ("id", 202),
    "panasonic-ecoi-w-aqua-evo-h-40": ("id", 756),
    "stiebel-eltron-hpa-o-07-2-trend-hc-230": ("id", 1458),
    "stiebel-eltron-hpa-o-13-2-trend-hc-230": ("id", 1460),
    "stiebel-eltron-wpe-i-08-hk-230-premium": ("id", 4463),
    "toshiba-hwp-1001h8w-e-hydrobox": ("id", 1231),
    "trianco-activair-ht-5kw": ("id", 1592),
    "trianco-activair-ht-9kw": ("id", 1593),
    "vaillant-arotherm-plus-10": ("id", 1356),
    "viessmann-vitocal-200-a-1380": ("id", 1380),
}

LEGACY_MFR_REDIRECTS = {
    "MAXA": "Advantix (MAXA)",
    "Beretta (Riello)": "Beretta",
    "Mitsubishi Heavy Industries Air-Conditioning": "Mitsubishi",
    "Mitsubishi Electric": "Mitsubishi",          # Dec 2026: Mitsubishi Electric and MHI shown as one
    "Mitsubishi Heavy Industries": "Mitsubishi",  # "Mitsubishi" manufacturer; company kept in manufacturer_company
    "Ochsner Energietechnik": "Ochsner"
}  # merged duplicate manufacturer names (SEO audit, Nov 2026)
LEGACY_TYPE_REDIRECTS = {
    "r1234ze-e-r515b-option-heat-pumps": "r1234ze-heat-pumps",
    "r1234ze-r515b-option-heat-pumps": "r1234ze-heat-pumps",
    "r32-low-gwp-heat-pumps": "r32-heat-pumps",
    "r1233zd-e-heat-pumps": "r1233zd-heat-pumps",
    "r513a-r134a-option-heat-pumps": "r513a-heat-pumps",
    "r134a-r1234ze-option-heat-pumps": "r134a-heat-pumps",
    # Hyphenated spellings of a refrigerant used to get their own page
    # alongside the unhyphenated one (R-410A and R410A both indexed, 23 Sep
    # 2026 GSC). Refrigerant pages are now grouped by ref_key(), so these
    # slugs are no longer generated; redirect them to the surviving page.
    "r-410a-heat-pumps": "r410a-heat-pumps",
    "r-454c-heat-pumps": "r454c-heat-pumps",
}

# ───────────────────────── Helpers ─────────────────────────
def slugify(s):
    s = (s or "").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s)
    return re.sub(r"-+", "-", s).strip("-") or "item"

def esc(s):
    return html.escape(str(s), quote=True)

def track_attr(*args):
    """Build an onclick="trackOut(...)" attribute value that is safe to embed in an
    HTML attribute: each arg is JSON-encoded (so strings/None become valid JS literals),
    then the whole onclick expression is HTML-escaped so embedded quotes can't break out
    of the surrounding attribute."""
    js_arglist = ",".join(json.dumps(a, ensure_ascii=False) for a in args)
    return esc(f"trackOut({js_arglist})")

def num(x):
    """Trim trailing .0 from whole-number floats for display."""
    if isinstance(x, float) and x.is_integer():
        return str(int(x))
    return str(x)

def money(x):
    """Format a GBP amount for display: thousands separators, and pence only
    when the amount actually has them (so 3400.0 -> '3,400' but 1918.8 ->
    '1,918.80'). Matches the toLocaleString() formatting the SPA already uses."""
    if x is None:
        return ""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return str(x)
    if round(v, 2) == int(round(v)):
        return f"{int(round(v)):,}"
    return f"{v:,.2f}"

def cap_str(p):
    lo, hi = p.get("cap_min"), p.get("cap_max")
    if hi is None and lo is None: return None
    if lo is not None and hi is not None and lo != hi:
        return f"{num(lo)}\u2013{num(hi)} kW"
    return f"{num(hi if hi is not None else lo)} kW"

def temp_cond_str(v):
    """Format a max_heat/cool_capacity_temp value \u2014 either a plain outdoor temp
    number (e.g. -3) or a full condition string (e.g. 'A-7/W35')."""
    if v is None:
        return ""
    if isinstance(v, (int, float)):
        return f" at {num(v)}\u00b0C"
    s = str(v).strip()
    if not s:
        return ""
    if "/" in s or any(c.isalpha() for c in s):
        return f" at {s}"
    return f" at {s}\u00b0C"

def range_str(lo, hi, unit, joiner="\u2013"):
    if lo is None and hi is None: return None
    if lo is not None and hi is not None:
        return f"{num(lo)}{joiner}{num(hi)} {unit}"
    v = hi if hi is not None else lo
    return f"{'up to ' if hi is not None else 'from '}{num(v)} {unit}"

def derive_range(model):
    """Normalise a product's model string down to its model range/series name,
    by stripping a trailing capacity token (e.g. ', 13kW' or ' 13kW') and/or a
    trailing voltage parenthetical (e.g. ' (400V)'). Many manufacturers embed
    the capacity variant directly in the model string (Baxi 'HP60 High Monobloc,
    13kW', Bosch 'Compress 2000 AWF 10kW (230V)'), so without this, otherwise-
    identical ranges would be treated as distinct products for review-matching
    purposes. Used only to key into REVIEWS_BY_RANGE below - not stored or shown
    anywhere else, so it's safe to be a best-effort heuristic rather than a
    curated field.
    """
    s = model or ""
    s = re.sub(r'\s*\(\d{2,3}V\)\s*$', '', s)
    s = re.sub(r'[,]?\s*\d+(\.\d+)?\s*kW\s*$', '', s)
    s = re.sub(r'\s*\(\d{2,3}V\)\s*$', '', s)
    s = s.strip().rstrip(',').strip()
    return s if s else (model or "")

# ───────────────────────── Model ranges (Nov 2026) ─────────────────────────
# Search Console (Nov 2026) showed many searches are for a whole range/series
# ("cosy 12", "aquasnap 61aq", "nimbus compact m net r32 datasheet", "cxax"),
# while product pages are split one per size. Each range of 2+ products gets its
# own page at /ranges/<slug>/ comparing every size side by side.
RANGES = []          # list of dicts: mfr, name, slug, products
RANGE_BY_PID = {}    # product id -> range dict

def range_key(model):
    """Best-effort series name: strip trailing size / voltage / phase tokens from a
    model string ('Cosy 12' -> 'Cosy', 'Nimbus Compact M Net R32, 120 (400V)' ->
    'Nimbus Compact M Net R32', 'HPM 10kW (400V)' -> 'HPM'). Only strips tokens
    separated by a space or comma, so codes like 'i-290' or 'RS/2' are kept."""
    s = (model or "").strip()
    for _ in range(5):
        before = s
        s = re.sub(r"\s*\((?:\d{2,3}\s?V|[13]\s?ph(?:ase)?|single[- ]phase|three[- ]phase|[^()]*\d[^()]*)\)\s*$", "", s, flags=re.I)
        s = re.sub(r"[,\s]+\d+(?:[.,]\d+)?\s*kW\s*$", "", s, flags=re.I)
        if re.search(r"\d", s):
            s = re.sub(r"[,\s]+(?:\d{2,3}V|[13]\s?PH|[13]F|T)\s*$", "", s, flags=re.I)
        s = re.sub(r"[,\s]+\d+(?:[.,]\d+)?\s*$", "", s)
        s = s.strip(" ,")
        if s == before:
            break
    if re.fullmatch(r"\d+(?:[.,]\d+)?\s*kW", s, flags=re.I):
        return ""   # e.g. Aira '12kW' - the range is just the brand; manufacturer page covers it
    return s

def compute_ranges(products):
    RANGES.clear(); RANGE_BY_PID.clear()
    groups = {}
    for p in products:
        k = range_key(p.get("model"))
        if not k:
            continue
        groups.setdefault((p.get("manufacturer", ""), k), []).append(p)
    used = set()
    for (mfr, name), ps in sorted(groups.items(), key=lambda kv: (kv[0][0].lower(), kv[0][1].lower())):
        if len(ps) < 2:
            continue
        slug = slugify(f"{mfr} {name}")
        if slug in used:
            continue
        used.add(slug)
        ps = sorted(ps, key=lambda x: (x.get("cap_max") if isinstance(x.get("cap_max"), (int, float)) else 9e9,
                                       x.get("model") or "", x.get("id") or 0))
        r = {"mfr": mfr, "name": name, "slug": slug, "products": ps}
        RANGES.append(r)
        for p in ps:
            RANGE_BY_PID[p.get("id")] = r

def range_label(r):
    return f"{r['mfr']} {r['name']}"

def range_url(r):
    return f"{BASE_URL}/ranges/{r['slug']}/"

def _rng(vals, unit="", dp=None):
    vals = [v for v in vals if isinstance(v, (int, float))]
    if not vals:
        return None
    lo, hi = min(vals), max(vals)
    f = (lambda v: num(round(v, dp)) if dp is not None else num(v))
    return f"{f(lo)}{unit}" if lo == hi else f"{f(lo)}–{f(hi)}{unit}"

def _common_cond(ps, val_key, cond_key):
    """Most common test condition among products that have the value."""
    conds = [str(p.get(cond_key) or "").strip() for p in ps if p.get(val_key) is not None]
    conds = [c for c in conds if c]
    if not conds:
        return ""
    return max(set(conds), key=conds.count)

def render_range(r):
    ps, mfr, name = r["products"], r["mfr"], r["name"]
    lab = range_label(r)
    url = range_url(r)
    mslug = slugify(mfr)
    n = len(ps)
    caps = [p.get("cap_max") for p in ps] + [p.get("cap_min") for p in ps]
    cap_rng = _rng([p.get("cap_max") for p in ps], " kW")
    types = sorted({TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type") or "").split(" (")[0].lower()
                    for p in ps if p.get("hp_type")})
    type_words = " / ".join(types) if types else ""
    refs = sorted({str(p.get("refrigerant")) for p in ps if p.get("refrigerant")})
    scop_cond = _common_cond(ps, "scop", "scop_cond")
    scop_ps = [p for p in ps if p.get("scop") is not None and str(p.get("scop_cond") or "").strip() == scop_cond]
    cop_cond = _common_cond(ps, "cop", "cop_cond")
    cop_ps = [p for p in ps if p.get("cop") is not None and str(p.get("cop_cond") or "").strip() == cop_cond]
    noise_ps = [p for p in ps if isinstance(p.get("noise"), (int, float))]
    flow = _rng([p.get("flow_temp_max") for p in ps], "°C")
    prices = [p.get("price_min") for p in ps if isinstance(p.get("price_min"), (int, float))]
    bus_n = sum(1 for p in ps if p.get("bus_eligible"))
    resid = any(p.get("type") == "Residential" for p in ps)

    # --- intro answer paragraph (feeds the snippet) ---
    sent = [f"The {esc(lab)} range has {n} models"
            + (f" from {esc(cap_rng.replace(chr(0x2013), ' to '))}" if cap_rng and "–" in cap_rng else (f" rated at {esc(cap_rng)}" if cap_rng else ""))
            + (f": {esc(type_words)} heat pumps" if type_words else "")
            + (f" using {esc(' / '.join(refs))}" if refs else "") + "."]
    if scop_ps:
        sent.append(f"Published SCOP is {esc(_rng([p['scop'] for p in scop_ps]))}"
                    + (f" ({esc(scop_cond)})" if scop_cond else "") + ".")
    elif cop_ps:
        sent.append(f"Published COP is {esc(_rng([p['cop'] for p in cop_ps]))}"
                    + (f" ({esc(cop_cond)})" if cop_cond else "") + ".")
    if flow:
        if "\u2013" in flow:
            sent.append("Maximum flow temperature ranges from " + esc(flow.replace("\u2013", " to ")) + ".")
        else:
            sent.append("Maximum flow temperature is " + esc(flow) + ".")
    if noise_ps:
        sent.append(f"Sound power is {esc(_rng([p['noise'] for p in noise_ps], ' dB(A)'))}.")
    if prices:
        sent.append(f"UK retail prices start from &pound;{money(min(prices))} (unit only, ex-install).")
    if resid and bus_n:
        sent.append(f"{bus_n} of {n} models {'is' if bus_n == 1 else 'are'} on Ofgem&rsquo;s Boiler Upgrade Scheme eligibility list.")
    intro = f'<p class="range-intro">{" ".join(sent)}</p>'

    # --- comparison table: only columns with data ---
    _dup_models = len({p.get("model") for p in ps}) < len(ps)
    def _mlink(p):
        t = p.get("model") or ""
        if _dup_models and cap_str(p) and cap_str(p) not in t:
            t = f"{t} ({cap_str(p)})"
        return f'<a href="{BASE_URL}/products/{p["_slug"]}/">{esc(t)}</a>'
    cols = [("Model", _mlink, True),
            ("Product code", lambda p: esc(p.get("product_code") or ""), any(p.get("product_code") for p in ps)),
            ("Capacity", lambda p: esc(cap_str(p) or ""), True),
            (f"SCOP{(' (' + esc(scop_cond) + ')') if scop_cond else ''}",
             lambda p: esc(num(p["scop"])) if p.get("scop") is not None and str(p.get("scop_cond") or "").strip() == scop_cond else "",
             bool(scop_ps)),
            (f"COP{(' (' + esc(cop_cond) + ')') if cop_cond else ''}",
             lambda p: esc(num(p["cop"])) if p.get("cop") is not None and str(p.get("cop_cond") or "").strip() == cop_cond else "",
             bool(cop_ps)),
            ("Max flow", lambda p: f"{num(p['flow_temp_max'])}&deg;C" if p.get("flow_temp_max") is not None else "",
             any(p.get("flow_temp_max") is not None for p in ps)),
            ("Sound power", lambda p: f"{num(p['noise'])} dB(A)" if isinstance(p.get("noise"), (int, float)) else "", bool(noise_ps)),
            ("Refrigerant", lambda p: esc(p.get("refrigerant") or ""), len(refs) > 1),
            ("Price (unit)", lambda p: (f"~&pound;{money(p['price_min'])}" if p.get("price_max") in (None, p.get("price_min"))
                                        else f"&pound;{money(p['price_min'])}&ndash;&pound;{money(p['price_max'])}")
                                       if isinstance(p.get("price_min"), (int, float)) else "", bool(prices)),
            ("BUS", lambda p: "&#10003;" if p.get("bus_eligible") else "", resid and bus_n > 0)]
    cols = [c for c in cols if c[2]]
    head = "<tr>" + "".join(f"<th>{c[0]}</th>" for c in cols) + "</tr>"
    rows = "".join("<tr>" + "".join(f"<td>{c[1](p)}</td>" for c in cols) + "</tr>" for p in ps)
    table = f'<div class="tbl-wrap"><table class="list">{head}{rows}</table></div>'

    # --- FAQ (factual, generated from the table) ---
    qas = []
    sizes = [cap_str(p) for p in ps if cap_str(p)]
    uniq_sizes = list(dict.fromkeys(sizes))
    if uniq_sizes:
        qas.append((f"What sizes does the {lab} come in?",
                    f"The database lists {n} {esc(lab)} models: {esc(', '.join(uniq_sizes))}."))
    if len(scop_ps) >= 2:
        best = max(scop_ps, key=lambda p: p["scop"])
        qas.append((f"Which {lab} model is the most efficient?",
                    f"On published data, the {_plink(best)} has the highest SCOP in the range at "
                    f"{esc(num(best['scop']))}{(' (' + esc(scop_cond) + ')') if scop_cond else ''}. "
                    f"Smaller sizes often score higher on SCOP than larger ones in the same range."))
    if len(noise_ps) >= 2 and len({p['noise'] for p in noise_ps}) > 1:
        q = min(noise_ps, key=lambda p: p["noise"])
        qas.append((f"Which {lab} model is the quietest?",
                    f"The {_plink(q)} has the lowest published sound power in the range at {esc(num(q['noise']))} dB(A). "
                    f'Use the <a href="{BASE_URL}/heat-pump-noise-calculator/">noise calculator</a> to check it against the MCS 020 a) 37 dB limit.'))
    if resid:
        if bus_n:
            qas.append((f"Is the {lab} eligible for the Boiler Upgrade Scheme?",
                        f"{bus_n} of {n} {esc(lab)} models {'is' if bus_n == 1 else 'are'} on Ofgem&rsquo;s BUS Product Eligibility List. "
                        f"The &pound;7,500 grant also needs an MCS-certified installer. "
                        f'See the <a href="{BASE_URL}/knowledge/funding/">funding guide</a>.'))
        qas.append((f"Which size {lab} do I need?",
                    f"Size depends on your home&rsquo;s heat loss, not floor area alone. A typical 3-bed UK home needs around 6&ndash;9 kW. "
                    f'Use the <a href="{BASE_URL}/heat-pump-size-calculator/">heat pump size calculator</a> for an estimate, '
                    f"and always have an MCS installer do a room-by-room heat loss survey."))
    faq_html, faq_ld = _faq_block(qas) if qas else ("", None)

    others = [o for o in RANGES if o["mfr"] == mfr and o is not r]
    others_html = ""
    if others:
        others_html = (f'<h2 class="sec">Other {esc(mfr)} ranges</h2><div class="best-toc">'
                       + "".join(f'<a href="{range_url(o)}">{esc(o["name"])} <span class="n">({len(o["products"])})</span></a>'
                                 for o in others) + "</div>")

    crumb_items = [("Home", f"{BASE_URL}/"),
                   ("Manufacturers", f"{BASE_URL}/manufacturers/"),
                   (mfr, f"{BASE_URL}/manufacturers/{mslug}/"),
                   (name, None)]
    logo = get_logo_url(mfr)
    body = (HUB_CSS + "<style>.range-intro{max-width:760px;line-height:1.65;font-size:15.5px}"
            ".tbl-wrap{overflow-x:auto;margin:14px 0}</style>" + crumbs(crumb_items) +
            f'<div class="mfr-header"><img class="mfr-logo-sm" src="{logo}" alt="{esc(mfr)} logo" width="32" height="32">'
            f"<h1>{esc(lab)} heat pump range</h1></div>"
            f'<p class="sub">{n} models compared side by side</p>'
            + intro + f'<h2 class="sec">All {esc(lab)} models</h2>' + table +
            f'<p style="margin-top:14px"><a class="cta" href="{BASE_URL}/?q={esc(urllib.parse.quote(lab))}">Compare these in the interactive database &rarr;</a></p>'
            f'<p style="margin-top:10px">See how the {esc(lab)} stacks up: <a href="{BASE_URL}/heat-pump-comparison/">compare heat pumps side by side</a>'
            + (f' or work out <a href="{BASE_URL}/heat-pump-size-calculator/">what size heat pump you need</a>' if resid else '') + '.</p>'
            + faq_html + others_html +
            f'<p style="margin-top:20px"><a href="{BASE_URL}/manufacturers/{mslug}/">All {esc(mfr)} heat pumps &rarr;</a> &middot; '
            f'<a href="{BASE_URL}/manufacturers/">All heat pump manufacturers &rarr;</a></p>'
            f'<p class="trademark-note">The {esc(mfr)} name and logo are trademarks of their respective owner '
            f'and are used here for identification purposes only.</p>')

    title = None
    for t in (f"{lab} Heat Pumps: {n} Sizes Compared", f"{lab}: {n} Sizes, Specs & SCOP",
              f"{lab}: All Sizes & Specs", f"{lab} Range"):
        if len(t) <= 60:
            title = t; break
    if title is None:
        title = f"{lab} Range"   # never shorten model names (Euan's rule)
    bits = []
    if cap_rng: bits.append(cap_rng)
    if scop_ps: bits.append(f"SCOP {_rng([p['scop'] for p in scop_ps])}")
    if noise_ps: bits.append(_rng([p['noise'] for p in noise_ps], " dB(A)"))
    if prices: bits.append(f"from £{money(min(prices))}")
    hook = ". Full specs, test conditions and UK prices for every model." if prices else \
           ". Full specs and test conditions for every model."
    desc = f"{lab}: all {n} sizes compared" + (" \u2014 " + ", ".join(bits) if bits else "") + hook
    while len(desc) > 160 and bits:
        bits.pop()
        desc = f"{lab}: all {n} sizes compared" + (" \u2014 " + ", ".join(bits) if bits else "") + hook
    if len(desc) > 160:
        desc = desc[:157].rstrip() + "…"
    item_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": f"{lab} heat pumps",
               "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                    "url": f"{BASE_URL}/products/{p['_slug']}/",
                                    "name": f"{mfr} {p.get('model')}"} for i, p in enumerate(ps)]}
    ld = [item_ld, breadcrumb_jsonld(crumb_items, url)] + ([faq_ld] if faq_ld else [])
    return page(title, desc, url, body, ld, active="manufacturers", og_image=get_og_image(mfr))

def render_ranges_index():
    url = f"{BASE_URL}/ranges/"
    by_m = {}
    for r in RANGES:
        by_m.setdefault(r["mfr"], []).append(r)
    secs = ""
    for m in sorted(by_m, key=str.lower):
        secs += (f'<h2 class="sec"><a href="{BASE_URL}/manufacturers/{slugify(m)}/">{esc(m)}</a></h2><div class="best-toc">'
                 + "".join(f'<a href="{range_url(r)}">{esc(r["name"])} <span class="n">({len(r["products"])})</span></a>'
                           for r in by_m[m]) + "</div>")
    crumb_items = [("Home", f"{BASE_URL}/"), ("Manufacturers", f"{BASE_URL}/manufacturers/"), ("Model ranges", None)]
    body = (HUB_CSS + crumbs(crumb_items) + "<h1>Heat pump model ranges</h1>"
            f'<p class="sub">{len(RANGES)} ranges from {len(by_m)} manufacturers. Each range page compares every size side by side.</p>'
            + secs)
    return page(f"Heat Pump Model Ranges: {len(RANGES)} Series Compared",
                f"Browse {len(RANGES)} heat pump model ranges from {len(by_m)} manufacturers. Each page compares every size: "
                f"capacity, SCOP, noise, flow temperature and UK prices.",
                url, body, [breadcrumb_jsonld(crumb_items, url)], active="manufacturers", og_image=get_og_image())


def load_reviews():
    """Load the manually-curated reviews.json (list of {manufacturer, range,
    type, title, source, url, date, note}) and index it by (manufacturer,
    derived range). type is one of 'review_article', 'news_article', 'youtube'.
    Missing/unreadable file -> no reviews shown anywhere, site still builds fine.
    """
    path = os.path.join(ROOT, "reviews.json")
    if not os.path.exists(path):
        return {}
    try:
        entries = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}
    idx = {}
    for e in entries:
        key = (e.get("manufacturer", "").strip(), e.get("range", "").strip())
        idx.setdefault(key, []).append(e)
    return idx

REVIEWS_BY_RANGE = load_reviews()

_YT_ID_RE = re.compile(
    r'(?:youtube\.com/(?:watch\?v=|shorts/|embed/)|youtu\.be/)([A-Za-z0-9_-]{6,})'
)

def youtube_thumb(url):
    m = _YT_ID_RE.search(url or "")
    if not m:
        return None
    return f"https://i.ytimg.com/vi/{m.group(1)}/hqdefault.jpg"

def render_reviews(p):
    key = (p.get("manufacturer", "").strip(), derive_range(p.get("model")).strip())
    entries = REVIEWS_BY_RANGE.get(key)
    # Entries may be pinned to specific product IDs (e.g. a HeatpumpMonitor page for one size)
    entries = [e for e in (entries or []) if not e.get("product_ids") or p.get("id") in e["product_ids"]]
    if not entries:
        return ""
    pid, mfr, model = p.get("id"), p.get("manufacturer"), p.get("model")

    articles = [e for e in entries if e.get("type") in ("review_article", "news_article", "manufacturer_page", "performance_data")]
    _ord = {"manufacturer_page": 0, "review_article": 1, "news_article": 2, "performance_data": 3}
    articles.sort(key=lambda e: _ord.get(e.get("type"), 9))
    videos = [e for e in entries if e.get("type") == "youtube"]

    out = ['<h2 class="sec">Reviews &amp; further reading</h2>']

    if articles:
        rows = []
        for e in articles:
            tag = {"review_article": "Review", "news_article": "News", "manufacturer_page": "Manufacturer", "performance_data": "Real-world data"}.get(e.get("type"), "Link")
            onclick = track_attr("review", pid, mfr, model, e.get("source"))
            date_bit = f' <span class="rv-date">{esc(e["date"][:7])}</span>' if e.get("date") else ""
            note_bit = f'<div class="rv-note">{esc(e["note"])}</div>' if e.get("note") else ""
            rows.append(
                f'<li class="rv-item"><span class="rv-tag rv-tag-{esc(e.get("type"))}">{tag}</span> '
                f'<a href="{esc(e["url"])}" target="_blank" rel="nofollow noopener" onclick="{onclick}">'
                f'{esc(e.get("title") or e.get("source") or "Read more")}</a>'
                f' <span class="rv-source">&mdash; {esc(e.get("source",""))}</span>{date_bit}{note_bit}</li>'
            )
        out.append(f'<ul class="rv-list">{"".join(rows)}</ul>')

    if videos:
        cards = []
        for e in videos:
            thumb = youtube_thumb(e.get("url"))
            if not thumb:
                continue
            onclick = track_attr("youtube", pid, mfr, model, e.get("source"))
            date_bit = f'<div class="yt-date">{esc(e["date"][:7])}</div>' if e.get("date") else ""
            cards.append(
                f'<a class="yt-card" href="{esc(e["url"])}" target="_blank" rel="nofollow noopener" onclick="{onclick}">'
                f'<span class="yt-thumb-wrap"><img class="yt-thumb" src="{esc(thumb)}" alt="{esc((e.get("title") or e.get("source") or "YouTube video") + " - video thumbnail")}" loading="lazy" width="320" height="180">'
                f'<span class="yt-play">&#9658;</span></span>'
                f'<span class="yt-title">{esc(e.get("title") or e.get("source") or "Watch on YouTube")}</span>'
                f'<span class="yt-source">{esc(e.get("source",""))}</span>{date_bit}</a>'
            )
        if cards:
            out.append(f'<div class="yt-grid">{"".join(cards)}</div>')

    return "".join(out)

# Category (type) page links shown on product pages, the manufacturers index and
# the home page. Filled by compute_type_links() before any page is rendered, using
# the same grouping rules as the category pages themselves in main().
TYPE_LINKS = {"hp": {}, "ref": {}, "app": {}}

def _ref_key(r):
    return re.sub(r"[^a-z0-9]", "", str(r).lower())

def compute_type_links(products):
    by_type, by_ref, spellings, by_app = {}, {}, {}, {}
    for p in products:
        by_type.setdefault(p.get("hp_type"), []).append(p)
        if p.get("refrigerant"):
            k = _ref_key(p["refrigerant"])
            by_ref.setdefault(k, []).append(p)
            spellings.setdefault(k, Counter())[p["refrigerant"]] += 1
        if p.get("type"):
            by_app.setdefault(p["type"], []).append(p)
    for code, label in TYPE_LABEL.items():
        if by_type.get(code):
            base = label.split(" (")[0]
            TYPE_LINKS["hp"][code] = (f"{BASE_URL}/types/{slugify(base + ' heat pumps')}/", f"{base} Heat Pumps", len(by_type[code]))
    for k, ps in by_ref.items():
        if len(ps) >= 5:
            sp = spellings[k]
            plain = [x for x in sp if "-" not in x]
            label = max(plain or sp, key=lambda x: (sp[x], x))
            TYPE_LINKS["ref"][k] = (f"{BASE_URL}/types/{slugify(label + ' heat pumps')}/", f"{label} Heat Pumps", len(ps))
    for app, ps in by_app.items():
        TYPE_LINKS["app"][app] = (f"{BASE_URL}/types/{slugify(app + ' heat pumps')}/", f"{app} Heat Pumps", len(ps))

def _type_link(kind, key, text):
    t = TYPE_LINKS[kind].get(key)
    if not t:
        return esc(text)
    return f'{esc(text)} <a class="type-link" href="{t[0]}">All {esc(t[1].replace(" Heat Pumps", ""))} heat pumps &rarr;</a>'

def type_links_html():
    """Pill lists of every category page, for the manufacturers index and the home page."""
    def pills(items):
        return "".join(f'<a href="{u}">{esc(l)} <span>({n:,})</span></a>' for u, l, n in items)
    hp = sorted(TYPE_LINKS["hp"].values(), key=lambda t: -t[2])
    app = sorted(TYPE_LINKS["app"].values(), key=lambda t: -t[2])
    ref = sorted(TYPE_LINKS["ref"].values(), key=lambda t: -t[2])
    return hp, app, ref, pills

def spec_rows(p):
    """Ordered (label, value) pairs for the spec table — only populated fields."""
    rows = []
    add = lambda l, v: rows.append((l, v)) if v not in (None, "", "null") else None
    add("Manufacturer", esc(p.get("manufacturer")) + (f' <span class="sub">({esc(p["manufacturer_company"])})</span>' if p.get("manufacturer_company") else ""))
    add("Model", esc(p.get("model")))
    add("Model code", esc(p.get("product_code")))
    if p.get("hp_type"): add("Heat pump type", _type_link("hp", p["hp_type"], TYPE_LABEL.get(p["hp_type"], p["hp_type"])))
    if p.get("type"): add("Application", _type_link("app", p["type"], p["type"]))
    if p.get("refrigerant"): add("Refrigerant", _type_link("ref", _ref_key(p["refrigerant"]), p["refrigerant"]))
    add("Mode", esc(p.get("mode")))
    add("Heating capacity", cap_str(p))
    if p.get("max_heat_capacity") is not None:
        add("Max heating output (low temp)", f"{num(p['max_heat_capacity'])} kW{esc(temp_cond_str(p.get('max_heat_capacity_temp')))}")
    if p.get("cop") is not None:
        cc = f" at {esc(p['cop_cond'])}" if p.get("cop_cond") else ""
        add("COP (heating)", f"{num(p['cop'])}{cc}")
    if p.get("scop") is not None:
        sc = p.get("scop_cond")
        if sc and sc != "not stated":
            add("SCOP (heating)", f"{num(p['scop'])} at {esc(sc)}")
        else:
            add("SCOP (heating)", f"{num(p['scop'])} (conditions not stated)")
    add("Operating range (air)", range_str(p.get("op_temp_min"), p.get("op_temp_max"), "\u00b0C", " to "))
    add("Heating flow temperature", range_str(p.get("flow_temp_min"), p.get("flow_temp_max"), "\u00b0C"))
    if p.get("peak_elec") is not None: add("Power input", f"{num(p['peak_elec'])} kW")
    if p.get("electrical"): add("Electrical supply", esc(p["electrical"]))
    # Cooling
    clo, chi = p.get("cool_cap_min"), p.get("cool_cap_max")
    if clo is not None or chi is not None:
        add("Cooling capacity", range_str(clo, chi, " kW") if (clo is not None and chi is not None) else f"{num(chi if chi is not None else clo)} kW")
    if p.get("max_cool_capacity") is not None:
        add("Max cooling output (high temp)", f"{num(p['max_cool_capacity'])} kW{esc(temp_cond_str(p.get('max_cool_capacity_temp')))}")
    add("Cooling flow temperature", range_str(p.get("cool_flow_temp_min"), p.get("cool_flow_temp_max"), "\u00b0C"))
    if p.get("eer") is not None:
        ec = f" at {esc(p['eer_cond'])}" if p.get("eer_cond") else ""
        add("EER (cooling)", f"{num(p['eer'])}{ec}")
    if p.get("seer") is not None:
        sec = f" at {esc(p['seer_cond'])}" if p.get("seer_cond") else ""
        add("SEER (cooling)", f"{num(p['seer'])}{sec}")
    if any(p.get(k) is not None for k in ("height", "width", "depth")):
        h, w, d = p.get("height"), p.get("width"), p.get("depth")
        dims = " \u00d7 ".join(num(x) for x in (h, w, d) if x is not None)
        add("Dimensions (H\u00d7W\u00d7D)", f"{dims} mm")
    if p.get("weight") is not None: add("Operational Weight", f"{num(p['weight'])} kg")
    if p.get("noise") is not None:
        ref = f" ({esc(p['noise_ref'])})" if p.get("noise_ref") else ""
        add("Sound power level", f"{num(p['noise'])} dB(A){ref}")
    if p.get("price_min") is not None:
        checked = f" (checked {esc(p['price_check_date'])})" if p.get("price_check_date") else ""
        if p.get("price_max") is None or p["price_min"] == p["price_max"]:
            add("Price (unit only)", f"~£{money(p['price_min'])}{checked}")
        else:
            add("Price (unit only)", f"£{money(p['price_min'])}&ndash;£{money(p['price_max'])}{checked}")
    add("Data added", esc(p.get("date_added")))
    add("Data source", esc(p.get("source")))
    add("Verification", "Verified by a human")
    if p.get("bus_eligible"):
        add("Boiler Upgrade Scheme", f'&#10003; BUS eligible &mdash; {esc(bus_line(p))}. Grant also needs an MCS-certified installer and a qualifying system design. '
            f'<a href="{BASE_URL}/knowledge/funding/">Funding guide</a>')
        if p.get("bus_cert"): add("PEL certificate no.", esc(p["bus_cert"]))
    if p.get("mcs_listed"):
        add("MCS certification", "&#10003; MCS listed")
        if p.get("mcs_cert"): add("MCS certificate no.", esc(p["mcs_cert"]))
        if p.get("mcs_url"):
            add("MCS listing", f'<a href="{esc(p["mcs_url"])}" target="_blank" rel="noopener nofollow">View on MCS &#8599;</a>')
    if p.get("heatpumpmonitor_url"):
        add("Real-world performance data", f'<a href="{esc(p["heatpumpmonitor_url"])}" target="_blank" rel="noopener nofollow">View on HeatpumpMonitor.org &#8599;</a>')
    return rows

# ───────────────────────── HTML shell ─────────────────────────
MFR_FILTER_CSS = """
/* ── Manufacturers page filters ── */
.flag-icon{width:16px;height:12px;vertical-align:-1.5px;border-radius:2px;box-shadow:0 0 0 1px rgba(0,0,0,.06)}
.mfr-filter-bar{background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:16px 18px;margin-bottom:20px}
.mfr-filter-grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}
.mfr-filter-col label.filter-label{display:block;font-size:10.5px;text-transform:uppercase;letter-spacing:.06em;color:#5A6A65;font-weight:600;margin-bottom:5px}
.mfr-filter-col select.filt{width:100%;padding:9px 12px;border:1px solid #E3EDE8;border-radius:8px;font-size:13px;font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;background:#fff;color:#083F35;cursor:pointer;appearance:auto}
.mfr-filter-col select.filt:focus{border-color:#22C79A;outline:none}
.f-slider-val{font-size:11px;color:#0B6656;font-weight:600;float:right;text-transform:none;letter-spacing:0}
.range-wrap{position:relative;height:30px;margin-top:2px}
.range-wrap.focus .range-thumb{box-shadow:0 0 0 4px rgba(34,199,154,.35)}
.range-track{position:absolute;top:13px;left:5%;right:5%;height:4px;background:#EEF4F1;border-radius:3px}
.range-fill{position:absolute;top:13px;height:4px;background:#22C79A;border-radius:3px}
.range-thumb{position:absolute;top:7px;width:16px;height:16px;border-radius:50%;background:#fff;border:2.5px solid #0B6656;box-shadow:0 1px 3px rgba(0,0,0,.18);transform:translateX(-50%);pointer-events:none;box-sizing:border-box}
.range-wrap input[type=range]{position:absolute;top:0;left:0;width:100%;height:30px;margin:0;opacity:0;pointer-events:none;-webkit-appearance:none;appearance:none}
.range-wrap input[type=range]::-webkit-slider-thumb{-webkit-appearance:none;appearance:none;width:24px;height:30px;pointer-events:auto;cursor:pointer}
.range-wrap input[type=range]::-moz-range-thumb{width:24px;height:30px;pointer-events:auto;cursor:pointer;border:none;background:transparent}
.mfr-filter-footer{display:flex;align-items:center;justify-content:space-between;margin-top:14px;padding-top:12px;border-top:1px solid #EEF4F1}
#mf-count{font-size:12.5px;color:#5A6A65}
.mf-clear-btn{background:none;border:1px solid #E3EDE8;color:#3B4D47;font-size:12.5px;padding:6px 12px;border-radius:7px;cursor:pointer;font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif}
.mf-clear-btn:hover{border-color:#22C79A;color:#0B6656}
.mfr-empty{display:none;color:#5A6A65;font-size:14px;padding:32px 0;text-align:center}
.news-filter{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 22px}
.news-chip{background:#fff;border:1px solid #E3EDE8;color:#3B4D47;font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;font-size:13px;font-weight:600;padding:7px 15px;border-radius:20px;cursor:pointer;transition:all .15s}
.news-chip:hover{border-color:#22C79A;color:#0B6656}
.news-chip.active{background:#0B6656;border-color:#0B6656;color:#fff}
.news-chip .nf-n{font-weight:500;opacity:.65;margin-left:6px}
.news-chip.is-empty{opacity:.5}
.news-empty{display:none;color:#5A6A65;font-size:14px;padding:34px 0;text-align:center}
@media(max-width:720px){.mfr-filter-grid{grid-template-columns:1fr 1fr}}
@media(max-width:480px){.mfr-filter-grid{grid-template-columns:1fr}}

"""

MFR_FILTER_JS = """
(function(){
  var CAP_STOPS=[0,1,2,3,4,5,6,8,10,12,15,20,25,30,40,50,60,80,100,150,200,300,400,500,700,1000];
  var SF={capLo:0,capHi:1000};
  function capFromIdx(i){return CAP_STOPS[Math.max(0,Math.min(CAP_STOPS.length-1,i))];}
  function mkDual(el,vEl){
    var n=CAP_STOPS.length-1;
    el.innerHTML='<div class="range-track"></div><div class="range-fill"></div><div class="range-thumb"></div><div class="range-thumb"></div>'+
      '<input type="range" min="0" max="'+n+'" step="1" value="0" aria-label="Minimum heating capacity">'+
      '<input type="range" min="0" max="'+n+'" step="1" value="'+n+'" aria-label="Maximum heating capacity">';
    var inputs=el.querySelectorAll('input'),lo=inputs[0],hi=inputs[1],fill=el.querySelector('.range-fill'),thumbs=el.querySelectorAll('.range-thumb'),t1=thumbs[0],t2=thumbs[1];
    function upd(fire){
      var a=Math.min(+lo.value,+hi.value),b=Math.max(+lo.value,+hi.value);
      var pa=5+a/n*90,pb=5+b/n*90;fill.style.left=pa+'%';fill.style.width=(pb-pa)+'%';
      t1.style.left=pa+'%';t2.style.left=pb+'%';
      SF.capLo=capFromIdx(a);SF.capHi=capFromIdx(b);
      vEl.textContent=(a===0&&b===n)?'Any':SF.capLo+'–'+(b===n?'1000+':SF.capHi)+' kW';
      if(fire)mfApplyFilters();
    }
    [lo,hi].forEach(function(i){
      i.addEventListener('input',function(){upd(true);});
      i.addEventListener('focus',function(){el.classList.add('focus');});
      i.addEventListener('blur',function(){el.classList.remove('focus');});
    });
    el._reset=function(){lo.value=0;hi.value=n;upd(false);};
    upd(false);
  }
  window.mfApplyFilters=function(){
    var typeSel=document.getElementById('mf-type'),mcsSel=document.getElementById('mf-mcs'),countrySel=document.getElementById('mf-country');
    if(!typeSel||!mcsSel||!countrySel)return;
    var type=typeSel.value,mcs=mcsSel.value,country=countrySel.value;
    var capActive=(SF.capLo>0||SF.capHi<1000);
    var cards=document.querySelectorAll('#mfr-grid .card');
    var shown=0;
    cards.forEach(function(c){
      var ok=true;
      if(type){
        var types=(c.getAttribute('data-types')||'').split(',');
        if(types.indexOf(type)===-1)ok=false;
      }
      if(ok&&mcs==='mcs'&&c.getAttribute('data-mcs')!=='1')ok=false;
      if(ok&&country&&c.getAttribute('data-country')!==country)ok=false;
      if(ok&&capActive){
        var loA=c.getAttribute('data-cap-lo'),hiA=c.getAttribute('data-cap-hi');
        if(loA===''||hiA===''||loA===null||hiA===null){
          ok=false;
        }else{
          var lo=+loA,hi=+hiA;
          if(hi<SF.capLo)ok=false;
          if(SF.capHi<1000&&lo>SF.capHi)ok=false;
        }
      }
      c.style.display=ok?'':'none';
      if(ok)shown++;
    });
    var countEl=document.getElementById('mf-count');
    if(countEl)countEl.textContent=shown+' manufacturer'+(shown!==1?'s':'')+(shown!==cards.length?' of '+cards.length:'');
    var emptyEl=document.getElementById('mfr-empty');
    if(emptyEl)emptyEl.style.display=shown===0?'block':'none';
  };
  window.mfClearFilters=function(){
    var typeSel=document.getElementById('mf-type'),mcsSel=document.getElementById('mf-mcs'),countrySel=document.getElementById('mf-country');
    if(typeSel)typeSel.value='';
    if(mcsSel)mcsSel.value='';
    if(countrySel)countrySel.value='';
    var sl=document.getElementById('mf-sl-cap');
    if(sl&&sl._reset)sl._reset();
    mfApplyFilters();
  };
  function init(){
    var sl=document.getElementById('mf-sl-cap');
    if(!sl||sl._init)return;
    sl._init=true;
    mkDual(sl,document.getElementById('mf-sv-cap'));
    mfApplyFilters();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',init);
  else init();
})();
"""

CALC_CSS = """
/* ── Heat pump size calculator ── */
.dm-tabs{display:flex;gap:8px;margin:18px 0 22px;border-bottom:1px solid #E3EDE8}
.dm-tab{background:none;border:none;padding:10px 4px;margin-right:22px;font-size:14.5px;font-weight:600;color:#5A6A65;cursor:pointer;border-bottom:2px solid transparent;margin-bottom:-1px;font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif}
.dm-tab.active{color:#0B6656;border-bottom-color:#0B6656}
.dm-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:16px;margin-bottom:8px}
.dm-field label{display:block;font-size:12.5px;font-weight:600;color:#3B4D47;margin-bottom:6px}
.dm-field input[type=number],.dm-field select{width:100%;height:40px;padding:9px 12px;border:1px solid #E3EDE8;border-radius:10px;font-size:13.5px;font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;background:#fff;color:#083F35;box-sizing:border-box;line-height:1.2;appearance:auto}
.dm-check-row{display:flex;align-items:center;gap:8px;font-size:13.5px;color:#3B4D47;margin-top:10px}
.dm-check-row input{width:16px;height:16px;flex:none}
.dm-results{background:#083F35;color:#fff;border-radius:16px;padding:26px 28px;margin:26px 0}
.dm-result-row{display:flex;flex-wrap:wrap;gap:28px;margin-bottom:2px}
.dm-result-block{flex:1 1 200px;min-width:170px}
.dm-result-label{font-size:12px;text-transform:uppercase;letter-spacing:.06em;color:rgba(255,255,255,.6);margin-bottom:4px}
.dm-result-value{font-size:30px;font-weight:700;letter-spacing:-.02em}
.dm-result-sub{font-size:12.5px;color:rgba(255,255,255,.65);margin-top:6px}
.dm-hint{font-size:11.5px;color:#5A6A65;line-height:1.5;margin-top:5px}
.dm-note{font-size:12.5px;color:#5A6A65;line-height:1.6;margin:14px 0}
.dm-assumptions{background:#F6FAF8;border-radius:10px;padding:14px 18px;font-size:12.5px;color:#3B4D47;line-height:1.7;margin:18px 0}
.dm-rec-group-label{font-size:13.5px;font-weight:600;color:#3B4D47;margin:18px 0 10px}
.dm-rec-group-label:first-child{margin-top:0}
.dm-rec-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px;margin-bottom:6px}
.dm-rec-empty{color:#5A6A65;font-size:13px;margin-bottom:6px}
.dm-rec-card{display:block;background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:16px 18px;text-decoration:none;color:inherit;transition:border-color .15s,box-shadow .15s}
.dm-rec-card:hover{border-color:#22C79A;box-shadow:0 6px 22px rgba(8,63,53,.08);text-decoration:none}
.dm-rec-card-brand{font-size:12px;color:#5A6A65;text-transform:uppercase;letter-spacing:.03em;font-weight:600}
.dm-rec-card-name{font-size:15px;font-weight:600;color:#083F35;margin-top:2px}
.dm-rec-card-badges{display:flex;gap:6px;margin-top:8px;flex-wrap:wrap}
.dm-badge{background:#E4F6EC;color:#0B6656;border:1px solid #BFE3D2;border-radius:999px;padding:3px 10px;font-size:11.5px;font-weight:500}
.dm-badge-ref{background:#F6FAF8;color:#3B4D47;border-color:#E3EDE8}
.dm-rec-card-specs{display:flex;gap:14px;margin-top:10px;font-size:12.5px;color:#3B4D47;flex-wrap:wrap}
.dm-rec-card-price{margin-top:8px;font-size:13px;color:#0B6656;font-weight:600}
.dm-rec-card-link{margin-top:10px;font-size:12.5px;color:#0B6656;font-weight:600}
@media (max-width:640px){.dm-result-value{font-size:24px}.dm-results{padding:20px}}
"""

CSS = """
/* ── Best-of ranking pages ── */
.best-toc{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 28px}
.best-toc a{display:inline-block;background:#E4F6EC;color:#0B6656;border:1px solid #BFE3D2;border-radius:999px;padding:5px 14px;font-size:13px;font-weight:500;text-decoration:none}
.best-toc a:hover{background:#BFE3D2}
.best-toc a span{color:#5A6A65;font-weight:400}
.type-link{margin-left:8px;font-size:13px;white-space:nowrap}
.type-browse{margin:0 0 28px}
.best-section{margin-bottom:44px;padding-top:8px;scroll-margin-top:80px}
.best-section:not(:last-of-type){border-bottom:1px solid #E3EDE8;padding-bottom:36px}
.composite-sub{font-size:11.5px;color:#5A6A65;font-weight:400}
.best-winner{display:flex;align-items:center;gap:18px;background:linear-gradient(135deg,#083F35,#083F35);border-radius:14px;padding:20px 24px;margin:6px 0 24px;color:#fff}
.best-winner img{width:56px;height:56px;border-radius:10px;background:#fff;object-fit:contain;padding:6px;flex:none}
.best-winner .bw-crown{font-size:12px;letter-spacing:.08em;text-transform:uppercase;color:#22C79A;font-weight:600;margin-bottom:2px}
.best-winner .bw-name{font-size:19px;font-weight:600;letter-spacing:-.01em}.best-winner .bw-name a{color:#fff}
.best-winner .bw-val{margin-left:auto;text-align:right;flex:none}
.best-winner .bw-num{font-size:26px;font-weight:700;color:#22C79A;line-height:1.1}
.best-winner .bw-lab{font-size:12px;color:rgba(255,255,255,.55)}
.best-scroll{overflow-x:auto;border-radius:12px;border:1px solid #E3EDE8}
.best-scroll table.list{border:none;margin:0;min-width:640px}
table.best-table th{position:sticky;top:0;background:#F6FAF8;z-index:1}
table.best-table tr:nth-child(even) td{background:#F6FAF8}
table.best-table tr:hover td{background:#F6FAF8}
td.rank{width:44px;text-align:center}
.rank-badge{display:inline-flex;align-items:center;justify-content:center;width:28px;height:28px;border-radius:50%;font-weight:600;font-size:13px;color:#3B4D47;background:#EEF4F1}
.rank-1 .rank-badge{background:#f6d873;color:#5c4a00}
.rank-2 .rank-badge{background:#dfe4e6;color:#454d50}
.rank-3 .rank-badge{background:#e8c39e;color:#5e3c14}
.best-model{display:flex;align-items:center;gap:10px}
.best-model img{width:26px;height:26px;border-radius:6px;object-fit:contain;background:#fff;border:1px solid #EEF4F1;flex:none}
.metric-cell{min-width:120px}
.metric-val{font-weight:600}
.metric-bar{height:5px;border-radius:3px;background:#EEF4F1;margin-top:5px;overflow:hidden}
.metric-bar i{display:block;height:100%;border-radius:3px;background:linear-gradient(90deg,#22C79A,#0B6656)}
.hub-leader{font-size:12.5px;color:#0B6656;margin-top:4px}

*{box-sizing:border-box;margin:0;padding:0}
body{font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;color:#083F35;background:#F6FAF8;line-height:1.6;-webkit-font-smoothing:antialiased}
a{color:#0B6656;text-decoration:none}a:hover{text-decoration:underline}
/* Bulleted/numbered content lists: one consistent indent so bullets sit just inside the text margin (never in it) */
.wrap ul:not([class]),.wrap ol:not([class]),.article-body ul,.article-body ol,ul.cyl-hps,ul.st-list,.cyl-az ul,.nc-more ul,.hub-howto ul{padding-left:20px;margin-left:0}
.article-body ul,.article-body ol{margin:0 0 16px;color:#5A6A65;font-size:14.5px;line-height:1.7}.article-body li{margin:0 0 4px}
.nc-more ul{margin:0 0 12px}ul.cyl-hps{margin:0 0 16px}
header.site{background:#083F35;height:60px;display:flex;align-items:center}
header.site .wrap{display:flex;align-items:center;width:100%}
header.site .brand{display:flex;align-items:center;gap:10px;text-decoration:none;font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;font-size:19px;letter-spacing:-.03em;margin-right:auto}
header.site .brand:hover{text-decoration:none}
.wm-bold{color:#22C79A;font-weight:700}
.wm-light{color:rgba(255,255,255,.55);font-weight:300;margin-left:2px}
.burger{background:none;border:none;cursor:pointer;display:flex;flex-direction:column;gap:5px;padding:8px;margin-left:16px;position:relative;z-index:52}.hdr-right{display:flex;align-items:center;margin-left:auto;gap:12px}.hdr-right .burger{margin-left:0}.bmc-btn{display:inline-flex;align-items:center;gap:6px;background:#0B6656;color:#fff;font-weight:600;font-size:14px;line-height:1;padding:8px 14px;border-radius:999px;text-decoration:none;white-space:nowrap;border:2px solid #0B6656;transition:transform .15s,box-shadow .15s,background .15s}.bmc-btn:hover{text-decoration:none;color:#fff;background:#08503F;border-color:#22C79A;transform:translateY(-1px);box-shadow:0 3px 10px rgba(11,102,86,.35)}.bmc-btn:visited{color:#fff}.bmc-btn:focus-visible{outline:2px solid #22C79A;outline-offset:2px}.bmc-btn .bmc-ico{font-size:16px}.hdr-right{flex-shrink:0}.units-toggle{display:inline-flex;border:1.5px solid #0B6656;border-radius:999px;overflow:hidden;flex-shrink:0}.units-toggle[hidden]{display:none}.units-toggle button{background:transparent;color:#0B6656;border:0;font:inherit;font-size:13px;font-weight:600;line-height:1;padding:8px 11px;cursor:pointer}.units-toggle button[aria-pressed="true"]{background:#0B6656;color:#fff}.units-toggle button:focus-visible{outline:2px solid #22C79A;outline-offset:-2px}.units-toggle .ut-s{display:none}@media(max-width:560px),(min-width:1181px){.units-toggle button{padding:8px 9px}.units-toggle .ut-l{display:none}.units-toggle .ut-s{display:inline}}@media(max-width:380px){.hdr-right{gap:8px}}@media(max-width:420px){.hdr-right{gap:6px}.units-toggle button{padding:7px 7px}.hdr-right .burger{padding:6px 4px}}@media(min-width:1181px) and (max-width:1365px){html body .nav-links{display:none!important}}@media(min-width:1366px) and (max-width:1520px){html body .nav-links{margin-left:16px!important}html body .nav-links a,html body .nav-links button{padding:0 9px!important;font-size:14px!important}}@media(max-width:560px){.bmc-btn{padding:0;width:36px;height:36px;justify-content:center}.bmc-btn .bmc-txt{display:none}}html.hdr-tight .bmc-btn{padding:0;width:36px;height:36px;justify-content:center}html.hdr-tight .bmc-btn .bmc-txt{display:none}
.burger span{display:block;width:22px;height:2px;background:#fff;border-radius:2px;transition:all .3s}
.burger.open span:nth-child(1){transform:rotate(45deg) translate(5px,5px)}
.burger.open span:nth-child(2){opacity:0}
.burger.open span:nth-child(3){transform:rotate(-45deg) translate(5px,-5px)}
.burger-menu{position:fixed;top:60px;right:0;width:280px;background:#083F35;border-left:1px solid rgba(255,255,255,.08);box-shadow:-8px 0 40px rgba(0,0,0,.3);transform:translateX(100%);transition:transform .3s ease;z-index:51;display:flex;flex-direction:column;max-height:calc(100vh - 60px);overflow-y:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain}
.burger-menu.open{transform:translateX(0)}
.burger-item{background:none;border:none;color:rgba(255,255,255,.6);font-size:15px;font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;font-weight:400;padding:16px 28px;text-align:left;transition:all .2s;border-bottom:1px solid rgba(255,255,255,.05);letter-spacing:.01em;width:100%;display:block;text-decoration:none;box-sizing:border-box}
.burger-item:hover{background:rgba(255,255,255,.05);color:#fff;text-decoration:none}
.burger-item.active{color:#22C79A;font-weight:500}
.burger-subitem{padding-left:50px;font-size:14px;position:relative}
.burger-subitem::before{content:"";position:absolute;left:30px;top:50%;width:9px;height:1px;background:rgba(255,255,255,.28)}.burger-toggle{display:flex;align-items:center;justify-content:space-between}.burger-chevron{width:8px;height:8px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:rotate(45deg);transition:transform .25s ease;flex:none;margin-left:8px;opacity:.55}.burger-toggle.open .burger-chevron{transform:rotate(-135deg)}.burger-subgroup{max-height:0;overflow:hidden;transition:max-height .3s ease;flex-shrink:0}.burger-subgroup.open{max-height:1000px}.burger-menu>.burger-item,.burger-menu>.burger-subgroup{flex-shrink:0}
.burger-overlay{position:fixed;inset:0;background:rgba(0,0,0,.4);z-index:49;opacity:0;pointer-events:none;transition:opacity .3s}
.burger-overlay.open{opacity:1;pointer-events:auto}
@media(max-width:560px){.burger-menu{width:100%}}
.wrap{max-width:960px;margin:0 auto;padding:0 20px}.wrap.wrap-wide{max-width:1280px;padding:0 2.5rem}.wrap-wide>p,.wrap-wide section>p,.wrap-wide .mfr-cat p,.wrap-wide .hub-faq-item p{max-width:820px}@media(max-width:768px){.wrap.wrap-wide{padding:0 1rem}}
main{padding:28px 0 56px}
nav.crumbs{font-size:13px;color:#5A6A65;margin-bottom:18px}
nav.crumbs a{color:#5A6A65}nav.crumbs span{color:#5A6A65}
h1{font-size:28px;letter-spacing:-.02em;line-height:1.2;margin-bottom:6px}
.sub{color:#5A6A65;font-size:15px;margin-bottom:24px}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 26px}
.badge{background:#E4F6EC;color:#0B6656;border:1px solid #BFE3D2;border-radius:999px;padding:4px 12px;font-size:13px;font-weight:500}
.badge.badge-bus{background:#0B6656;color:#fff;border-color:#0B6656;font-weight:600}
@media(max-width:700px){html body table.list{display:block;overflow-x:auto!important;-webkit-overflow-scrolling:touch;max-width:100%}}
table.spec{width:100%;border-collapse:collapse;background:#fff;border:1px solid #E3EDE8;border-radius:12px;overflow:hidden}
table.spec th,table.spec td{text-align:left;padding:11px 16px;border-bottom:1px solid #EEF4F1;font-size:14.5px;vertical-align:top}
table.spec th{width:42%;color:#3B4D47;font-weight:500;background:#F6FAF8}
table.spec tr:last-child th,table.spec tr:last-child td{border-bottom:none}
.notes{background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:18px 20px;margin-top:18px;font-size:14.5px;color:#3B4D47}
.article-body{max-width:720px}
.article-body h2{font-size:20px;letter-spacing:-.01em;margin:30px 0 12px;color:#083F35}
.article-body h3{font-size:16px;margin:22px 0 10px;color:#083F35}
.article-body p{color:#5A6A65;font-size:14.5px;line-height:1.7;margin:0 0 14px}
.article-body strong{color:#083F35}
.article-body table{width:100%;border-collapse:collapse;background:#fff;border:1px solid #E3EDE8;border-radius:12px;overflow:hidden;font-size:13.5px;margin:0 0 18px}
.article-body th{text-align:left;padding:10px 14px;border-bottom:1px solid #EEF4F1;background:#F6FAF8;color:#3B4D47;font-weight:600}
.article-body td{padding:9px 14px;border-bottom:1px solid #EEF4F1}
.article-body .callout{background:#fff;border:1px solid #E3EDE8;border-left:4px solid #22C79A;border-radius:8px;padding:16px 20px;margin:0 0 20px;font-size:14px;color:#3B4D47}
.article-meta{display:flex;gap:10px;align-items:center;font-size:12.5px;color:#5A6A65;flex-wrap:wrap}
.article-hero{margin:18px 0 26px;border-radius:14px;overflow:hidden;border:1px solid #E3EDE8;max-width:760px}.article-hero img{width:100%;height:auto;display:block;cursor:zoom-in}.article-hero-credit{padding:9px 14px;font-size:12px;color:#5A6A65;background:#F6FAF8;border-top:1px solid #EEF4F1;display:flex;gap:12px;align-items:baseline;justify-content:space-between}.article-hero-zoom{flex-shrink:0;color:#0B6656;font-weight:600;white-space:nowrap}.article-tldr{max-width:760px;margin:0 0 24px;background:#F6FAF8;border:1px solid #BFE3D2;border-left:4px solid #0B6656;border-radius:10px;padding:14px 20px;display:flex;gap:10px;align-items:baseline;flex-wrap:wrap}.article-tldr-label{font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.05em;color:#0B6656;flex-shrink:0}.article-tldr p{margin:0;color:#3B4D47;font-size:14px;line-height:1.6;flex:1;min-width:200px}
.article-cat{display:inline-block;padding:3px 10px;border-radius:20px;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.03em}
.article-cat{align-self:flex-start}
.article-cat-insight{background:#E3EEFB;color:#1D4F8C}
.article-cat-product{background:#DDF3E8;color:#0B6656}
.article-cat-update{background:#FFF1D6;color:#8A5300}
.news-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
.news-card{display:block;background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:18px 20px;transition:border-color .15s,box-shadow .15s;text-decoration:none}
.news-card:hover{border-color:#22C79A;box-shadow:0 6px 22px rgba(8,63,53,.07)}
.news-card h3{font-size:16px;margin:8px 0 6px;color:#083F35}
.news-card p{font-size:13.5px;color:#5A6A65;line-height:1.6;margin:0}
.news-list{display:flex;flex-direction:column;gap:18px}
.news-row{display:flex;gap:22px;background:#fff;border:1px solid #E3EDE8;border-radius:14px;padding:18px;text-decoration:none;transition:border-color .15s,box-shadow .15s}
.news-row:hover{border-color:#22C79A;box-shadow:0 6px 22px rgba(8,63,53,.07)}
.news-row-thumb{flex:0 0 260px;width:260px;height:170px;border-radius:10px;overflow:hidden;background:#EEF4F1;display:flex;align-items:center;justify-content:center}
.news-row-thumb img{width:100%;height:100%;object-fit:cover;display:block}
.news-row-thumb.placeholder{color:#5A6A65;font-size:13px;text-align:center;padding:0 16px}
.news-row-body{flex:1;min-width:0;display:flex;flex-direction:column;justify-content:center}
.news-row h3,.news-row h2{font-size:20px;margin:8px 0 8px;color:#083F35;letter-spacing:-.01em}
.news-row p{font-size:14.5px;color:#5A6A65;line-height:1.65;margin:0}
@media (max-width:640px){.news-row{flex-direction:column}.news-row-thumb{width:100%;flex-basis:auto;height:180px}}
.notes h2{font-size:15px;margin-bottom:6px;color:#083F35}
h2.sec{font-size:18px;margin:34px 0 12px;letter-spacing:-.01em}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px}
.verified-box{margin:16px 0 0;padding:12px 14px;border:1px solid #BFE3D2;background:#F6FAF8;border-radius:10px}
.vb-title{font-size:14px;font-weight:700;color:#0B6656}
.vb-detail{font-size:12.5px;color:#3B4D47;margin-top:4px;line-height:1.55}
.alt-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}
.alt-card{display:block;background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:14px 16px;transition:border-color .15s,box-shadow .15s}
.alt-card:hover{border-color:#22C79A;box-shadow:0 6px 22px rgba(8,63,53,.07);text-decoration:none}
.alt-card .ah{display:flex;gap:10px;align-items:center;margin-bottom:8px}
.alt-card .ah img{width:32px;height:32px;border-radius:7px;object-fit:contain;background:#F6FAF8;border:1px solid #E3EDE8;padding:3px}
.alt-card .am{font-weight:600;color:#083F35;font-size:14px;line-height:1.3}
.alt-card .amf{font-size:12px;color:#5A6A65}
.alt-card dl{display:grid;grid-template-columns:auto 1fr;gap:3px 10px;margin:0;font-size:12.5px}
.alt-card dt{color:#5A6A65}.alt-card dd{margin:0;color:#083F35;font-weight:600}
.alt-why{font-size:13px;color:#5A6A65;margin:-4px 0 12px}
.card{display:block;background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:14px 16px;transition:border-color .15s,box-shadow .15s}
.card:hover{border-color:#22C79A;box-shadow:0 6px 22px rgba(8,63,53,.07);text-decoration:none}
.card .m{font-weight:600;color:#083F35;font-size:14.5px;line-height:1.35}
.card .s{color:#5A6A65;font-size:12.5px;margin-top:4px}
.card.has-logo{display:flex;gap:12px;align-items:flex-start}
.card .logo-thumb{width:40px;height:40px;border-radius:8px;object-fit:contain;background:#F6FAF8;border:1px solid #E3EDE8;padding:4px;flex-shrink:0}
.mfr-logo{width:64px;height:64px;border-radius:10px;object-fit:contain;background:#F6FAF8;border:1px solid #E3EDE8;padding:6px;margin-bottom:14px}
.mfr-logo-sm{width:32px;height:32px;border-radius:7px;object-fit:contain;background:#F6FAF8;border:1px solid #E3EDE8;padding:3px;vertical-align:middle;margin-right:8px}
.mfr-header{display:flex;align-items:center;gap:14px;margin-bottom:2px}
.product-photo-block{margin-bottom:20px;text-align:center}
.product-photo{max-width:360px;width:100%;height:auto;max-height:360px;object-fit:contain}
.photo-credit{font-size:11.5px;color:#5A6A65;margin-top:8px}
.product-photo{cursor:zoom-in}
.product-photo-thumbs{display:flex;gap:8px;justify-content:center;flex-wrap:wrap;margin-top:10px}
.product-photo-thumb{width:52px;height:52px;object-fit:cover;border-radius:8px;border:2px solid #E3EDE8;cursor:pointer;opacity:.7;transition:opacity .15s,border-color .15s}
.product-photo-thumb:hover{opacity:1}
.product-photo-thumb.active{opacity:1;border-color:#0B6656}
.photo-lightbox{display:none;position:fixed;inset:0;background:rgba(8,63,53,.92);z-index:500;align-items:center;justify-content:center;padding:32px;cursor:zoom-out}
.photo-lightbox.open{display:flex}
.photo-lightbox img{max-width:92vw;max-height:88vh;object-fit:contain;box-shadow:0 20px 60px rgba(0,0,0,.4);border-radius:6px;cursor:default}
.photo-lightbox-close{position:fixed;top:18px;right:22px;background:rgba(255,255,255,.12);color:#fff;border:none;width:40px;height:40px;border-radius:50%;font-size:20px;cursor:pointer;line-height:1}
.trademark-note{font-size:11.5px;color:#5A6A65;margin-top:26px;line-height:1.5}
table.list{width:100%;border-collapse:collapse;background:#fff;border:1px solid #E3EDE8;border-radius:12px;overflow:hidden;font-size:14px}
table.list th,table.list td{padding:10px 14px;text-align:left;border-bottom:1px solid #EEF4F1}
table.list th{background:#F6FAF8;color:#3B4D47;font-weight:600;font-size:12.5px;text-transform:uppercase;letter-spacing:.03em}
table.list tr:last-child td{border-bottom:none}
table.list tr:hover td{background:#F6FAF8}
table.list tr.grp-row td{background:#F6FAF8;font-weight:600;color:#083F35;font-size:12.5px;text-transform:uppercase;letter-spacing:.02em;padding:8px 14px}
table.list tr.grp-row:hover td{background:#F6FAF8}
.cta{display:inline-block;margin-top:8px;background:#083F35;color:#fff;padding:11px 20px;border-radius:10px;font-weight:600;font-size:14px}
.cta:hover{background:#083F35;text-decoration:none}
footer.site{border-top:1px solid #E3EDE8;padding:26px 0;color:#5A6A65;font-size:13px;margin-top:30px}
footer.site a{color:#5A6A65}
.disclaimer{background:#fff7ed;border:1px solid #fbe3c4;color:#92651f;border-radius:10px;padding:12px 16px;font-size:13px;margin:20px 0}
@media(max-width:560px){table.spec th{width:48%}h1{font-size:23px}}
/* ── Reviews & further reading (product pages) ── */
.rv-list{list-style:none;background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:4px 0;margin:0}
.rv-item{padding:12px 18px;border-bottom:1px solid #EEF4F1;font-size:14.5px;line-height:1.5}
.rv-item:last-child{border-bottom:none}
.rv-tag{display:inline-block;font-size:11px;font-weight:700;letter-spacing:.03em;text-transform:uppercase;padding:2px 8px;border-radius:999px;margin-right:6px;vertical-align:middle}
.rv-tag-review_article{background:#E4F6EC;color:#0B6656}
.rv-tag-news_article{background:#E4F6EC;color:#0B6656}
.rv-tag-manufacturer_page{background:#EEF4F1;color:#083F35}
.rv-tag-performance_data{background:#BFE3D2;color:#083F35}
.rv-source{color:#5A6A65;font-size:13px}
.rv-date{color:#5A6A65;font-size:12.5px}
.rv-note{color:#5A6A65;font-size:13px;margin-top:3px}
.yt-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,300px));gap:14px;margin-top:12px}
.yt-card{display:block;background:#fff;border:1px solid #E3EDE8;border-radius:12px;overflow:hidden;transition:border-color .15s,box-shadow .15s}
.yt-card:hover{border-color:#22C79A;box-shadow:0 6px 22px rgba(8,63,53,.07);text-decoration:none}
.yt-thumb-wrap{position:relative;display:block;background:#083F35}
.yt-thumb{width:100%;aspect-ratio:16/9;object-fit:cover;display:block}
.yt-play{position:absolute;top:50%;left:50%;transform:translate(-50%,-50%);width:44px;height:44px;border-radius:50%;background:rgba(8,63,53,.75);color:#fff;display:flex;align-items:center;justify-content:center;font-size:16px;padding-left:3px}
.yt-title{display:block;padding:10px 14px 2px;font-weight:600;color:#083F35;font-size:13.5px;line-height:1.35}
.yt-source{display:block;padding:0 14px;color:#5A6A65;font-size:12.5px}
.yt-date{display:block;padding:2px 14px 12px;color:#5A6A65;font-size:12px}
"""

def burger_menu(active=None):
    knowledge_active = active in ("what-is-a-heat-pump", "cop-scop", "flow-temp", "refrigerants", "install-costs", "funding", "planning", "smart-tariffs", "faq", "guide", "links", "knowledge")
    def it(label, href, key=None, sub=False, extra=""):
        cls = "burger-item" + (" burger-subitem" if sub else "")
        if key == active or (key == "knowledge" and knowledge_active):
            cls += " active"
        return f'<a class="{cls}" href="{href}"{extra}>{label}</a>'
    k_open = " open" if knowledge_active else ""
    k_expanded = "true" if knowledge_active else "false"
    k_cls = "burger-item burger-toggle" + (" active" if knowledge_active else "")
    knowledge_block = (
        f'<button class="{k_cls}{k_open}" id="k-toggle" aria-expanded="{k_expanded}" aria-controls="k-group" onclick="toggleKnowledge()">'
        f'Knowledge<span class="burger-chevron" aria-hidden="true"></span></button>'
        f'<div class="burger-subgroup{k_open}" id="k-group">'
        + it("What Is a Heat Pump?", f"{BASE_URL}/knowledge/what-is-a-heat-pump/", "what-is-a-heat-pump", sub=True)
        + it("Installation Costs", f"{BASE_URL}/knowledge/installation-costs/", "install-costs", sub=True)
        + it("Funding &amp; Grants", f"{BASE_URL}/knowledge/funding/", "funding", sub=True)
        + it("Planning Permission", f"{BASE_URL}/knowledge/planning-permission/", "planning", sub=True)
        + it("Understanding COP &amp; SCOP", f"{BASE_URL}/knowledge/cop-scop/", "cop-scop", sub=True)
        + it("Flow Temperature &amp; Efficiency", f"{BASE_URL}/knowledge/flow-temperature/", "flow-temp", sub=True)
        # Smart Tariffs page (/knowledge/smart-tariffs/) hidden from the menu for now - re-add when ready
        + it("Refrigerant Guide", f"{BASE_URL}/knowledge/refrigerants/", "refrigerants", sub=True)
        + it("FAQ", f"{BASE_URL}/#faq", "faq", sub=True)
        + it("Site Guide", f"{BASE_URL}/#guide", "guide", sub=True)
        + it("Useful Links", f"{BASE_URL}/#links", "links", sub=True)
        + '</div>'
    )
    s_active = active in ("size-calc", "noise-calc")
    s_open = " open" if s_active else ""
    calc_block = (
        f'<button class="burger-item burger-toggle{" active" if s_active else ""}{s_open}" id="s-toggle" aria-expanded="{"true" if s_active else "false"}" aria-controls="s-group" onclick="toggleCalc()">'
        f'Calculators<span class="burger-chevron" aria-hidden="true"></span></button>'
        f'<div class="burger-subgroup{s_open}" id="s-group">'
        + it("Heat Pump Size Calculator", f"{BASE_URL}/heat-pump-size-calculator/", "size-calc", sub=True)
        + it("Noise Calculator", f"{BASE_URL}/heat-pump-noise-calculator/", "noise-calc", sub=True)
        + '</div>'
    )
    c_active = active in ("compare", "analytics", "comparison")
    c_open = " open" if c_active else ""
    c_cls = "burger-item burger-toggle" + (" active" if c_active else "")
    compare_block = (
        f'<button class="{c_cls}{c_open}" id="c-toggle" aria-expanded="{"true" if c_active else "false"}" aria-controls="c-group" onclick="toggleCompare()">'
        f'Compare<span class="burger-chevron" aria-hidden="true"></span></button>'
        f'<div class="burger-subgroup{c_open}" id="c-group">'
        + it("Compare Selected", f"{BASE_URL}/#compare", "compare", sub=True)
        + it("Visualise", f"{BASE_URL}/#analytics", "analytics", sub=True)
        + it("Compare Heat Pumps", f"{BASE_URL}/heat-pump-comparison/", "comparison", sub=True)
        + '</div>'
    )
    return (
        it("Browse - Heat Pumps", f"{BASE_URL}/", "browse")
        + it("Browse - Cylinders &amp; Tanks", f"{BASE_URL}/cylinders/", "cylinders")
        + it("Manufacturers", f"{BASE_URL}/manufacturers/", "manufacturers")
        + compare_block
        + it("Best Heat Pumps", f"{BASE_URL}/best/", "best")
        + it("Heat Pump Finder", f"{BASE_URL}/heat-pump-finder/", "finder")
        + it("Gallery", f"{BASE_URL}/heat-pump-gallery/", "gallery")
        + calc_block
        + knowledge_block
        + it("News &amp; Insight", f"{BASE_URL}/news/", "news")
        + it("About &amp; Contact us", f"{BASE_URL}/about/", "contact")
        + it("Terms of Use", f"{BASE_URL}/terms/", "terms",
             extra=' style="margin-top:auto;border-top:1px solid rgba(255,255,255,.08);font-size:12px;color:rgba(255,255,255,.35)"')
    )

def page(title, description, canonical, body, jsonld_list, og_type="website", active=None, og_image=None, wide=False):
    # Oct 2026 audit: keep <title> within ~60 chars. Google shows the site
    # name separately, so drop the " | Heat Pump Database" suffix when long.
    if len(title) > 60 and title.endswith(f" | {SITE_NAME}"):
        title = title[: -len(f" | {SITE_NAME}")]
    blocks = "\n".join(
        '<script type="application/ld+json">%s</script>' % json.dumps(j, ensure_ascii=False)
        for j in jsonld_list
    )
    if og_image:
        og_image_tag = (f'<meta property="og:image" content="{og_image}">\n'
                         f'<meta property="og:image:width" content="1200">\n'
                         f'<meta property="og:image:height" content="630">\n'
                         f'<meta name="twitter:image" content="{og_image}">\n')
        twitter_card = "summary_large_image"
    else:
        og_image_tag = ""
        twitter_card = "summary"
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="canonical" href="{canonical}">
<script src="/units.js?v=1" defer></script>
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{canonical}">
<meta property="og:site_name" content="{SITE_NAME}">
{og_image_tag}<meta name="twitter:card" content="{twitter_card}">
<link rel="icon" href="/favicon.ico?v=2" sizes="any">
<link rel="icon" type="image/svg+xml" href="/favicon.svg?v=2">
<link rel="icon" type="image/png" sizes="48x48" href="/favicon-48.png?v=2">
<link rel="icon" type="image/png" sizes="96x96" href="/favicon-96.png?v=2">
<link rel="icon" type="image/png" sizes="192x192" href="/favicon-192.png?v=2">
<link rel="apple-touch-icon" href="/apple-touch-icon.png?v=2">
<meta name="theme-color" content="#083F35">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400..700&display=swap">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400..700&display=swap" media="print" onload="this.media='all'">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400..700&display=swap"></noscript>
<style>{CSS}</style>
<link rel="stylesheet" href="/theme-pages.css?v=6">
{blocks}
<script>
window.dataLayer=window.dataLayer||[];
window.gtag=function(){{dataLayer.push(arguments);}};
/* Google Consent Mode v2: Google's consent message (AdSense Privacy & messaging) updates these.
   UK/EEA/Swiss visitors start denied; elsewhere granted (no consent message is shown there). */
gtag('consent','default',{{ad_storage:'denied',ad_user_data:'denied',ad_personalization:'denied',analytics_storage:'denied',region:['AT','BE','BG','HR','CY','CZ','DK','EE','FI','FR','DE','GR','HU','IS','IE','IT','LV','LI','LT','LU','MT','NL','NO','PL','PT','RO','SK','SI','ES','SE','GB','CH'],wait_for_update:500}});
gtag('consent','default',{{ad_storage:'granted',ad_user_data:'granted',ad_personalization:'granted',analytics_storage:'granted'}});
(function(){{var s=document.createElement('script');s.id='ga-script';s.async=true;s.src='https://www.googletagmanager.com/gtag/js?id={GA_MEASUREMENT_ID}';document.head.appendChild(s);}})();
gtag('js',new Date());
gtag('config','{GA_MEASUREMENT_ID}');
function loadGA(){{}}
/* Cookie settings link: reopens Google's consent message so visitors can change their choice */
function cookieSettings(){{window.googlefc=window.googlefc||{{}};googlefc.callbackQueue=googlefc.callbackQueue||[];googlefc.callbackQueue.push(function(){{if(googlefc.showRevocationMessage)googlefc.showRevocationMessage();}});}}
window.cookieSettings=cookieSettings;
function trackOut(){{
  if(typeof window.gtag!=='function')return;
  var a=Array.prototype.slice.call(arguments);
  window.gtag('event','outbound_click',{{link_type:a[0]||'unknown',product_id:a[1],manufacturer:a[2],model:a[3],retailer_name:a[4]||null,click_origin:'static_page'}});
}}
</script>
</head>
<body>
<header class="site"><div class="wrap"><a class="brand" href="{BASE_URL}/" aria-label="Heat Pump Database - home">
<svg class="brand-mark" viewBox="-100 -100 200 200" width="32" height="32" aria-hidden="true" focusable="false"><circle cx="0" cy="0" r="88" fill="none" stroke="#109680" stroke-width="7"/><path d="M -6 -8 Q -12 -56 30 -73 A 5 5 0 0 1 37 -66 Q 4 -48 6 -8 Z" fill="#0B6656"/><path d="M -6 -8 Q -12 -56 30 -73 A 5 5 0 0 1 37 -66 Q 4 -48 6 -8 Z" fill="#0B6656" transform="rotate(60)"/><path d="M -6 -8 Q -12 -56 30 -73 A 5 5 0 0 1 37 -66 Q 4 -48 6 -8 Z" fill="#0B6656" transform="rotate(120)"/><path d="M -6 -8 Q -12 -56 30 -73 A 5 5 0 0 1 37 -66 Q 4 -48 6 -8 Z" fill="#0B6656" transform="rotate(180)"/><path d="M -6 -8 Q -12 -56 30 -73 A 5 5 0 0 1 37 -66 Q 4 -48 6 -8 Z" fill="#0B6656" transform="rotate(240)"/><path d="M -6 -8 Q -12 -56 30 -73 A 5 5 0 0 1 37 -66 Q 4 -48 6 -8 Z" fill="#0B6656" transform="rotate(300)"/><circle cx="0" cy="0" r="16" fill="#0B6656"/><circle cx="0" cy="0" r="5.5" fill="#FFFFFF"/></svg><span class="wm" aria-hidden="true"><span class="wm-bold">heatpump</span><span class="wm-light">database</span></span></a>
<div class="hdr-right"><div class="units-toggle" role="group" aria-label="Display units" data-no-units><button type="button" data-u="metric" aria-pressed="true" title="Metric units (°C, kW, mm, kg)"><span class="ut-l">Metric</span><span class="ut-s">°C</span></button><button type="button" data-u="imperial" aria-pressed="false" title="Imperial units (°F, BTU/h, in, lb)"><span class="ut-l">Imperial</span><span class="ut-s">°F</span></button></div><a class="bmc-btn" href="https://buymeacoffee.com/heatpumpdatabase" target="_blank" rel="noopener" aria-label="Buy me a coffee (opens in a new tab)" title="Free forever - support the site with a coffee" onclick="if(window.gtag)gtag('event','buy_me_a_coffee_click',{{location:'header'}})"><span class="bmc-ico" aria-hidden="true">&#9749;</span><span class="bmc-txt">Buy me a coffee</span></a><button class="burger" id="bbtn" aria-label="Menu" onclick="tB()"><span></span><span></span><span></span></button></div>
<nav class="burger-menu" id="bmenu">{burger_menu(active)}</nav>
</div></header>
<div class="burger-overlay" id="bov" onclick="cB()"></div>
<div class="photo-lightbox" id="photo-lightbox" onclick="closePhotoLightbox()"><button class="photo-lightbox-close" onclick="event.stopPropagation();closePhotoLightbox()" aria-label="Close">&#10005;</button><img id="photo-lightbox-img" alt="" onclick="event.stopPropagation()"></div>
<main><div class="wrap{' wrap-wide' if wide else ''}">
{body}
</div></main>
<footer class="site"><div class="wrap">
<p>{SITE_NAME} &middot; A free, searchable database of UK heat pumps \u2014 no subscription. Always confirm specifications with the manufacturer before purchase.</p>
<p style="margin-top:6px"><a href="{BASE_URL}/">Search the full database</a> &middot; <a href="{BASE_URL}/manufacturers/">All manufacturers</a> &middot; <a href="{BASE_URL}/knowledge/what-is-a-heat-pump/">What is a heat pump?</a> &middot; <a href="{BASE_URL}/knowledge/installation-costs/">Installation costs</a> &middot; <a href="{BASE_URL}/knowledge/refrigerants/">Refrigerant guide</a> &middot; <a href="{BASE_URL}/knowledge/cop-scop/">COP &amp; SCOP</a> &middot; <a href="{BASE_URL}/knowledge/flow-temperature/">Flow temperature</a> &middot; <a href="{BASE_URL}/knowledge/smart-tariffs/">Smart tariffs</a> &middot; <a href="{BASE_URL}/heat-pump-size-calculator/">Size calculator</a> &middot; <a href="{BASE_URL}/heat-pump-noise-calculator/">Noise calculator</a> &middot; <a href="{BASE_URL}/news/">News &amp; Insight</a></p>
<p style="margin-top:6px"><a href="{BASE_URL}/about/">About</a> &middot; <a href="{BASE_URL}/contact/">Contact</a> &middot; <a href="{BASE_URL}/privacy-policy/">Privacy policy</a> &middot; <a href="{BASE_URL}/terms/">Terms of use</a> &middot; <a href="#" onclick="cookieSettings();return false">Cookie settings</a></p>
</div></footer>
<script>function tB(){{['bbtn','bmenu','bov'].forEach(function(i){{document.getElementById(i).classList.toggle('open')}})}}function cB(){{['bbtn','bmenu','bov'].forEach(function(i){{document.getElementById(i).classList.remove('open')}})}}function toggleKnowledge(){{var t=document.getElementById('k-toggle'),g=document.getElementById('k-group');var open=!g.classList.contains('open');t.classList.toggle('open',open);g.classList.toggle('open',open);t.setAttribute('aria-expanded',open);}}function toggleCalc(){{var t=document.getElementById('s-toggle'),g=document.getElementById('s-group');var open=!g.classList.contains('open');t.classList.toggle('open',open);g.classList.toggle('open',open);t.setAttribute('aria-expanded',open);}}function toggleCompare(){{var t=document.getElementById('c-toggle'),g=document.getElementById('c-group');var open=!g.classList.contains('open');t.classList.toggle('open',open);g.classList.toggle('open',open);t.setAttribute('aria-expanded',open);}}function openPhotoLightbox(src,alt){{var lb=document.getElementById('photo-lightbox');var img=document.getElementById('photo-lightbox-img');img.src=src;img.alt=alt||'';lb.classList.add('open');document.body.style.overflow='hidden';}}function closePhotoLightbox(){{var lb=document.getElementById('photo-lightbox');lb.classList.remove('open');document.getElementById('photo-lightbox-img').removeAttribute('src');document.body.style.overflow='';}}document.addEventListener('keydown',function(e){{if(e.key==='Escape')closePhotoLightbox();}});</script>
<script src="/theme.js?v=5"></script>
</body>
</html>
"""

def crumbs(items):
    parts = []
    for i, (label, href) in enumerate(items):
        if href and i < len(items) - 1:
            parts.append(f'<a href="{href}">{esc(label)}</a>')
        else:
            parts.append(f'<span>{esc(label)}</span>')
    return '<nav class="crumbs">' + ' &rsaquo; '.join(parts) + '</nav>'

def breadcrumb_jsonld(items, self_url=None):
    out = []
    n = len(items)
    for i, (label, href) in enumerate(items):
        li = {"@type": "ListItem", "position": i + 1, "name": label}
        u = href or (self_url if i == n - 1 else None)
        if u:
            li["item"] = u
        out.append(li)
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": out}

# ───────────────────────── Page renderers ─────────────────────────
# Total number of products in the current build; set in main() and used in the
# product meta description. Module-level so render_product() can see it.
TOTAL_PRODUCTS = 0

LOGO_SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "logos")
LOGO_OUT_DIR = "images/manufacturers"
LOGO_MAX_PX = 512
LOGO_EXT_PRIORITY = [".svg", ".png", ".webp", ".avif", ".jpg", ".jpeg", ".gif"]

# A small curated palette (not random/ugly hues) used to give each generated
# wordmark badge a distinct, deterministic background color per manufacturer.
BADGE_PALETTE = [
    "#0F2B2B", "#0f8a80", "#2b6cb0", "#6b46c1", "#b7402a",
    "#1f7a4d", "#a0522d", "#4a5568", "#2c7a7b", "#8a5a2b",
]

def _badge_color(name):
    h = 0
    for ch in name:
        h = (h * 31 + ord(ch)) & 0xFFFFFFFF
    return BADGE_PALETTE[h % len(BADGE_PALETTE)]

def _badge_label(name):
    """Short label for the generated badge: initials for multi-word names,
    first 4 chars for single-word names (keeps it legible at small sizes)."""
    words = [w for w in re.split(r"[\s-]+", name) if w]
    if len(words) >= 2:
        return "".join(w[0] for w in words[:3]).upper()
    return name[:4].upper()

def _badge_svg(name):
    color = _badge_color(name)
    label = esc(_badge_label(name))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">'
            f'<rect width="64" height="64" rx="12" fill="{color}"/>'
            f'<text x="32" y="40" font-family="Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif" font-size="22" '
            f'font-weight="700" fill="#fff" text-anchor="middle">{label}</text></svg>')

_LOGO_CACHE = {}

def get_og_image(mfr=None):
    """Return the social-share (og:image) URL for a page. Looks up a per-
    manufacturer/product-range override in OG_IMAGE_BY_MFR first, falling back
    to the site-wide default photo. Adding a real per-range image later requires
    no code change - just add the file under images/ and register it in
    OG_IMAGE_BY_MFR, mirroring get_logo_url() below.
    """
    if mfr and mfr in OG_IMAGE_BY_MFR:
        return f"{BASE_URL}/{OG_IMAGE_BY_MFR[mfr]}"
    return DEFAULT_OG_IMAGE

def get_logo_url(mfr):
    """Return the site-relative URL for a manufacturer's logo, writing the file
    into the build output the first time it's needed. Prefers a real logo file
    dropped in ./logos/{slug}.{ext} (svg/png/webp/jpg, checked in that order);
    falls back to a generated text/wordmark badge (no external assets, no
    copyright exposure) so every manufacturer always has *something* to show.
    Swapping in a real logo later requires no code change - just add the file
    and rebuild.
    """
    if mfr in _LOGO_CACHE:
        return _LOGO_CACHE[mfr]
    slug = slugify(mfr)
    out_rel = None
    for ext in LOGO_EXT_PRIORITY:
        src = os.path.join(LOGO_SRC_DIR, slug + ext)
        if os.path.isfile(src):
            out_rel = f"{LOGO_OUT_DIR}/{slug}{ext}"
            if ext != ".svg":
                # Raster logos are shown at 26-64 px, so ship a small WebP
                # (longest side 512 px) instead of the full-size original.
                try:
                    from PIL import Image
                    with Image.open(src) as im:
                        im = im.convert("RGBA")
                        im.thumbnail((LOGO_MAX_PX, LOGO_MAX_PX), Image.LANCZOS)
                        out_rel = f"{LOGO_OUT_DIR}/{slug}.webp"
                        dest = os.path.join(ROOT, out_rel)
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        im.save(dest, "WEBP", quality=88, method=6)
                    break
                except Exception:
                    out_rel = f"{LOGO_OUT_DIR}/{slug}{ext}"
            dest = os.path.join(ROOT, out_rel)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(src, dest)
            break
    if out_rel is None:
        out_rel = f"{LOGO_OUT_DIR}/{slug}.svg"
        write(os.path.join(ROOT, out_rel), _badge_svg(mfr))
    url = f"{BASE_URL}/{out_rel}"
    _LOGO_CACHE[mfr] = url
    return url

# ─── Per-product photos (real SKU photography, opt-in per manufacturer) ───
# Mirrors get_logo_url() above: drop a file under ./product-images/ and register
# it here (keyed by product_code) - no other code change needed. Several SKUs
# that are cosmetically identical (e.g. different capacity variants sharing one
# physical casing) can point at the same source file.
PRODUCT_IMAGE_SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "product-images")
PRODUCT_IMAGE_OUT_DIR = "images/products"
PRODUCT_IMAGE_BY_CODE = {
    # ── Bexie ───────────────────────────────────────────────────────────
    # One photo supplied by Bexie for the 8-16 kW monobloc casing (1-phase
    # V8-V16 WR1P and 3-phase V12-V16 WR3P share it - same recorded H x W x D).
    # V4/V6 use a smaller casing, so they have no photo yet.
    "BEMHP-V8WR1P": "bexie-bemhp-v8-16-monobloc.webp",
    "BEMHP-V10WR1P": "bexie-bemhp-v8-16-monobloc.webp",
    "BEMHP-V12WR1P": "bexie-bemhp-v8-16-monobloc.webp",
    "BEMHP-V14WR1P": "bexie-bemhp-v8-16-monobloc.webp",
    "BEMHP-V16WR1P": "bexie-bemhp-v8-16-monobloc.webp",
    "BEMHP-V12WR3P": "bexie-bemhp-v8-16-monobloc.webp",
    "BEMHP-V14WR3P": "bexie-bemhp-v8-16-monobloc.webp",
    "BEMHP-V16WR3P": "bexie-bemhp-v8-16-monobloc.webp",
    # ── Exinda ──────────────────────────────────────────────────────────
    # 4 ton R32 EVI unit; tonnage and refrigerant match the FBMBHFT3B1 submittal sheet.
    "FBMBHFT3B1": "exinda-4ton-r32-evi-air-to-water.webp",
    # ── Amitime ─────────────────────────────────────────────────────────
    # Three views per range, keyed by product_code (first entry is the hero
    # shot). Every size within a range shares one outdoor unit, which the
    # recorded H x W x D confirms. The three EcoSTAR R290 Pro ranges without
    # photographs of their own (M-AIO, M-CB, M-FM) reuse the Pro M-HB set:
    # all four Pro ranges share an identical set of casings.
    "EcoSTAR Pro 08M-AIO":     ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 08M-CB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 08M-FM":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 08M-HB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 12M-AIO":     ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 12M-CB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 12M-FM":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 12M-HB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 15M-AIO":     ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 15M-CB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 15M-FM":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 15M-HB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 20M-AIO":     ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 20M-CB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 20M-FM":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR Pro 20M-HB":      ["amitime-ecostar-r290-series-pro-m-hb1.webp", "amitime-ecostar-r290-series-pro-m-hb2.webp", "amitime-ecostar-r290-series-pro-m-hb3.webp"],
    "EcoSTAR06M-AIO":          ["amitime-r290-ecostar-m-aio-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps3.webp"],
    "EcoSTAR06M-CB":           ["amitime-r290-ecostar-m-cb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps3.webp"],
    "EcoSTAR06M-FM":           ["amitime-r290-ecostar-m-fm-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps3.webp"],
    "EcoSTAR06M-HB":           ["amitime-r290-ecostar-m-hb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps3.webp"],
    "EcoSTAR08M-AIO":          ["amitime-r290-ecostar-m-aio-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps3.webp"],
    "EcoSTAR08M-CB":           ["amitime-r290-ecostar-m-cb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps3.webp"],
    "EcoSTAR08M-FM":           ["amitime-r290-ecostar-m-fm-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps3.webp"],
    "EcoSTAR08M-HB":           ["amitime-r290-ecostar-m-hb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps3.webp"],
    "EcoSTAR12M-AIO":          ["amitime-r290-ecostar-m-aio-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps3.webp"],
    "EcoSTAR12M-CB":           ["amitime-r290-ecostar-m-cb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps3.webp"],
    "EcoSTAR12M-FM":           ["amitime-r290-ecostar-m-fm-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps3.webp"],
    "EcoSTAR12M-HB":           ["amitime-r290-ecostar-m-hb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps3.webp"],
    "EcoSTAR15M-AIO":          ["amitime-r290-ecostar-m-aio-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-aio-range-residential-heat-pumps3.webp"],
    "EcoSTAR15M-CB":           ["amitime-r290-ecostar-m-cb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-cb-range-residential-heat-pumps3.webp"],
    "EcoSTAR15M-FM":           ["amitime-r290-ecostar-m-fm-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-fm-range-residential-heat-pumps3.webp"],
    "EcoSTAR15M-HB":           ["amitime-r290-ecostar-m-hb-range-residential-heat-pumps1.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps2.webp", "amitime-r290-ecostar-m-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR06M-AIO":         ["amitime-r32-heatstar-m-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR06M-CB":          ["amitime-r32-heatstar-m-cb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps3.webp"],
    "HeatSTAR06M-FM":          ["amitime-r32-heatstar-m-fm-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps3.webp"],
    "HeatSTAR06M-HB":          ["amitime-r32-heatstar-m-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR06S-AIO":         ["amitime-r32-heatstar-s-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR06S-HB":          ["amitime-r32-heatstar-s-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR09M-AIO":         ["amitime-r32-heatstar-m-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR09M-CB":          ["amitime-r32-heatstar-m-cb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps3.webp"],
    "HeatSTAR09M-FM":          ["amitime-r32-heatstar-m-fm-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps3.webp"],
    "HeatSTAR09M-HB":          ["amitime-r32-heatstar-m-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR09S-AIO":         ["amitime-r32-heatstar-s-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR09S-HB":          ["amitime-r32-heatstar-s-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR12M-AIO":         ["amitime-r32-heatstar-m-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR12M-CB":          ["amitime-r32-heatstar-m-cb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps3.webp"],
    "HeatSTAR12M-FM":          ["amitime-r32-heatstar-m-fm-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps3.webp"],
    "HeatSTAR12M-HB":          ["amitime-r32-heatstar-m-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR12S-AIO":         ["amitime-r32-heatstar-s-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR12S-HB":          ["amitime-r32-heatstar-s-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR15M-AIO":         ["amitime-r32-heatstar-m-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR15M-CB":          ["amitime-r32-heatstar-m-cb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps3.webp"],
    "HeatSTAR15M-FM":          ["amitime-r32-heatstar-m-fm-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps3.webp"],
    "HeatSTAR15M-HB":          ["amitime-r32-heatstar-m-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR15S-AIO":         ["amitime-r32-heatstar-s-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR15S-HB":          ["amitime-r32-heatstar-s-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR19M-AIO":         ["amitime-r32-heatstar-m-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR19M-CB":          ["amitime-r32-heatstar-m-cb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-cb-range-residential-heat-pumps3.webp"],
    "HeatSTAR19M-FM":          ["amitime-r32-heatstar-m-fm-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-fm-range-residential-heat-pumps3.webp"],
    "HeatSTAR19M-HB":          ["amitime-r32-heatstar-m-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-m-hb-range-residential-heat-pumps3.webp"],
    "HeatSTAR19S-AIO":         ["amitime-r32-heatstar-s-aio-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-aio-range-residential-heat-pumps3.webp"],
    "HeatSTAR19S-HB":          ["amitime-r32-heatstar-s-hb-range-residential-heat-pumps1.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps2.webp", "amitime-r32-heatstar-s-hb-range-residential-heat-pumps3.webp"],
    "PowerSTAR 45M":           ["amitime-powerstar-series-commercial-heat-pumps-b.webp", "amitime-powerstar-series-commercial-heat-pumps-c.webp", "amitime-powerstar-series-commercial-heat-pumps4.webp"],
    "PowerSTAR 90M":           ["amitime-powerstar-series-commercial-heat-pumps-b.webp", "amitime-powerstar-series-commercial-heat-pumps-c.webp", "amitime-powerstar-series-commercial-heat-pumps4.webp"],
    # ── Carrier ─────────────────────────────────────────────────────────
    # One product shot per range from Carrier, applied to every size in it.
    # AquaSnap 30FQ 4-pipe air-to-water units, all sizes.
    # AquaSnap 30RQ 017/021 only (two-fan vertical casing); 026-040 and R-series sizes use different casings, left without a photo.
    # AquaSnap 30WG water-cooled units.
    # AquaSnap 30WI (no-panel render).
    # AquaSnap 61AQ R290 air-to-water.
    # AquaSnap 61WG water-source.
    # AquaSnap 61CG water-source.
    # AquaForce 61CW family: 61CW-D, 61CW-Z and 61CWTD.
    # 30XW-PZE screw units.
    # 30XW-V variable-speed screw units.
    # 30XW-VZE variable-speed screw units (HFO).
    # 61XWH-ZE fixed-speed range incl. the L (61XWHLZE) and H (61XWHHZE) temperature versions - same casing/dimensions.
    # 61XWH-VZE variable-speed range incl. 61XWHLVZE 7/15.
    "30FQ 045 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 051 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 068 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 075 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 091 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 110 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 115 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 135 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 150 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 161 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 179 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 201 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 230 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 231 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 265 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 295 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 321 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 351 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 395 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30FQ 445 HALSRVP4U": "carrier-aquasnap-30fq.webp",
    "30RQ 017": "carrier-aquasnap-30rq-017-021.webp",
    "30RQ 021": "carrier-aquasnap-30rq-017-021.webp",
    "30WG 020": "carrier-aquasnap-30wg.webp",
    "30WG 025": "carrier-aquasnap-30wg.webp",
    "30WG 030": "carrier-aquasnap-30wg.webp",
    "30WG 035": "carrier-aquasnap-30wg.webp",
    "30WG 040": "carrier-aquasnap-30wg.webp",
    "30WG 045": "carrier-aquasnap-30wg.webp",
    "30WG 050": "carrier-aquasnap-30wg.webp",
    "30WG 060": "carrier-aquasnap-30wg.webp",
    "30WG 070": "carrier-aquasnap-30wg.webp",
    "30WG 080": "carrier-aquasnap-30wg.webp",
    "30WG 090": "carrier-aquasnap-30wg.webp",
    "30WG 110": "carrier-aquasnap-30wg.webp",
    "30WG 120": "carrier-aquasnap-30wg.webp",
    "30WG 140": "carrier-aquasnap-30wg.webp",
    "30WG 150": "carrier-aquasnap-30wg.webp",
    "30WG 170": "carrier-aquasnap-30wg.webp",
    "30WG 190": "carrier-aquasnap-30wg.webp",
    "30WI 1000 V": "carrier-aquasnap-30wi.webp",
    "30WI 1100 V": "carrier-aquasnap-30wi.webp",
    "30WI 1200 V": "carrier-aquasnap-30wi.webp",
    "30WI 700 V": "carrier-aquasnap-30wi.webp",
    "30WI 800 V": "carrier-aquasnap-30wi.webp",
    "30WI 900 V": "carrier-aquasnap-30wi.webp",
    "30XWHPZE 1001": "carrier-30xw-pze.webp",
    "30XWHPZE 1101": "carrier-30xw-pze.webp",
    "30XWHPZE 301": "carrier-30xw-pze.webp",
    "30XWHPZE 401": "carrier-30xw-pze.webp",
    "30XWHPZE 451": "carrier-30xw-pze.webp",
    "30XWHPZE 551": "carrier-30xw-pze.webp",
    "30XWHPZE 601": "carrier-30xw-pze.webp",
    "30XWHPZE 651": "carrier-30xw-pze.webp",
    "30XWHPZE 801": "carrier-30xw-pze.webp",
    "30XWHPZE 901": "carrier-30xw-pze.webp",
    "30XWHV 1150": "carrier-30xw-v.webp",
    "30XWHV 1280": "carrier-30xw-v.webp",
    "30XWHV 1470": "carrier-30xw-v.webp",
    "30XWHV 1570": "carrier-30xw-v.webp",
    "30XWHV 1710": "carrier-30xw-v.webp",
    "30XWHV 580": "carrier-30xw-v.webp",
    "30XWHV 630": "carrier-30xw-v.webp",
    "30XWHV 810": "carrier-30xw-v.webp",
    "30XWHV 880": "carrier-30xw-v.webp",
    "30XWHVZE 1001A": "carrier-30xw-vze.webp",
    "30XWHVZE 1101A": "carrier-30xw-vze.webp",
    "30XWHVZE 1201A": "carrier-30xw-vze.webp",
    "30XWHVZE 1301A": "carrier-30xw-vze.webp",
    "30XWHVZE 1401A": "carrier-30xw-vze.webp",
    "30XWHVZE 1601A": "carrier-30xw-vze.webp",
    "30XWHVZE 451A": "carrier-30xw-vze.webp",
    "30XWHVZE 501A": "carrier-30xw-vze.webp",
    "30XWHVZE 601A": "carrier-30xw-vze.webp",
    "30XWHVZE 651A": "carrier-30xw-vze.webp",
    "30XWHVZE 851A": "carrier-30xw-vze.webp",
    "61AQ 040P": "carrier-aquasnap-61aq.webp",
    "61AQ 050P": "carrier-aquasnap-61aq.webp",
    "61AQ 060P": "carrier-aquasnap-61aq.webp",
    "61AQ 070P": "carrier-aquasnap-61aq.webp",
    "61AQ 080P": "carrier-aquasnap-61aq.webp",
    "61AQ 100P": "carrier-aquasnap-61aq.webp",
    "61AQ 120P": "carrier-aquasnap-61aq.webp",
    "61AQ 140P": "carrier-aquasnap-61aq.webp",
    "61CG-A100": "carrier-aquasnap-61cg.webp",
    "61CG-A130": "carrier-aquasnap-61cg.webp",
    "61CW-D130": "carrier-aquaforce-61cw.webp",
    "61CW-D190": "carrier-aquaforce-61cw.webp",
    "61CW-D240": "carrier-aquaforce-61cw.webp",
    "61CW-D320": "carrier-aquaforce-61cw.webp",
    "61CW-D540": "carrier-aquaforce-61cw.webp",
    "61CW-Z392": "carrier-aquaforce-61cw.webp",
    "61CW-Z472": "carrier-aquaforce-61cw.webp",
    "61CW-Z572": "carrier-aquaforce-61cw.webp",
    "61CW-Z742": "carrier-aquaforce-61cw.webp",
    "61CWTD110": "carrier-aquaforce-61cw.webp",
    "61CWTD160": "carrier-aquaforce-61cw.webp",
    "61CWTD210": "carrier-aquaforce-61cw.webp",
    "61CWTD280": "carrier-aquaforce-61cw.webp",
    "61CWTD430": "carrier-aquaforce-61cw.webp",
    "61WG 020": "carrier-aquasnap-61wg.webp",
    "61WG 025": "carrier-aquasnap-61wg.webp",
    "61WG 030": "carrier-aquasnap-61wg.webp",
    "61WG 035": "carrier-aquasnap-61wg.webp",
    "61WG 040": "carrier-aquasnap-61wg.webp",
    "61WG 045": "carrier-aquasnap-61wg.webp",
    "61WG 050": "carrier-aquasnap-61wg.webp",
    "61WG 060": "carrier-aquasnap-61wg.webp",
    "61WG 070": "carrier-aquasnap-61wg.webp",
    "61WG 080": "carrier-aquasnap-61wg.webp",
    "61WG 090": "carrier-aquasnap-61wg.webp",
    "61WG 110": "carrier-aquasnap-61wg.webp",
    "61WG 120": "carrier-aquasnap-61wg.webp",
    "61WG 140": "carrier-aquasnap-61wg.webp",
    "61WG 150": "carrier-aquasnap-61wg.webp",
    "61WG 170": "carrier-aquasnap-61wg.webp",
    "61WG 190": "carrier-aquasnap-61wg.webp",
    "61XWH-VZE 15": "carrier-61xwh-vze.webp",
    "61XWH-VZE 7": "carrier-61xwh-vze.webp",
    "61XWH-ZE 10": "carrier-61xwh-ze.webp",
    "61XWH-ZE 14": "carrier-61xwh-ze.webp",
    "61XWH-ZE 15": "carrier-61xwh-ze.webp",
    "61XWH-ZE 17": "carrier-61xwh-ze.webp",
    "61XWH-ZE 3": "carrier-61xwh-ze.webp",
    "61XWH-ZE 5": "carrier-61xwh-ze.webp",
    "61XWH-ZE 7": "carrier-61xwh-ze.webp",
    "61XWHHZE 10": "carrier-61xwh-ze.webp",
    "61XWHHZE 14": "carrier-61xwh-ze.webp",
    "61XWHHZE 15": "carrier-61xwh-ze.webp",
    "61XWHHZE 17": "carrier-61xwh-ze.webp",
    "61XWHHZE 3": "carrier-61xwh-ze.webp",
    "61XWHHZE 5": "carrier-61xwh-ze.webp",
    "61XWHHZE 7": "carrier-61xwh-ze.webp",
    "61XWHLVZE 15": "carrier-61xwh-vze.webp",
    "61XWHLVZE 7": "carrier-61xwh-vze.webp",
    "61XWHLZE 10": "carrier-61xwh-ze.webp",
    "61XWHLZE 14": "carrier-61xwh-ze.webp",
    "61XWHLZE 15": "carrier-61xwh-ze.webp",
    "61XWHLZE 17": "carrier-61xwh-ze.webp",
    "61XWHLZE 3": "carrier-61xwh-ze.webp",
    "61XWHLZE 5": "carrier-61xwh-ze.webp",
    "61XWHLZE 7": "carrier-61xwh-ze.webp",
    # Carrier 30RQ larger casings (added 7 Oct): 026-040-A, 040R-160R, and 30RQP 165R-1040R (Carrier size-410 render, used for the whole 30RQP range).
    "30RQ 026-A": "carrier-aquasnap-30rq-026-040.webp",
    "30RQ 033-A": "carrier-aquasnap-30rq-026-040.webp",
    "30RQ 040-A": "carrier-aquasnap-30rq-026-040.webp",
    "30RQ 040R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 045R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 050R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 060R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 070R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 080R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 090R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 100R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 120R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 140R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQ 160R": "carrier-aquasnap-30rq-040r-160r.webp",
    "30RQP 165R": "carrier-aquasnap-30rqp.webp",
    "30RQP 180R": "carrier-aquasnap-30rqp.webp",
    "30RQP 210R": "carrier-aquasnap-30rqp.webp",
    "30RQP 230R": "carrier-aquasnap-30rqp.webp",
    "30RQP 270R": "carrier-aquasnap-30rqp.webp",
    "30RQP 310R": "carrier-aquasnap-30rqp.webp",
    "30RQP 330R": "carrier-aquasnap-30rqp.webp",
    "30RQP 370R": "carrier-aquasnap-30rqp.webp",
    "30RQP 400R": "carrier-aquasnap-30rqp.webp",
    "30RQP 430R": "carrier-aquasnap-30rqp.webp",
    "30RQP 470R": "carrier-aquasnap-30rqp.webp",
    "30RQP 520R": "carrier-aquasnap-30rqp.webp",
    "30RQP 570R": "carrier-aquasnap-30rqp.webp",
    "30RQP 610R": "carrier-aquasnap-30rqp.webp",
    "30RQP 680R": "carrier-aquasnap-30rqp.webp",
    "30RQP 740R": "carrier-aquasnap-30rqp.webp",
    "30RQP 800R": "carrier-aquasnap-30rqp.webp",
    "30RQP 860R": "carrier-aquasnap-30rqp.webp",
    "30RQP 940R": "carrier-aquasnap-30rqp.webp",
    "30RQP 1040R": "carrier-aquasnap-30rqp.webp",
    # ── Bosch ───────────────────────────────────────────────────────────
    # Compress 2000 AWF: three casings matched by recorded H x W (4-6 kW 717x1295; 8-16 kW 864x1385; 18-30 kW 1557 two-fan).
    # Compress 5800i AW: front/left/right shots, all sizes share one casing. Compress 7001i AW: one product shot + Quiet Mark shot, all sizes
    # (7000i AW 9kW left without a photo - older design).
    "7738602277": "bosch-compress-2000-awf-4-6kw.webp",
    "7738602278": "bosch-compress-2000-awf-4-6kw.webp",
    "7738602279": "bosch-compress-2000-awf-8-16kw.webp",
    "7738602280": "bosch-compress-2000-awf-8-16kw.webp",
    "7738602281": "bosch-compress-2000-awf-8-16kw.webp",
    "7738602282": "bosch-compress-2000-awf-8-16kw.webp",
    "7738602283": "bosch-compress-2000-awf-8-16kw.webp",
    "7738602287": "bosch-compress-2000-awf-18-30kw.webp",
    "7738602288": "bosch-compress-2000-awf-18-30kw.webp",
    "7738602289": "bosch-compress-2000-awf-18-30kw.webp",
    "7738602290": "bosch-compress-2000-awf-18-30kw.webp",
    "8738213464": ["bosch-compress-5800i-aw-front.webp", "bosch-compress-5800i-aw-left.webp", "bosch-compress-5800i-aw-right.webp"],
    "8738213465": ["bosch-compress-5800i-aw-front.webp", "bosch-compress-5800i-aw-left.webp", "bosch-compress-5800i-aw-right.webp"],
    "8738213466": ["bosch-compress-5800i-aw-front.webp", "bosch-compress-5800i-aw-left.webp", "bosch-compress-5800i-aw-right.webp"],
    "CS5800iAW 4 OR-S": ["bosch-compress-5800i-aw-front.webp", "bosch-compress-5800i-aw-left.webp", "bosch-compress-5800i-aw-right.webp"],
    "CS5800iAW 5 OR-S": ["bosch-compress-5800i-aw-front.webp", "bosch-compress-5800i-aw-left.webp", "bosch-compress-5800i-aw-right.webp"],
    "CS5800iAW 7 OR-S": ["bosch-compress-5800i-aw-front.webp", "bosch-compress-5800i-aw-left.webp", "bosch-compress-5800i-aw-right.webp"],
    "8738210255": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    "8738210256": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    "7738602089": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    "7738601998": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    "CS7001iAW 5 OR-S": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    "CS7001iAW 7 OR-S": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    "CS7001iAW 9 OR-S": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    "CS7001iAW 13 OR-S": ["bosch-compress-7001i-aw.webp", "bosch-compress-7001i-aw-quiet-mark.webp"],
    # Compress 3400i AWS 6-10 kW (864 x 975 casing, matches the near-square product shot); the 4 kW (609 x 976, shorter casing) is left without a photo.
    "CS3400iAWS 6 OR-S": "bosch-compress-3400i-aws.webp",
    "CS3400iAWS 8 OR-S": "bosch-compress-3400i-aws.webp",
    "CS3400iAWS 10 OR-S": "bosch-compress-3400i-aws.webp",
    # ── Clivet ──────────────────────────────────────────────────────────
    # One render per range, applied to every capacity in that range (the
    # cabinet is identical across outputs within a range). Spinchiller4 is
    # deliberately split: the supplied render is the 900 kW Large machine,
    # so it is registered against the Large Excellence/Premium sizes only -
    # the 225-685 kW Spinchiller4 Premium/Excellence units have a visibly
    # different fan count and are left without a photo rather than given a
    # misleading one.
    "DSDH-P AQ 1 S 190": ["clivet-aqua-f-1.jpg", "clivet-aqua-f-2.webp"],
    "DSDH-P AQ 1 S 190S": ["clivet-aqua-f-1.jpg", "clivet-aqua-f-2.webp"],
    "DSDH-P AQ 1 S 300": ["clivet-aqua-f-1.jpg", "clivet-aqua-f-2.webp"],
    "DSDH-P AQ 1 S 300S": ["clivet-aqua-f-1.jpg", "clivet-aqua-f-2.webp"],
    "WSAN-YSC4 260.8": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 290.8": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 315.9": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 320.8": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 345.9": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 370.10": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 420.12": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 450.12": "clivet-spinchiller4-large.jpg",
    "WSAN-YSC4 480.12": "clivet-spinchiller4-large.jpg",
    "WiSAN-P 14.1": "clivet-thunder.png",
    "WiSAN-P 16.1": "clivet-thunder.png",
    "WiSAN-P 18.1": "clivet-thunder.png",
    "WiSAN-P 19.1": "clivet-thunder.png",
    "WiSAN-P 20.1": "clivet-thunder.png",
    "WiSAN-P 25.2": "clivet-thunder.png",
    "WiSAN-P 30.2": "clivet-thunder.png",
    "WiSAN-PME 1 S 2.1": ["clivet-edge-f-1.jpg", "clivet-edge-f-2.jpg"],
    "WiSAN-PME 1 S 3.1": ["clivet-edge-f-1.jpg", "clivet-edge-f-2.jpg"],
    "WiSAN-PME 1 S 4.1": ["clivet-edge-f-1.jpg", "clivet-edge-f-2.jpg"],
    "WiSAN-PME 1 S 5.1": ["clivet-edge-f-1.jpg", "clivet-edge-f-2.jpg"],
    "WiSAN-PME 1 S 6.1": ["clivet-edge-f-1.jpg", "clivet-edge-f-2.jpg"],
    "WiSAN-PME 1 S 7.1": ["clivet-edge-f-1.jpg", "clivet-edge-f-2.jpg"],
    "WiSAN-PME 1 S 8.1": ["clivet-edge-f-1.jpg", "clivet-edge-f-2.jpg"],
    "WiSAN-PMP 1 S 12.1": "clivet-edge-pro-l.jpg",
    "WiSAN-PMP 1 S 14.1": "clivet-edge-pro-l.jpg",
    "WiSAN-PMP 1 S 2.1": "clivet-edge-pro.jpg",
    "WiSAN-PMP 1 S 3.1": "clivet-edge-pro.jpg",
    "WiSAN-PMP 1 S 4.1": "clivet-edge-pro.jpg",
    "WiSAN-PMP 1 S 5.1": "clivet-edge-pro.jpg",
    "WiSAN-PMP 1 S 6.1": "clivet-edge-pro.jpg",
    "WiSAN-PMP 1 S 7.1": "clivet-edge-pro.jpg",
    "WiSAN-PMP 1 S 8.1": "clivet-edge-pro.jpg",
    "WiSAN-YEE1 45.4": "clivet-large-evo.png",
    "WiSAN-YEE1 50.4": "clivet-large-evo.png",
    "WiSAN-YEE1 55.4": "clivet-large-evo.png",
    "WiSAN-YEE1 60.4": "clivet-large-evo.png",
    "WiSAN-YEE1 65.4": "clivet-large-evo.png",
    "WiSAN-YEE1 70.4": "clivet-large-evo.png",
    "WiSAN-YEE1 75.4": "clivet-large-evo.png",
    "WiSAN-YEE1 80.4": "clivet-large-evo.png",
    "WiSAN-YEE1 85.4": "clivet-large-evo.png",
    "WiSAN-YEE1 PL 20.2": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 25.2": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 30.2": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 35.2": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 40.2": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 45.2": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 50.2": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 55.4": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 60.4": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 65.4": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 70.4": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 75.4": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 80.4": "clivet-large-evo-pl.png",
    "WiSAN-YEE1 PL 85.4": "clivet-large-evo-pl.png",
    "WiSAN-YSE1 SC-EXC 10.1": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 12.1": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 14.1": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 16.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 18.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 22.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 30.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 35.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 43.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-EXC 45.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 10.1": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 12.1": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 14.1": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 16.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 18.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 22.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 30.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 35.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 40.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 45.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 50.2": "clivet-sheen-evo-2.png",
    "WiSAN-YSE1 SC-PRM 55.2": "clivet-sheen-evo-2.png",
    # Viessmann ground-source families: one product shot per range, applied to
    # every capacity in that range (the cabinet is identical across outputs).
    "Vitocal 300-G BWC 301.C06": "viessmann-vitocal-300g.png",
    "Vitocal 300-G BWC 301.C12": "viessmann-vitocal-300g.png",
    "Vitocal 300-G BWC 301.C16": "viessmann-vitocal-300g.png",
    "Vitocal 300-G Pro BW 301.B090": ["viessmann-vitocal-300g-pro-1.png", "viessmann-vitocal-300g-pro-2.jpg"],
    "Vitocal 300-G Pro BW 301.B120": ["viessmann-vitocal-300g-pro-1.png", "viessmann-vitocal-300g-pro-2.jpg"],
    "Vitocal 300-G Pro BW 302.B090": ["viessmann-vitocal-300g-pro-1.png", "viessmann-vitocal-300g-pro-2.jpg"],
    "Vitocal 300-G Pro BW 302.B120": ["viessmann-vitocal-300g-pro-1.png", "viessmann-vitocal-300g-pro-2.jpg"],
    "Vitocal 300-G Pro BW 302.B150": ["viessmann-vitocal-300g-pro-1.png", "viessmann-vitocal-300g-pro-2.jpg"],
    "Vitocal 300-G Pro BW 302.B180": ["viessmann-vitocal-300g-pro-1.png", "viessmann-vitocal-300g-pro-2.jpg"],
    "Vitocal 300-G Pro BW 302.B250": ["viessmann-vitocal-300g-pro-1.png", "viessmann-vitocal-300g-pro-2.jpg"],
    "Vitocal 350-G Pro BW 352.A027": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A034": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A056": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A076": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A097": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A114": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A132": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A155": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A170": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    "Vitocal 350-G Pro BW 352.A197": ["viessmann-vitocal-350g-1.png", "viessmann-vitocal-350g-2.jpg"],
    # Viessmann (supplied Aug 2026). Vitocal 150-A and 200-A each use two
    # cabinets: a single-fan low unit for 4/6/8 kW and a taller twin-fan unit
    # on a floor stand from 10 kW up - confirmed from the photos, not the
    # filenames. Viessmann ships the same photo for the standard, compact and
    # hybrid variants (the three supplied files are byte-identical), so one
    # image serves all of them. 400V models share their 230V sibling's photo.
    "Vitocal 150-A04": ["viessmann-vitocal-150a-small-1.jpg", "viessmann-vitocal-150a-small-2.jpg"],
    "Vitocal 150-A06": ["viessmann-vitocal-150a-small-1.jpg", "viessmann-vitocal-150a-small-2.jpg"],
    "Vitocal 150-A08": ["viessmann-vitocal-150a-small-1.jpg", "viessmann-vitocal-150a-small-2.jpg"],
    "Vitocal 150-A10 230V": ["viessmann-vitocal-150a-large-1.png", "viessmann-vitocal-150a-large-2.jpg", "viessmann-vitocal-150a-large-3.jpg"],
    "Vitocal 150-A13 230V": ["viessmann-vitocal-150a-large-1.png", "viessmann-vitocal-150a-large-2.jpg", "viessmann-vitocal-150a-large-3.jpg"],
    "Vitocal 150-A16 230V": ["viessmann-vitocal-150a-large-1.png", "viessmann-vitocal-150a-large-2.jpg", "viessmann-vitocal-150a-large-3.jpg"],
    "Vitocal 150-A10 400V": ["viessmann-vitocal-150a-large-1.png", "viessmann-vitocal-150a-large-2.jpg", "viessmann-vitocal-150a-large-3.jpg"],
    "Vitocal 150-A13 400V": ["viessmann-vitocal-150a-large-1.png", "viessmann-vitocal-150a-large-2.jpg", "viessmann-vitocal-150a-large-3.jpg"],
    "Vitocal 150-A16 400V": ["viessmann-vitocal-150a-large-1.png", "viessmann-vitocal-150a-large-2.jpg", "viessmann-vitocal-150a-large-3.jpg"],
    "Vitocal 200-A 201.A04": "viessmann-vitocal-200a-small.jpg",
    "Vitocal 200-A 201.A06": "viessmann-vitocal-200a-small.jpg",
    "Vitocal 200-A 201.A08": "viessmann-vitocal-200a-small.jpg",
    "Vitocal 200-A 201.A010": "viessmann-vitocal-200a-large.jpg",
    "Vitocal 200-A 201.A13": "viessmann-vitocal-200a-large.jpg",
    "Vitocal 200-A 201.A16": "viessmann-vitocal-200a-large.jpg",
    "Vitocal 222-A 221.A04": "viessmann-vitocal-222a.png",
    "Vitocal 222-A 221.A06": "viessmann-vitocal-222a.png",
    "Vitocal 222-A 221.A08": "viessmann-vitocal-222a.png",
    "Vitocal 222-A 221.A010": "viessmann-vitocal-222a.png",
    "Vitocal 222-A 221.A13": "viessmann-vitocal-222a.png",
    "Vitocal 222-A 221.A16": "viessmann-vitocal-222a.png",
    "AWO-AC-AF 251.A40": ["viessmann-vitocal-250a-pro-1.jpg", "viessmann-vitocal-250a-pro-2.jpg"],
    "HPID6R32": "grant-aerona3-r32-6kw.jpg",
    "HPID10R32": "grant-aerona3-r32-10kw.jpg",
    "HPID13R32": "grant-aerona3-r32-13-17kw.jpg",
    "HPID17R32": "grant-aerona3-r32-13-17kw.jpg",
    "HPR2904": "grant-aerona-290-4kw.jpg",
    "HPR29065": "grant-aerona-290-4kw.jpg",
    "HPR2909": "grant-aerona-290-4kw.jpg",
    "HPR29012": "grant-aerona-290-12-155kw.jpg",
    "HPR290155": "grant-aerona-290-12-155kw.jpg",
    # Cool Energy: ProInverter iH+ range photographed per SKU; GroundTec GTi
    # range shares one photo across all capacities (same casing/product shot).
    "CE-iH6+": "cool-energy-ih6.webp",
    "CE-iH12+": "cool-energy-ih12.png",
    "CE-iH12+ 3PH": "cool-energy-ih12-3ph.webp",
    "CE-iH24+": "cool-energy-ih24.png",
    "CE-iH24+ 3PH": "cool-energy-ih24-3ph.webp",
    "CE-iH80+ 3PH": "cool-energy-ih80-3ph.png",
    "CE-iH100+ 3PH": "cool-energy-ih100-3ph.webp",
    "CE-iH240+ 3PH": "cool-energy-ih240-3ph.webp",
    "CE-GTI6": "cool-energy-groundtec.webp",
    "CE-GTI12": "cool-energy-groundtec.webp",
    "CE-GTI24": "cool-energy-groundtec.webp",
    # Global Energy Systems: GRS-CQ range (Cartmel/Castletown/Rothesay) is one
    # casing across capacities, photographed once; Leeds Single/Quattro share
    # a photo since Quattro is a 4-unit cascade of the same physical module.
    "GRS-CQ10Pd/NhG3-E": "global-energy-castletown.png",
    "GRS-CQ6.0Pd/NhG3-E": "global-energy-castletown.png",
    "GRS-CQ8.0Pd/NhG3-E": "global-energy-castletown.png",
    "CAER410MOD1": "global-energy-caernarfon.png",
    "WIN410MOD1": "global-energy-winchester.png",
    "LCNR410MOD1": "global-energy-lincoln.png",
    "GE40501-001-00": "global-energy-leeds.png",
    "GE40501-004-00": "global-energy-leeds.png",
    # Kronoterm: ADAPT MAX commercial cascade (one casing photographed per
    # module count - 1/2/3/4 modules); ADAPT MAX 10070 also has a real-world
    # installation shot alongside the studio render. ADAPT 2 shares one
    # casing per size (S/M/L) with colour options for the M size (Corten and
    # Olio finishes) - first entry in each list is the primary/hero photo.
    "ADAPTMAX10035": "kronoterm-adaptmax-10035.jpg",
    "ADAPTMAX10070": ["kronoterm-adaptmax-10070.jpg", "kronoterm-adaptmax-install.jpg"],
    "ADAPTMAX10105": "kronoterm-adaptmax-10105.jpg",
    "ADAPTMAX10140": "kronoterm-adaptmax-10140.jpg",
    # Adapt 2: per-size hero shot first, then the two range-wide images
    # (an installed detail shot and Kronoterm's six-finish colour chart),
    # which apply to every size in the range.
    "ADAPT-S-2": ["kronoterm-adapt-2-s.jpg", "kronoterm-adapt-2-detail.jpg", "kronoterm-adapt-2-finishes.png"],
    "ADAPT-2-M-1F": ["kronoterm-adapt-2-m-corten.jpg", "kronoterm-adapt-2-m-olio.jpg", "kronoterm-adapt-2-detail.jpg", "kronoterm-adapt-2-finishes.png"],
    "ADAPT-2-M-3F": ["kronoterm-adapt-2-m-corten.jpg", "kronoterm-adapt-2-m-olio.jpg", "kronoterm-adapt-2-detail.jpg", "kronoterm-adapt-2-finishes.png"],
    "ADAPT-2-L": ["kronoterm-adapt-2-l.jpg", "kronoterm-adapt-2-detail.jpg", "kronoterm-adapt-2-finishes.png"],
    # Etera (GSHP): identical casing across S/M/L UF and L 3F variants. Hero
    # studio shot, plus a real-world showroom photo and the manufacturer's
    # pipe-connection configuration diagrams as gallery extras.
    "2222000142599": ["kronoterm-etera.jpg", "kronoterm-etera-showroom.jpg"],
    "ETERA-M-UF": ["kronoterm-etera.jpg", "kronoterm-etera-showroom.jpg"],
    "2222000142612": ["kronoterm-etera.jpg", "kronoterm-etera-showroom.jpg"],
    "2222000142629": ["kronoterm-etera.jpg", "kronoterm-etera-showroom.jpg"],
    # Navien PEM750: one casing across the whole 4/6/8/10/17kW range - same
    # photo for every capacity variant (confirmed, unit doesn't change look).
    "PEM750V004PGKC": "navien-pem750.jpg",
    "PEM750V006PGKC": "navien-pem750.jpg",
    "PEM750V008PGKC": "navien-pem750.jpg",
    "PEM750V010PGKC": "navien-pem750.jpg",
    "PEM750V017PGKC": "navien-pem750.jpg",
    # InstaGen IG range: each capacity has its own distinct photo set
    # (single-fan cabinet for IG4-IG10, twin-fan cabinet for IG12/IG16) -
    # source files were pre-named per model, first angle used as hero.
    "IG4-MP1-A1": ["instagen-ig4-1.jpg", "instagen-ig4-2.jpg", "instagen-ig4-3.jpg",
                   "instagen-ig4-4.jpg", "instagen-ig4-5.jpg", "instagen-ig4-6.jpg"],
    "IG6-MP1-A1": ["instagen-ig6-1.jpg", "instagen-ig6-2.jpg", "instagen-ig6-3.jpg",
                   "instagen-ig6-4.jpg", "instagen-ig6-5.jpg", "instagen-ig6-6.jpg"],
    "IG8-MP1-A1": ["instagen-ig8-1.jpg", "instagen-ig8-2.jpg", "instagen-ig8-3.jpg",
                   "instagen-ig8-4.jpg", "instagen-ig8-5.jpg", "instagen-ig8-6.jpg"],
    "IG10-MP1-A1": ["instagen-ig10-1.jpg", "instagen-ig10-2.jpg", "instagen-ig10-3.jpg",
                    "instagen-ig10-4.jpg", "instagen-ig10-5.jpg", "instagen-ig10-6.jpg"],
    "IG12-MP1-A1": ["instagen-ig12-1.jpg", "instagen-ig12-2.jpg", "instagen-ig12-3.jpg",
                    "instagen-ig12-4.jpg", "instagen-ig12-5.jpg", "instagen-ig12-6.jpg",
                    "instagen-ig12-7.jpg", "instagen-ig12-8.jpg"],
    "IG16-MP1-A1": ["instagen-ig16-1.jpg", "instagen-ig16-2.jpg", "instagen-ig16-3.jpg",
                    "instagen-ig16-4.jpg", "instagen-ig16-5.jpg", "instagen-ig16-6.jpg"],
    # Samsung EHS range: one photo set per model family, shared across every
    # capacity within that family (source folder was organised by family
    # name, not per-kW code). The "-2"/"-3" files are the full-resolution
    # studio shots for the two R290 mono families, so they're used as the
    # hero with the smaller front-view thumbnail kept as a third gallery
    # image; HT Quiet and the split R410A unit only have thumbnail-res source
    # photography available.
    "AE050CXYDEK/EU": ["samsung-ehs-mono-r290-2.jpg", "samsung-ehs-mono-r290-3.jpg", "samsung-ehs-mono-r290-1.jpg"],
    "AE080CXYDEK/EU": ["samsung-ehs-mono-r290-2.jpg", "samsung-ehs-mono-r290-3.jpg", "samsung-ehs-mono-r290-1.jpg"],
    "AE120CXYDEK/EU": ["samsung-ehs-mono-r290-2.jpg", "samsung-ehs-mono-r290-3.jpg", "samsung-ehs-mono-r290-1.jpg"],
    "AE160CXYDEK/EU": ["samsung-ehs-mono-r290-2.jpg", "samsung-ehs-mono-r290-3.jpg", "samsung-ehs-mono-r290-1.jpg"],
    "AE050CXYBEK/EU": ["samsung-ehs-mono-r290-pump-2.jpg", "samsung-ehs-mono-r290-pump-3.jpg", "samsung-ehs-mono-r290-pump-1.jpg"],
    "AE080CXYBEK/EU": ["samsung-ehs-mono-r290-pump-2.jpg", "samsung-ehs-mono-r290-pump-3.jpg", "samsung-ehs-mono-r290-pump-1.jpg"],
    "AE120CXYBEK/EU": ["samsung-ehs-mono-r290-pump-2.jpg", "samsung-ehs-mono-r290-pump-3.jpg", "samsung-ehs-mono-r290-pump-1.jpg"],
    "AE160CXYBEK/EU": ["samsung-ehs-mono-r290-pump-2.jpg", "samsung-ehs-mono-r290-pump-3.jpg", "samsung-ehs-mono-r290-pump-1.jpg"],
    "AE160AXEDEH/EU": "samsung-ehs-split-r410a-1.jpg",
    "AE080BXYDEG/EU": ["samsung-ehs-mono-ht-quiet-1.jpg", "samsung-ehs-mono-ht-quiet-2.jpg", "samsung-ehs-mono-ht-quiet-3.jpg"],
    "AE120BXYDEG/EU": ["samsung-ehs-mono-ht-quiet-1.jpg", "samsung-ehs-mono-ht-quiet-2.jpg", "samsung-ehs-mono-ht-quiet-3.jpg"],
    "AE140BXYDEG/EU": ["samsung-ehs-mono-ht-quiet-1.jpg", "samsung-ehs-mono-ht-quiet-2.jpg", "samsung-ehs-mono-ht-quiet-3.jpg"],
    # Ideal Heating: one photo set per range, used across every capacity in it.
    # Ideal publishes range-level product photography rather than per-SKU shots,
    # so this mirrors the manufacturer's own approach. Note that each range does
    # span two cabinet sizes (HP290 4.5/6kW are 717x1299x426 vs 865x1385x523 for
    # 8-14kW; Logic Air 4/5kW are 798x1095x518 vs 1008x1095x518 for 8/10kW), and
    # the supplied renders show the larger one - exact dimensions for the specific
    # SKU are always in the spec table on the page.
    "241486": ["ideal-hp290-8-14kw-1-front.jpg", "ideal-hp290-8-14kw-2-left.jpg",
               "ideal-hp290-8-14kw-3-right.jpg", "ideal-hp290-8-14kw-4-back.jpg"],
    "241487": ["ideal-hp290-8-14kw-1-front.jpg", "ideal-hp290-8-14kw-2-left.jpg",
               "ideal-hp290-8-14kw-3-right.jpg", "ideal-hp290-8-14kw-4-back.jpg"],
    "241488": ["ideal-hp290-8-14kw-1-front.jpg", "ideal-hp290-8-14kw-2-left.jpg",
               "ideal-hp290-8-14kw-3-right.jpg", "ideal-hp290-8-14kw-4-back.jpg"],
    "241489": ["ideal-hp290-8-14kw-1-front.jpg", "ideal-hp290-8-14kw-2-left.jpg",
               "ideal-hp290-8-14kw-3-right.jpg", "ideal-hp290-8-14kw-4-back.jpg"],
    "241490": ["ideal-hp290-8-14kw-1-front.jpg", "ideal-hp290-8-14kw-2-left.jpg",
               "ideal-hp290-8-14kw-3-right.jpg", "ideal-hp290-8-14kw-4-back.jpg"],
    "241491": ["ideal-hp290-8-14kw-1-front.jpg", "ideal-hp290-8-14kw-2-left.jpg",
               "ideal-hp290-8-14kw-3-right.jpg", "ideal-hp290-8-14kw-4-back.jpg"],
    "AH750664": ["ideal-logic-air-1-front.jpg", "ideal-logic-air-2-left.jpg",
                 "ideal-logic-air-3-right.jpg"],
    "AH750665": ["ideal-logic-air-1-front.jpg", "ideal-logic-air-2-left.jpg",
                 "ideal-logic-air-3-right.jpg"],
    "AH750666": ["ideal-logic-air-1-front.jpg", "ideal-logic-air-2-left.jpg",
                 "ideal-logic-air-3-right.jpg"],
    "AH750667": ["ideal-logic-air-1-front.jpg", "ideal-logic-air-2-left.jpg",
                 "ideal-logic-air-3-right.jpg"],
}
# Fallback for products with no product_code (Baxi, Clade, Fenagy, Intergas,
# Octopus Energy, Rhoss, Sabroe all have null product_code in the source
# data) - keyed on the unique row "id" instead, same file-drop workflow.
PRODUCT_IMAGE_BY_ID = {
    # ── Dimplex (Dec 2026; files named by product code, range photos for System C/M/S, SI TU, SIH 40TE, WI 10/14TU) ──
    1958: "dimplex-system-m.webp",  # Dimplex System M System M Compact 6 kW - range photo (SYSTEM M)
    1959: "dimplex-system-m.webp",  # Dimplex System M System M Compact Plus 4-6 kW - range photo (SYSTEM M)
    1960: "dimplex-system-m.webp",  # Dimplex System M System M Comfort 9 kW - range photo (SYSTEM M)
    1961: "dimplex-system-m.webp",  # Dimplex System M System M Comfort 12 kW - range photo (SYSTEM M)
    1962: "dimplex-system-m.webp",  # Dimplex System M System M Comfort Cooling 9 kW - range photo (SYSTEM M)
    1963: "dimplex-system-m.webp",  # Dimplex System M System M Comfort Cooling 12 kW - range photo (SYSTEM M)
    1964: "dimplex-system-m.webp",  # Dimplex System M System M Comfort Plus 9-16 kW - range photo (SYSTEM M)
    1965: "dimplex-system-m.webp",  # Dimplex System M System M Comfort Plus Cooling 9-16 kW - range photo (SYSTEM M)
    1966: "dimplex-hpl-9s-tuw.webp",  # Dimplex HP Package HPL 9S-TUW
    1967: "dimplex-hpl-12s-tuw.webp",  # Dimplex HP Package HPL 12S-TUW
    1968: "dimplex-hpl-18s-tuw.webp",  # Dimplex HP Package HPL 18S-TUW
    1969: "dimplex-la-0712bw.webp",  # Dimplex HP Package LA 0712BW
    1970: "dimplex-la-1118bw.webp",  # Dimplex HP Package LA 1118BW
    1971: "dimplex-hpl-9s-turw.webp",  # Dimplex HP Package HPL 9S-TURW
    1972: "dimplex-hpl-12s-turw.webp",  # Dimplex HP Package HPL 12S-TURW
    1973: "dimplex-hpl-18s-turw.webp",  # Dimplex HP Package HPL 18S-TURW
    1974: "dimplex-la-1118bwc.webp",  # Dimplex HP Package LA 1118BWC
    1975: "dimplex-la-1118bwcp.webp",  # Dimplex HP Package LA 1118BWCP
    1976: "dimplex-la-9s-tur.webp",  # Dimplex LA S-TU/S-TUR LA 9S-TUR
    1977: "dimplex-la-0712c.webp",  # Dimplex LA S-TU/S-TUR LA 0712C
    1978: "dimplex-la-1118c.webp",  # Dimplex LA S-TU/S-TUR LA 1118C
    1979: "dimplex-la-1118cp.webp",  # Dimplex LA S-TU/S-TUR LA 1118CP
    1980: "dimplex-la-1422c.webp",  # Dimplex LA TU-2/ TBS LA 1422C
    1981: "dimplex-la-33tpr.webp",  # Dimplex LA TU-2/ TBS LA 33TPR
    1982: "dimplex-la-35tbs.webp",  # Dimplex LA TU-2/ TBS LA 35TBS
    1983: "dimplex-la-25tu-2.webp",  # Dimplex LA TU-2/ TBS LA 25TU-2
    1984: "dimplex-la-40tu-2.webp",  # Dimplex LA TU-2/ TBS LA 40TU-2
    1985: "dimplex-la-3860.webp",  # Dimplex LA TU-2/ TBS LA 3860
    1986: "dimplex-la-60s-tur.webp",  # Dimplex LA TU-2/ TBS LA 60S-TUR
    1987: "dimplex-la-60p-tur.webp",  # Dimplex LA TU-2/ TBS LA 60P-TUR
    1988: "dimplex-system-s.webp",  # Dimplex System S LIA 0608HXCF M - range photo (SYSTEM S)
    1989: "dimplex-system-s.webp",  # Dimplex System S LIA 0911HXCF M - range photo (SYSTEM S)
    1990: "dimplex-system-s.webp",  # Dimplex System S LIA 1316HXCF - range photo (SYSTEM S)
    1991: "dimplex-system-s.webp",  # Dimplex System S LIA 1316HXCF M - range photo (SYSTEM S)
    1992: "dimplex-system-s.webp",  # Dimplex System S LIA 0608HWCF MS - range photo (SYSTEM S)
    1993: "dimplex-system-s.webp",  # Dimplex System S LIA 0911HWCF MS - range photo (SYSTEM S)
    1994: "dimplex-system-s.webp",  # Dimplex System S LIA 0608BWCF M - range photo (SYSTEM S)
    1995: "dimplex-system-s.webp",  # Dimplex System S LIA 0911BWCF M - range photo (SYSTEM S)
    1996: "dimplex-system-s.webp",  # Dimplex System S LIA 1316BWCF M - range photo (SYSTEM S)
    1997: "dimplex-system-s.webp",  # Dimplex System S LIA 1316BWCF - range photo (SYSTEM S)
    1998: "dimplex-lik-8tes.webp",  # Dimplex LI LIK 8TES
    1999: "dimplex-lik-12tu.webp",  # Dimplex LI LIK 12TU
    2000: "dimplex-li-9tu.webp",  # Dimplex LI LI 9TU
    2001: "dimplex-li-12tu.webp",  # Dimplex LI LI 12TU
    2002: "dimplex-li-16i-tur.webp",  # Dimplex LI LI 16I-TUR
    2003: "dimplex-li-1422c.webp",  # Dimplex LI LI 1422C
    2004: "dimplex-li-1826c.webp",  # Dimplex LI LI 1826C
    2009: "dimplex-si.webp",  # Dimplex SI SI 6TU - range photo (SI)
    2010: "dimplex-si.webp",  # Dimplex SI SI 8TU - range photo (SI)
    2011: "dimplex-si.webp",  # Dimplex SI SI 11TU - range photo (SI)
    2012: "dimplex-si.webp",  # Dimplex SI SI 14TU - range photo (SI)
    2013: "dimplex-si.webp",  # Dimplex SI SI 18TU - range photo (SI)
    2015: "dimplex-si.webp",  # Dimplex SI SI 26TU - range photo (SI)
    2016: "dimplex-si.webp",  # Dimplex SI SI 35TU - range photo (SI)
    2017: "dimplex-si.webp",  # Dimplex SI SI 50TU - range photo (SI)
    2018: "dimplex-si.webp",  # Dimplex SI SI 75TU - range photo (SI)
    2019: "dimplex-si.webp",  # Dimplex SI SI 90TU - range photo (SI)
    2020: "dimplex-si.webp",  # Dimplex SI SI 130TU - range photo (SI)
    2025: "dimplex-wi.webp",  # Dimplex WI WI 10TU - range photo (WI)
    2026: "dimplex-wi.webp",  # Dimplex WI WI 14TU - range photo (WI)
    4566: "dimplex-system-c.webp",  # Dimplex System C LA 2030CP - range photo (SYSTEM C)
    4567: "dimplex-system-c.webp",  # Dimplex System C LA 4060CP - range photo (SYSTEM C)
    4570: "dimplex-si.webp",  # Dimplex SI brine-to-water SI 22TU - range photo (SI)
    4571: "dimplex-sih.webp",  # Dimplex SIH high temperature SIH 40TE - range photo (SIH)
    # ── ES Heat Pumps (Dec 2026, supplied by ES) ──
    4242: "es-heat-pumps-aw-45-evi-m.webp",  # ES AW 45-EVI-M
    4243: "es-heat-pumps-aw-90-evi-m.webp",  # ES AW 90-EVI-M
    # ── Haier (permission granted Nov 2026; files named by product code; HPM photos by size) ──
    1677: ["haier-hpm06.webp", "haier-hpm06-2.webp"],  # Haier HPM 6kW HPM06-ND2-H
    1678: "haier-hpm06.webp",  # Haier HPM 8kW HPM08-ND2-H
    1679: ["haier-hpm10.webp", "haier-hpm10-2.webp"],  # Haier HPM 10kW HPM10-ND2-H
    1680: ["haier-hpm10.webp", "haier-hpm10-2.webp"],  # Haier HPM 10kW (400V) HPM10-TND2-H
    1681: ["haier-hpm10-2.webp", "haier-hpm12-2.webp"],  # Haier HPM 12kW HPM12-ND2-H
    1682: ["haier-hpm10-2.webp", "haier-hpm12-2.webp"],  # Haier HPM 12kW (400V) HPM12-TND2-H
    1683: ["haier-hpm14.webp", "haier-hpm14-2.webp"],  # Haier HPM 14kW (400V) HPM14-TND2-H
    1684: ["haier-hpm16.webp", "haier-hpm16-2.webp"],  # Haier HPM 16kW (400V) HPM16-TND2-H
    1685: "haier-hpm06.webp",  # Haier HPM 8kW HPM08-Nd2
    1686: ["haier-hpm10.webp", "haier-hpm10-2.webp"],  # Haier HPM 10kW HPM10-Nd2
    1687: ["haier-hpm10-2.webp", "haier-hpm12-2.webp"],  # Haier HPM 12kW HPM12-Nd2
    1688: ["haier-hpm14.webp", "haier-hpm14-2.webp"],  # Haier HPM 14kW HPM14-Nd2
    1689: ["haier-hpm16.webp", "haier-hpm16-2.webp"],  # Haier HPM 16kW HPM16-Nd2
    1692: "haier-au052fycra-hw.webp",  # Haier Split Aqua AU052FYCRA(HW)
    1694: "haier-au082fycra-hw.webp",  # Haier Split Aqua AU082FYCRA(HW)
    1695: "haier-au112fycra-hw.webp",  # Haier Split Aqua AU112FYCRA(HW)
    1696: "haier-au162fycra-hw.webp",  # Haier Split Aqua AU162FYCRA(HW)
    1697: "haier-aw042hugha.webp",  # Haier Hydro Split R290 AW042HUGHA
    1698: "haier-aw042mugha.webp",  # Haier Monobloc GT R290 AW042MUGHA
    1699: "haier-aw052mucha.webp",  # Haier Monobloc HE R32 AW052MUCHA
    1700: "haier-aw042hugha.webp",  # Haier Hydro Split R290 AW062HUGHA
    1701: "haier-aw062mugha.webp",  # Haier Monobloc GT R290 AW062MUGHA
    1702: "haier-aw052mucha.webp",  # Haier Monobloc HE R32 AW072MUCHA - same casing - photo of AW052MUCHA
    1703: "haier-aw042hugha.webp",  # Haier Hydro Split R290 AW082HUGHA
    1704: "haier-aw082mugha.webp",  # Haier Monobloc GT R290 AW082MUGHA
    1705: "haier-aw092mucha.webp",  # Haier Monobloc HE R32 AW092MUCHA
    1706: "haier-aw042hugha.webp",  # Haier Hydro Split R290 AW102HUGHA
    1707: "haier-aw082mugha.webp",  # Haier Monobloc GT R290 AW102MUGHA
    1708: "haier-aw10nhugha.webp",  # Haier Hydro Split R290 (400V) AW10NHUGHA
    1709: "haier-aw10nmugha.webp",  # Haier Monobloc GT R290 (400V) AW10NMUGHA
    1710: "haier-aw112mxcha.webp",  # Haier Monobloc HE R32 AW112MXCHA
    1711: "haier-aw11nmxcha.webp",  # Haier Monobloc HE R32 (400V) AW11NMXCHA
    1712: "haier-aw122hvgha.webp",  # Haier Hydro Split R290 AW122HVGHA
    1713: "haier-aw062mugha.webp",  # Haier Monobloc GT R290 AW122MXGHA
    1714: "haier-aw042hugha.webp",  # Haier Hydro Split R290 (400V) AW12NHVGHA
    1715: "haier-aw062mugha.webp",  # Haier Monobloc GT R290 (400V) AW12NMXGHA - same casing - photo of AW122MXGHA
    1716: "haier-aw142hvgha.webp",  # Haier AW142HVGHA AW142HVGHA
    1717: "haier-aw112mxcha.webp",  # Haier Monobloc HE R32 AW142MXCHA
    1718: "haier-aw142mxgha.webp",  # Haier Monobloc GT R290 AW142MXGHA
    1719: "haier-aw122hvgha.webp",  # Haier Hydro Split R290 (400V) AW14NHVGHA
    1720: "haier-aw11nmxcha.webp",  # Haier Monobloc HE R32 (400V) AW14NMXCHA
    1721: "haier-aw082mugha.webp",  # Haier Monobloc GT R290 (400V) AW14NMXGHA
    1722: "haier-aw162hvgha.webp",  # Haier Hydro Split R290 AW162HVGHA
    1723: "haier-aw062mugha.webp",  # Haier Monobloc HE R32 AW162MXCHA
    1724: "haier-aw062mugha.webp",  # Haier Monobloc GT R290 AW162MXGHA
    1725: "haier-aw16nhvgha.webp",  # Haier Hydro Split R290 (400V) AW16NHVGHA
    1726: "haier-aw062mugha.webp",  # Haier Monobloc HE R32 (400V) AW16NMXCHA
    1727: "haier-aw062mugha.webp",  # Haier Monobloc GT R290 (400V) AW16NMXGHA
    1729: "haier-aw042sscha.webp",  # Haier Split HE R32 AW042SSCHA
    1730: "haier-aw062sscha.webp",  # Haier Split HE R32 AW062SSCHA
    1731: "haier-aw082sncha.webp",  # Haier Split HE R32 AW082SNCHA
    1732: "haier-aw082sncha.webp",  # Haier Split HE R32 AW102SNCHA
    # Ariston Nimbus 5 M R290 (added 5 Nov 2026, Ariston permission) - outdoor unit sized by capacity:
    # 30/50 = small single-fan, 80 = mid single-fan, 120/150 = large twin-fan
    6508: ["ariston-nimbus-5-r290-small-front.webp", "ariston-nimbus-5-r290-small-left.webp", "ariston-nimbus-5-r290-small-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 30
    6509: ["ariston-nimbus-5-r290-small-front.webp", "ariston-nimbus-5-r290-small-left.webp", "ariston-nimbus-5-r290-small-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 50
    6510: ["ariston-nimbus-5-r290-mid-front.webp", "ariston-nimbus-5-r290-mid-left.webp", "ariston-nimbus-5-r290-mid-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 80
    6511: ["ariston-nimbus-5-r290-mid-front.webp", "ariston-nimbus-5-r290-mid-left.webp", "ariston-nimbus-5-r290-mid-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 80-T
    6512: ["ariston-nimbus-5-r290-large-front.webp", "ariston-nimbus-5-r290-large-left.webp", "ariston-nimbus-5-r290-large-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 120
    6513: ["ariston-nimbus-5-r290-large-front.webp", "ariston-nimbus-5-r290-large-left.webp", "ariston-nimbus-5-r290-large-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 120-T
    6514: ["ariston-nimbus-5-r290-large-front.webp", "ariston-nimbus-5-r290-large-left.webp", "ariston-nimbus-5-r290-large-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 150
    6515: ["ariston-nimbus-5-r290-large-front.webp", "ariston-nimbus-5-r290-large-left.webp", "ariston-nimbus-5-r290-large-right.webp", "ariston-nimbus-5-r290-outdoor-installed.webp", "ariston-nimbus-5-r290-range.webp"],  # Nimbus 5 M R290, 150-T
    # Daikin (added 3 Nov 2026) - one image per model range, keyed by id
    5311: "daikin-altherma-3-geo-for-collective-housing.webp",  # Altherma 3 GEO for Collective Housing EGSAH06UDA9W
    5312: "daikin-altherma-3-geo-for-collective-housing.webp",  # Altherma 3 GEO for Collective Housing EGSAH10UDA9W
    5313: "daikin-altherma-3-geo-for-collective-housing.webp",  # Altherma 3 GEO for Collective Housing EGSAX06UDA9W
    5314: "daikin-altherma-3-geo-for-collective-housing.webp",  # Altherma 3 GEO for Collective Housing EGSAX10UDA9W
    5315: "daikin-altherma-3-h-epga-d.webp",  # Altherma 3 H (EPGA-D) EPGA11DAV3
    5316: "daikin-altherma-3-h-epga-d.webp",  # Altherma 3 H (EPGA-D) EPGA11DV7
    5317: "daikin-altherma-3-h-epga-d.webp",  # Altherma 3 H (EPGA-D) EPGA14DAV3
    5318: "daikin-altherma-3-h-epga-d.webp",  # Altherma 3 H (EPGA-D) EPGA14DV7
    5319: "daikin-altherma-3-h-epga-d.webp",  # Altherma 3 H (EPGA-D) EPGA16DAV3
    5320: "daikin-altherma-3-h-epga-d.webp",  # Altherma 3 H (EPGA-D) EPGA16DV7
    2171: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETBH16E6V + EPRA14DV3
    2172: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETBH16E6V + EPRA16DV3
    2173: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETBH16E6V + EPRA18DV3
    2174: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETBX16E6V + EPRA14DV3
    2175: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETBX16E6V + EPRA16DV3
    2176: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETBX16E6V + EPRA18DV3
    2177: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETVH16SU18E6V + EPRA14DV3
    2178: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETVH16SU18E6V + EPRA16DV3
    2179: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT ETVH16SU18E6V + EPRA18DV3
    4360: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA08EAV3
    4361: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA10EAV3
    4362: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA12EAV3
    4363: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA08EAW1
    4364: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA10EAW1
    4365: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA12EAW1
    4366: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA14DAV37
    4367: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA16DAV37
    4368: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA18DAV37
    4369: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA14DAW17
    4370: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA14DBW17
    4371: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA16DAW17
    4372: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA16DBW17
    4373: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA18DAW17
    4374: "daikin-altherma-3-h-ht.webp",  # Altherma 3 H HT EPRA18DBW17
    2180: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA09DV3
    2181: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA11DV3
    2182: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA14DV3
    2183: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA16DV3
    2184: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA09DV3
    2185: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA11DV3
    2186: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA14DV3
    2187: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA16DV3
    4316: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA09DAW1
    4317: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA11DAW1
    4318: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA14DAW1
    4319: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA16DAW17
    4320: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA09DAV3
    4321: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA11DAV3
    4322: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA14DAV3
    4323: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA16DAV37
    4324: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA09DA3W1
    4325: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA11DA3W1
    4326: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA14DA3W1
    4327: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA16DA3W17
    4328: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA09DA3V3
    4329: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA11DA3V3
    4330: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA14DA3V3
    4331: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA16DA3V37
    4332: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA09DAW1
    4333: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA11DAW1
    4334: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA14DAW1
    4335: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA16DAW17
    4336: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA09DAV3
    4337: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA11DAV3
    4338: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA14DAV3
    4339: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA16DAV37
    4340: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA09DA3W1
    4341: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA11DA3W1
    4342: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA14DA3W1
    4343: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA16DA3W17
    4344: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA09DA3V3
    4345: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA11DA3V3
    4346: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA14DA3V3
    4347: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA16DA3V37
    4348: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA04E2V3
    4349: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA06E2V3
    4350: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA08E2V3
    4351: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA04E23V3
    4352: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA06E23V3
    4353: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA08E23V3
    4354: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA04E2V3
    4355: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA06E2V3
    4356: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA08E2V3
    4357: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA04E23V3
    4358: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA06E23V3
    4359: "daikin-altherma-3-m.webp",  # Altherma 3 M EDLA08E23V3
    4557: "daikin-altherma-3-m.webp",  # Altherma 3 M EBLA09D3V3U
    4375: "daikin-altherma-3-r.webp",  # Altherma 3 R ERGA04EAV3
    4376: "daikin-altherma-3-r.webp",  # Altherma 3 R ERGA04EAV3A
    4377: "daikin-altherma-3-r.webp",  # Altherma 3 R ERGA06EAV3A
    4378: "daikin-altherma-3-r.webp",  # Altherma 3 R ERGA06EAV3H
    4379: "daikin-altherma-3-r.webp",  # Altherma 3 R ERGA08EAV3A
    4380: "daikin-altherma-3-r.webp",  # Altherma 3 R ERGA08EAV3H7
    4381: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA11D2V3
    4382: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA11DAV3
    4383: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA14D2V3
    4384: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA14DAV3
    4385: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA11D2W1
    4386: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA11DAW1
    4387: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA14D2W1
    4388: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA14DAW1
    4389: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA16D2V37
    4390: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA16DAV37
    4391: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA16D2W17
    4392: "daikin-altherma-3-r.webp",  # Altherma 3 R ERLA16DAW17
    5337: "daikin-altherma-3-r-erga-d.webp",  # Altherma 3 R (ERGA-D) ERGA04DAV3A
    5338: "daikin-altherma-3-r-erga-d.webp",  # Altherma 3 R (ERGA-D) ERGA06DAV3A
    5339: "daikin-altherma-3-r-erga-d.webp",  # Altherma 3 R (ERGA-D) ERGA06DV
    5340: "daikin-altherma-3-r-erga-d.webp",  # Altherma 3 R (ERGA-D) ERGA08DAV3A
    2197: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSH04P30E + ERGA04EV
    2198: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSH08P30E/P50E + ERGA06EVH
    2199: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSH08P30E/P50E + ERGA08EVH
    2200: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSHB04P30E + ERGA04EV
    2201: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSHB08P30E/P50E + ERGA06EVH
    2202: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSHB08P30E/P50E + ERGA08EVH
    2203: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSX04P30E/P50E + ERGA04EV
    2204: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSX04P30E/P50E + ERGA06EVH
    2205: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSX04P30E/P50E + ERGA08EVH
    2206: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSXB04P30E/P50E + ERGA04EV
    2207: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSXB04P30E/P50E + ERGA06EVH
    2208: "daikin-altherma-3-r-ech2o.webp",  # Altherma 3 R ECH2O EHSXB04P30E/P50E + ERGA08EVH
    2188: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVH04S18E6V + ERGA04EV
    2189: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVH08S18E6V/E9WH + ERGA06EVH
    2190: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVH08S18E6V/E9WH + ERGA08EVH
    2191: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVX04S18E3V/E6V + ERGA04EV
    2192: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVX08S18E6V/E9W + ERGA06EVH
    2193: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVX08S18E6V/E9W + ERGA08EVH
    2194: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVZ04S18E6V + ERGA04EV
    2195: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVZ08S18E6V/E9W + ERGA06EVH
    2196: "daikin-altherma-3-r-f.webp",  # Altherma 3 R F EHVZ08S18E6V/E9W + ERGA08EVH
    2209: "daikin-altherma-3-r-w.webp",  # Altherma 3 R W EHBH04E6V + ERGA04EV
    2210: "daikin-altherma-3-r-w.webp",  # Altherma 3 R W EHBH08E6V/E9W + ERGA06EVH
    2211: "daikin-altherma-3-r-w.webp",  # Altherma 3 R W EHBH08E6V/E9W + ERGA08EVH
    2212: "daikin-altherma-3-r-w.webp",  # Altherma 3 R W EHBX04E6V + ERGA04EV
    2213: "daikin-altherma-3-r-w.webp",  # Altherma 3 R W EHBX08E6V/E9W + ERGA06EVH
    2214: "daikin-altherma-3-r-w.webp",  # Altherma 3 R W EHBX08E6V/E9W + ERGA08EVH
    4558: "daikin-altherma-4.webp",  # Altherma 4 EPSK06ARV3
    4559: "daikin-altherma-4.webp",  # Altherma 4 EPSK08ARV3
    4560: "daikin-altherma-4.webp",  # Altherma 4 EPSK10ARV3
    4561: "daikin-altherma-4.webp",  # Altherma 4 EPSK12ARW1
    4562: "daikin-altherma-4.webp",  # Altherma 4 EPSK14ARW1
    4563: "daikin-altherma-4.webp",  # Altherma 4 EPSKS04ARV3
    4564: "daikin-altherma-4.webp",  # Altherma 4 EPSKS06ARV3
    4565: "daikin-altherma-4.webp",  # Altherma 4 EPSKS07ARV3
    4551: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ011CA3V3
    4552: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ011CA3W1
    4553: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ014CA3V3
    4554: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ014CA3W1
    4555: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ016CA3V3
    4556: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ016CA3W1
    5293: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ011CV3
    5294: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ011CW1
    5295: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ014CV3
    5296: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ014CW1
    5297: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ016CV3
    5298: "daikin-altherma-monobloc.webp",  # Altherma monobloc EBLQ016CW1
    5299: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ011C3W1
    5300: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ011CA3V3
    5301: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ011CV3
    5302: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ011CW1
    5303: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ014C3W1
    5304: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ014CA3V3
    5305: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ014CV3
    5306: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ014CW1
    5307: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ016C3W1
    5308: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ016CA3V3
    5309: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ016CV3
    5310: "daikin-altherma-monobloc-edlq-heating-only.webp",  # Altherma monobloc (EDLQ heating only) EDLQ016CW1
    6308: "daikin-altherma-3-r-erga-dv.webp",  # Daikin Altherma 3 R ERGA04DV
    6309: "daikin-altherma-3-r-erga-dv.webp",  # Daikin Altherma 3 R ERGA08DV
    6304: "daikin-altherma-low-temperature-monobloc.webp",  # Daikin Altherma low temperature monobloc EBLQ05CV3
    6305: "daikin-altherma-low-temperature-monobloc.webp",  # Daikin Altherma low temperature monobloc EBLQ07CV3
    6306: "daikin-altherma-low-temperature-monobloc.webp",  # Daikin Altherma low temperature monobloc EDLQ05CV3
    6307: "daikin-altherma-low-temperature-monobloc.webp",  # Daikin Altherma low temperature monobloc EDLQ07CV3
    2218: "daikin-ewht-q.webp",  # EWHT-Q EWHT100Q-XSA1
    2251: "daikin-ewwd-j-ss.webp",  # EWWD-J-SS EWWD120J-SS
    2252: "daikin-ewwd-j-ss.webp",  # EWWD-J-SS EWWD140J-SS
    2253: "daikin-ewwd-j-ss.webp",  # EWWD-J-SS EWWD150J-SS
    2254: "daikin-ewwd-j-ss.webp",  # EWWD-J-SS EWWD180J-SS
    2255: "daikin-ewwd-j-ss.webp",  # EWWD-J-SS EWWD210J-SS
    2256: "daikin-ewwd-j-ss.webp",  # EWWD-J-SS EWWD250J-SS
    2257: "daikin-ewwd-j-ss.webp",  # EWWD-J-SS EWWD280J-SS
    2258: "daikin-ewwh-j-ss.webp",  # EWWH-J-SS EWWH90J-SS
    2259: "daikin-ewwh-j-ss.webp",  # EWWH-J-SS EWWH110J-SS
    2260: "daikin-ewwh-j-ss.webp",  # EWWH-J-SS EWWH120J-SS
    2261: "daikin-ewwh-j-ss.webp",  # EWWH-J-SS EWWH130J-SS
    2262: "daikin-ewwh-j-ss.webp",  # EWWH-J-SS EWWH150J-SS
    2263: "daikin-ewwh-j-ss.webp",  # EWWH-J-SS EWWH180J-SS
    2264: "daikin-ewwh-j-ss.webp",  # EWWH-J-SS EWWH200J-SS
    2272: "daikin-ewwq-kc.webp",  # EWWQ-KC EWWQ014KCW1N
    2273: "daikin-ewwq-kc.webp",  # EWWQ-KC EWWQ025KCW1N
    2274: "daikin-ewwq-kc.webp",  # EWWQ-KC EWWQ033KCW1N
    2275: "daikin-ewwq-kc.webp",  # EWWQ-KC EWWQ049KCW1N
    2276: "daikin-ewwq-kc.webp",  # EWWQ-KC EWWQ064KCW1N
    2265: "daikin-ewws-j-ss.webp",  # EWWS-J-SS EWWS120J-SS
    2266: "daikin-ewws-j-ss.webp",  # EWWS-J-SS EWWS140J-SS
    2267: "daikin-ewws-j-ss.webp",  # EWWS-J-SS EWWS150J-SS
    2268: "daikin-ewws-j-ss.webp",  # EWWS-J-SS EWWS180J-SS
    2269: "daikin-ewws-j-ss.webp",  # EWWS-J-SS EWWS210J-SS
    2270: "daikin-ewws-j-ss.webp",  # EWWS-J-SS EWWS240J-SS
    2271: "daikin-ewws-j-ss.webp",  # EWWS-J-SS EWWS270J-SS
    2215: "daikin-ewwt-q.webp",  # EWWT-Q EWWT100Q-XSA1
    2216: "daikin-ewwt-q.webp",  # EWWT-Q EWWT125Q-XSA1
    2217: "daikin-ewwt-q.webp",  # EWWT-Q EWWT160Q-XSA1
    2219: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE019CZP-A1
    2220: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE022CZP-A1
    2221: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE025CZP-A1
    2222: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE030CZP-A1
    2223: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE035CZP-A1
    2224: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE050CZP-A2
    2225: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE060CZP-A2
    2226: "daikin-ewye-cz.webp",  # EWYE-CZ EWYE070CZP-A2
    2243: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK020CZPA1
    2244: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK025CZPA1
    2245: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK030CZPA1
    2246: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK040CZPA2
    2247: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK050CZPA2
    2248: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK060CZPA2
    2249: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK070CZPA2
    2250: "daikin-ewyk-cz.webp",  # EWYK-CZ EWYK085CZPA2
    2277: "daikin-ewyk-qz.webp",  # EWYK-QZ EWYK100QZXSA2
    2278: "daikin-ewyk-qz.webp",  # EWYK-QZ EWYK135QZXSA2
    2279: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS4004ZXSB2
    2280: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS4504ZXSB2
    2281: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS5004ZXSB2
    2282: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS5504ZXSB2
    2283: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS6004ZXSB2
    2284: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS6504ZXSB2
    2285: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS7004ZXSB2
    2286: "daikin-ewys-4z.webp",  # EWYS-4Z EWYS8004ZXSB2
    2227: "daikin-ewyt-b.webp",  # EWYT-B EWYT085B-SS
    2228: "daikin-ewyt-b.webp",  # EWYT-B EWYT105B-SS
    2229: "daikin-ewyt-b.webp",  # EWYT-B EWYT135B-SS
    2230: "daikin-ewyt-b.webp",  # EWYT-B EWYT175B-SS
    2231: "daikin-ewyt-b.webp",  # EWYT-B EWYT215B-SS
    2232: "daikin-ewyt-b.webp",  # EWYT-B EWYT205B-SS
    2233: "daikin-ewyt-b.webp",  # EWYT-B EWYT235B-SS
    2234: "daikin-ewyt-b.webp",  # EWYT-B EWYT255B-SS
    2235: "daikin-ewyt-b.webp",  # EWYT-B EWYT300B-SS
    2236: "daikin-ewyt-b.webp",  # EWYT-B EWYT340B-SS
    2237: "daikin-ewyt-b.webp",  # EWYT-B EWYT390B-SS
    2238: "daikin-ewyt-b.webp",  # EWYT-B EWYT430B-SS
    2239: "daikin-ewyt-b.webp",  # EWYT-B EWYT490B-SS
    2240: "daikin-ewyt-b.webp",  # EWYT-B EWYT540B-SS
    2241: "daikin-ewyt-b.webp",  # EWYT-B EWYT590B-SS
    2242: "daikin-ewyt-b.webp",  # EWYT-B EWYT630B-SS
    # Atlantic (added 8 Oct 2026) - keyed by id because product codes repeat across ranges
    # (e.g. "A.I. 11" is both Alfea Excellia and Alfea Excellia Duo). Duo models lead with the
    # cylinder indoor unit; see below for Alfea Extensa Duo.
    # Alfea Extensa Duo: indoor cylinder unit + outdoor unit (Atlantic-branded shot). Alfea Extensa (wall-hung) still has none.
    2391: "atlantic-alfea-extensa-duo.webp",  # Alfea Extensa Duo A.I. 5
    2392: "atlantic-alfea-extensa-duo.webp",  # Alfea Extensa Duo A.I. 6
    2393: "atlantic-alfea-extensa-duo.webp",  # Alfea Extensa Duo A.I. 8
    2394: "atlantic-alfea-extensa-duo.webp",  # Alfea Extensa Duo A.I. 10
    2376: ["atlantic-ixtra-m.webp", "atlantic-ixtra-m-cutaway.webp"],  # Ixtra M Ixtra M 9
    2377: ["atlantic-ixtra-m.webp", "atlantic-ixtra-m-cutaway.webp"],  # Ixtra M Ixtra M 12
    2378: ["atlantic-ixtra-m.webp", "atlantic-ixtra-m-cutaway.webp"],  # Ixtra M Ixtra M TRI 12
    2379: ["atlantic-ixtra-m.webp", "atlantic-ixtra-m-cutaway.webp"],  # Ixtra M Ixtra M 15
    2380: ["atlantic-ixtra-m.webp", "atlantic-ixtra-m-cutaway.webp"],  # Ixtra M Ixtra M TRI 15
    2381: ["atlantic-ixtra-m.webp", "atlantic-ixtra-m-cutaway.webp"],  # Ixtra M Ixtra M TRI 17
    2382: "atlantic-geolia.webp",  # Geolia Geolia 5
    2383: "atlantic-geolia.webp",  # Geolia Geolia 7
    2384: "atlantic-geolia.webp",  # Geolia Geolia 10
    2385: "atlantic-geolia.webp",  # Geolia Geolia 13
    2386: "atlantic-geolia.webp",  # Geolia Geolia 17
    2395: ["atlantic-alfea-excellia-outdoor.webp", "atlantic-alfea-excellia-indoor.webp"],  # Alfea Excellia A.I. 11
    2396: ["atlantic-alfea-excellia-outdoor.webp", "atlantic-alfea-excellia-indoor.webp"],  # Alfea Excellia A.I. 14
    2397: ["atlantic-alfea-excellia-outdoor.webp", "atlantic-alfea-excellia-indoor.webp"],  # Alfea Excellia A.I. TRI 11
    2398: ["atlantic-alfea-excellia-outdoor.webp", "atlantic-alfea-excellia-indoor.webp"],  # Alfea Excellia A.I. TRI 14
    2399: ["atlantic-alfea-excellia-outdoor.webp", "atlantic-alfea-excellia-indoor.webp"],  # Alfea Excellia A.I. TRI 16
    2400: ["atlantic-alfea-excellia-duo-indoor.webp", "atlantic-alfea-excellia-duo-outdoor.webp"],  # Alfea Excellia Duo A.I. 11
    2401: ["atlantic-alfea-excellia-duo-indoor.webp", "atlantic-alfea-excellia-duo-outdoor.webp"],  # Alfea Excellia Duo A.I. 14
    2402: ["atlantic-alfea-excellia-duo-indoor.webp", "atlantic-alfea-excellia-duo-outdoor.webp"],  # Alfea Excellia Duo A.I. TRI 11
    2403: ["atlantic-alfea-excellia-duo-indoor.webp", "atlantic-alfea-excellia-duo-outdoor.webp"],  # Alfea Excellia Duo A.I. TRI 14
    2404: ["atlantic-alfea-excellia-duo-indoor.webp", "atlantic-alfea-excellia-duo-outdoor.webp"],  # Alfea Excellia Duo A.I. TRI 16
    2405: "atlantic-loria-outdoor.webp",  # Loria LORIA 6004
    2406: "atlantic-loria-outdoor.webp",  # Loria LORIA 6006
    2407: "atlantic-loria-outdoor.webp",  # Loria LORIA 6008
    2408: "atlantic-loria-outdoor.webp",  # Loria LORIA 6010
    2409: ["atlantic-loria-duo-indoor.webp", "atlantic-loria-outdoor.webp"],  # Loria Duo LORIA DUO 6004
    2410: ["atlantic-loria-duo-indoor.webp", "atlantic-loria-outdoor.webp"],  # Loria Duo LORIA DUO 6006
    2411: ["atlantic-loria-duo-indoor.webp", "atlantic-loria-outdoor.webp"],  # Loria Duo LORIA DUO 6008
    2412: ["atlantic-loria-duo-indoor.webp", "atlantic-loria-outdoor.webp"],  # Loria Duo LORIA DUO 6010
    1444: "octopus-cosy-6.jpg",
    1445: "octopus-cosy-9.jpg",
    1446: "octopus-cosy-12.jpg",
    # ── Added 21 Oct 2026 from images supplied in the Images folder (permission granted per copyright register) ──
    405: "bosch-compress-7000i-aw.webp",  # Bosch Compress 7000i AW 9kW (230V) 8738210257
    1406: "viessmann-vitocal-300-w-pro-ww.webp",  # Viessmann Vitocal 300-W Pro WW Vitocal 300-W Pro WW 301.B125
    1407: "viessmann-vitocal-300-w-pro-ww.webp",  # Viessmann Vitocal 300-W Pro WW Vitocal 300-W Pro WW 301.B155
    1408: "viessmann-vitocal-300-w-pro-ww.webp",  # Viessmann Vitocal 300-W Pro WW Vitocal 300-W Pro WW 302.B125
    1409: "viessmann-vitocal-300-w-pro-ww.webp",  # Viessmann Vitocal 300-W Pro WW Vitocal 300-W Pro WW 302.B155
    1410: "viessmann-vitocal-300-w-pro-ww.webp",  # Viessmann Vitocal 300-W Pro WW Vitocal 300-W Pro WW 302.B200
    1411: "viessmann-vitocal-300-w-pro-ww.webp",  # Viessmann Vitocal 300-W Pro WW Vitocal 300-W Pro WW 302.B250
    1412: "viessmann-vitocal-300-w-pro-ww.webp",  # Viessmann Vitocal 300-W Pro WW Vitocal 300-W Pro WW 302.B300
    2387: "atlantic-alfea-extensa.webp",  # Atlantic Alfea Extensa A.I. 5
    2388: "atlantic-alfea-extensa.webp",  # Atlantic Alfea Extensa A.I. 6
    2389: "atlantic-alfea-extensa.webp",  # Atlantic Alfea Extensa A.I. 8
    2390: "atlantic-alfea-extensa.webp",  # Atlantic Alfea Extensa A.I. 10
    2435: "clivet-elfoenergy-magnum-hw.webp",  # Clivet Elfoenergy Magnum HW WSAN-XEM HW 35.4
    2436: "clivet-elfoenergy-magnum-hw.webp",  # Clivet Elfoenergy Magnum HW WSAN-XEM HW 40.4
    2437: "clivet-elfoenergy-magnum-hw.webp",  # Clivet Elfoenergy Magnum HW WSAN-XEM HW 45.4
    2438: "clivet-elfoenergy-magnum-hw.webp",  # Clivet Elfoenergy Magnum HW WSAN-XEM HW 50.4
    2439: "clivet-elfoenergy-magnum-hw.webp",  # Clivet Elfoenergy Magnum HW WSAN-XEM HW 55.4
    2440: "clivet-elfoenergy-magnum-hw.webp",  # Clivet Elfoenergy Magnum HW WSAN-XEM HW 60.4
    2441: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 122
    2442: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 162
    2443: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 182
    2444: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 222
    2445: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 262
    2446: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 302
    2447: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 352
    2448: "clivet-elfoenergy-duct-medium.webp",  # Clivet Elfoenergy Duct Medium WSN-XEE 402
    2486: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 80.3
    2487: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 90.4
    2488: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 100.4
    2489: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 110.4
    2490: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 120.4
    2491: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 130.4
    2492: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 145.4
    2493: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 160.4
    2494: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 185.5
    2495: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 210.6
    2496: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 225.6
    2497: "clivet-spinchiller4-excellence.webp",  # Clivet Spinchiller4 Excellence WSAN-YSC4 240.6
    2498: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 90.3
    2499: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 100.3
    2500: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 110.4
    2501: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 120.4
    2502: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 130.4
    2503: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 145.4
    2504: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 160.4
    2505: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 185.5
    2506: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 210.6
    2507: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 225.6
    2508: "clivet-spinchiller4-premium.webp",  # Clivet Spinchiller4 Premium WSAN-YSC4 240.6
    2525: "clivet-elfoenergy-storm-evo.webp",  # Clivet Elfoenergy Storm Evo WSAN-YES 18.2
    2526: "clivet-elfoenergy-storm-evo.webp",  # Clivet Elfoenergy Storm Evo WSAN-YES 20.2
    2527: "clivet-elfoenergy-storm-evo.webp",  # Clivet Elfoenergy Storm Evo WSAN-YES 25.2
    2528: "clivet-elfoenergy-storm-evo.webp",  # Clivet Elfoenergy Storm Evo WSAN-YES 30.2
    2529: "clivet-elfoenergy-storm-evo.webp",  # Clivet Elfoenergy Storm Evo WSAN-YES 35.2
    2530: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 70.4
    2531: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 75.4
    2532: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 80.4
    2533: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 85.4
    2534: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 90.4
    2535: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 100.4
    2536: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 110.4
    2537: "clivet-spinchiller3.webp",  # Clivet Spinchiller3 WSH-XSC3 120.4
    2538: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT9-EVI
    2539: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT10-EVI
    2540: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT18
    2541: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT18-3PH
    2542: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT18-EVI
    2543: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT22-EVI
    2544: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT26-3PH
    2545: "cool-energy-invertech-ivt.webp",  # Cool Energy inverTech iVT CE-iVT32-3PH
    2705: "kronoterm-versi-o-1f.webp",  # Kronoterm VERSI-O 1F VERSI-O 1F
    2706: "kronoterm-versi-i-1f.webp",  # Kronoterm VERSI-I 1F VERSI-I 1F
    2707: "kronoterm-versi-i-3f.webp",  # Kronoterm VERSI-I 3F (400V) VERSI-I 3F
    2708: "kronoterm-versi-x-1f.webp",  # Kronoterm VERSI-X 1F VERSI-X 1F
    3455: "cool-energy-proinverter-ih32-3ph.webp",  # Cool Energy ProInverter iH32+ 3PH CE-iH32+ 3PH
    3456: "cool-energy-proinverter-ih40-3ph.webp",  # Cool Energy ProInverter iH40+ 3PH CE-iH40+ 3PH
    3457: "cool-energy-proinverter-ih60-3ph.webp",  # Cool Energy ProInverter iH60+ 3PH CE-iH60+ 3PH
    3460: "cool-energy-proinverter-ih120-3ph.webp",  # Cool Energy ProInverter iH120+ 3PH CE-iH120+ 3PH
    3802: "amitime-heatlite-m-fm-range-single-fan.webp",  # Amitime HeatLITE M-FM Range HeatLITE06M-FM
    3803: "amitime-heatlite-m-fm-range-single-fan.webp",  # Amitime HeatLITE M-FM Range HeatLITE09M-FM
    3804: "amitime-heatlite-m-fm-range-single-fan.webp",  # Amitime HeatLITE M-FM Range HeatLITE12M-FM
    3805: "amitime-heatlite-m-fm-range-twin-fan.webp",  # Amitime HeatLITE M-FM Range HeatLITE15M-FM
    3806: "amitime-heatlite-m-fm-range-twin-fan.webp",  # Amitime HeatLITE M-FM Range HeatLITE19M-FM
    3807: ["amitime-powerstar-series-commercial-heat-pumps.webp", "amitime-powerstar-series-commercial-heat-pumps-2.webp", "amitime-powerstar-series-commercial-heat-pumps-3.webp"],  # Amitime PowerSTAR+ Series Commercial Heat Pumps PowerSTAR+ 30M
    3808: ["amitime-powerstar-series-commercial-heat-pumps.webp", "amitime-powerstar-series-commercial-heat-pumps-2.webp", "amitime-powerstar-series-commercial-heat-pumps-3.webp"],  # Amitime PowerSTAR+ Series Commercial Heat Pumps PowerSTAR+ 40M
    3809: ["amitime-powerstar-series-commercial-heat-pumps.webp", "amitime-powerstar-series-commercial-heat-pumps-2.webp", "amitime-powerstar-series-commercial-heat-pumps-3.webp"],  # Amitime PowerSTAR+ Series Commercial Heat Pumps PowerSTAR+ 80M
    4298: ["bexie-monobloc-heat-pump.webp", "bexie-monobloc-heat-pump-2.webp"],  # Bexie Monobloc Heat Pump BEMHP-V4WR1P
    4299: ["bexie-monobloc-heat-pump.webp", "bexie-monobloc-heat-pump-2.webp"],  # Bexie Monobloc Heat Pump BEMHP-V6WR1P
    4312: "viessmann-vitocal-200-a-ie.webp",  # Viessmann Vitocal 200-A ie 6kW AWMOF-201.A1.06-230-V004
    4313: "viessmann-vitocal-200-a-ie.webp",  # Viessmann Vitocal 200-A ie 8kW AWMOF-201.A1.08-230-V004
    4314: "viessmann-vitocal-200-a-ie.webp",  # Viessmann Vitocal 200-A ie 10kW AWMOF-201.A1.10-230-V004
    4315: "viessmann-vitocal-200-a-ie.webp",  # Viessmann Vitocal 200-A ie 12kW AWMOF-201.A1.12-230-V004
    4446: "bosch-compress-3400i-aws-new.webp",  # Bosch Compress 3400i AWS CS3400iAWS 4 OR-S
    4537: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 2.1
    4538: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 3.1
    4539: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 4.1
    4540: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 5.1
    4541: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 6.1
    4542: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 7.1
    4543: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 8.1
    4544: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 6.1T
    4545: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 7.1T
    4546: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 8.1T
    4547: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 9.1
    4548: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 10.1
    4549: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 12.1
    4550: ["clivet-elfoenergy-edge-evo-2-0.webp", "clivet-elfoenergy-edge-evo-2-0-2.webp"],  # Clivet ELFOEnergy Edge EVO 2.0 WiSAN-YME 1 S 14.1
    4687: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.B06
    4688: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.B08
    4689: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.B10
    4690: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.B13
    4691: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.B17
    4692: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.A21
    4693: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.A29
    4694: "viessmann-vitocal-300-g.webp",  # Viessmann Vitocal 300-G BW 301.A45
    4695: "viessmann-vitocal-350-g.webp",  # Viessmann Vitocal 350-G BW 351.B20
    4696: "viessmann-vitocal-350-g.webp",  # Viessmann Vitocal 350-G BW 351.B27
    4697: "viessmann-vitocal-350-g.webp",  # Viessmann Vitocal 350-G BW 351.B33
    4698: "viessmann-vitocal-350-g.webp",  # Viessmann Vitocal 350-G BW 351.B42
    4700: "viessmann-vitocal-350-a-indoor-installation.webp",  # Viessmann Vitocal 350-A (indoor installation) AWHI 351.A10
    4702: "viessmann-vitocal-350-a-indoor-installation.webp",  # Viessmann Vitocal 350-A (indoor installation) AWHI 351.A14
    4704: "viessmann-vitocal-350-a-indoor-installation.webp",  # Viessmann Vitocal 350-A (indoor installation) AWHI 351.A20
    4705: "viessmann-vitocal-300-a.webp",  # Viessmann Vitocal 300-A AWO-AC 301.B11
    4706: "viessmann-vitocal-300-a.webp",  # Viessmann Vitocal 300-A AWO-AC 301.B14
    4707: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G BWC 201.A06
    4708: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G BWC 201.A08
    4709: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G BWC 201.A10
    4712: "viessmann-vitocal-222-g.webp",  # Viessmann Vitocal 222-G BWT-M 221.B10
    4724: "ideal-heating-ecomod-290ht.webp",  # Ideal Heating ECOMOD 290HT ECOMOD 290HT 15kW
    4725: "ideal-heating-ecomod-290ht.webp",  # Ideal Heating ECOMOD 290HT ECOMOD 290HT 18kW
    4726: "ideal-heating-ecomod-290ht.webp",  # Ideal Heating ECOMOD 290HT ECOMOD 290HT 27kW
    4727: "ideal-heating-ecomod-290ht.webp",  # Ideal Heating ECOMOD 290HT ECOMOD 290HT 40kW
    4728: "ideal-heating-ecomod-290ht.webp",  # Ideal Heating ECOMOD 290HT ECOMOD 290HT 50kW
    4729: "ideal-heating-ecomod-290ht.webp",  # Ideal Heating ECOMOD 290HT ECOMOD 290HT 65kW
    4760: "carrier-aquasnap-30awh-ng.webp",  # Carrier AquaSnap 30AWH-NG AquaSnap 30AWH004H1--NG
    4762: "carrier-aquasnap-30awh-ng.webp",  # Carrier AquaSnap 30AWH-NG AquaSnap 30AWH006H1--NG
    4764: "carrier-aquasnap-30awh-ng.webp",  # Carrier AquaSnap 30AWH-NG AquaSnap 30AWH008H1--NG
    4766: "carrier-aquasnap-30awh-ng.webp",  # Carrier AquaSnap 30AWH-NG AquaSnap 30AWH010H1--NG
    4768: "carrier-aquasnap-30awh-ng.webp",  # Carrier AquaSnap 30AWH-NG AquaSnap 30AWH010H19-NG
    4772: "carrier-aquasnap-30awh-ng.webp",  # Carrier AquaSnap 30AWH-NG AquaSnap 30AWH013H19-NG
    4776: "carrier-aquasnap-30awh-ng.webp",  # Carrier AquaSnap 30AWH-NG AquaSnap 30AWH016H19-NG
    4814: "viessmann-vitocal-242-g.webp",  # Viessmann Vitocal 242-G BWT 241.A06
    4815: "viessmann-vitocal-242-g.webp",  # Viessmann Vitocal 242-G BWT 241.A08
    4816: "viessmann-vitocal-242-g.webp",  # Viessmann Vitocal 242-G BWT 241.A10
    4817: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-M-AC-AF 101.A06
    4818: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-M-AC-AF 101.A08
    4819: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-M-AC-AF 101.A10
    4820: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-M-AC-AF 101.A12
    4821: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-M-AC-AF 101.A14
    4822: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-M-AC-AF 101.A16
    4840: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC 201.B06
    4841: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC 201.B08
    4842: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC 201.B10
    4843: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC 201.B13
    4844: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC 201.B17
    4845: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC-M 201.B06
    4846: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC-M 201.B08
    4847: "viessmann-vitocal-200-g.webp",  # Viessmann Vitocal 200-G Vitocal 200-G BWC-M 201.B10
    5244: "clivet-edge-f-6-1.webp",  # Clivet Edge F 6.1 WiSAN-PME 1 S 6.1T
    5245: "clivet-edge-f-7-1.webp",  # Clivet Edge F 7.1 WiSAN-PME 1 S 7.1T
    5246: "clivet-edge-f-8-1.webp",  # Clivet Edge F 8.1 WiSAN-PME 1 S 8.1T
    5247: "clivet-edge-pro-4-1.webp",  # Clivet Edge Pro 4.1 WiSAN-PMP 1 S 4.1T
    5248: "clivet-edge-pro-4-1.webp",  # Clivet Edge Pro 5.1 WiSAN-PMP 1 S 5.1T
    5249: "clivet-edge-pro-4-1.webp",  # Clivet Edge Pro 6.1 WiSAN-PMP 1 S 6.1T
    5250: "clivet-edge-pro-4-1.webp",  # Clivet Edge Pro 7.1 WiSAN-PMP 1 S 7.1T
    5251: "clivet-edge-pro-4-1.webp",  # Clivet Edge Pro 8.1 WiSAN-PMP 1 S 8.1T
    5252: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 45.4 EN
    5253: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 45.4 LN
    5254: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 45.4 SC
    5255: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 50.4 EN
    5256: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 50.4 LN
    5257: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 50.4 SC
    5258: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 55.4 EN
    5259: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 55.4 LN
    5260: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 55.4 SC
    5261: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 60.4 EN
    5262: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 60.4 LN
    5263: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 60.4 SC
    5264: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 65.4 EN
    5265: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 65.4 LN
    5266: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 65.4 SC
    5267: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 70.4 EN
    5268: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 70.4 LN
    5269: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 70.4 SC
    5270: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 75.4 EN
    5271: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 75.4 LN
    5272: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 75.4 SC
    5273: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 80.4 EN
    5274: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 80.4 LN
    5275: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 80.4 SC
    5276: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 85.4 EN
    5277: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 85.4 LN
    5278: "clivet-large-evo.webp",  # Clivet Large EVO WiSAN-YEE1 85.4 SC
    5279: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 EXC-EN 43,2
    5280: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 EXC-EN 45,2
    5281: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 EXC-SC 43,2
    5282: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 EXC-SC 45,2
    5284: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 PRM-EN 45,2
    5285: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 PRM-EN 50,2
    5286: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 PRM-EN 55,2
    5287: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 PRM-SC 45,2
    5288: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 PRM-SC 50,2
    5289: "clivet-sheen-evo-2-0.webp",  # Clivet Sheen EVO 2.0 WiSAN-YSE1 PRM-SC 55,2
    5414: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE040RXEDEG/EU
    5416: "samsung-ehs-mono-r32.webp",  # Samsung EHS Mono R32 AE050RXYDEG/EU
    5417: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE060RXEDEG/EU
    5421: "samsung-ehs-mono-r290.webp",  # Samsung EHS Mono R290 AE080CXYDGK/EU
    5422: "samsung-ehs-mono-r32.webp",  # Samsung EHS Mono R32 AE080RXYDEG/EU
    5424: "samsung-ehs-tdm-plus-r410a.webp",  # Samsung EHS TDM Plus (R410A) AE090MXTPEH/EU
    5425: "samsung-ehs-tdm-plus-r410a.webp",  # Samsung EHS TDM Plus (R410A) AE090MXTPGH/EU
    5426: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE090RXEDEG/EU
    5427: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE090RXEDGG/EU
    5432: "samsung-ehs-tdm-plus-r410a.webp",  # Samsung EHS TDM Plus (R410A) AE120MXTPEH/EU
    5433: "samsung-ehs-tdm-plus-r410a.webp",  # Samsung EHS TDM Plus (R410A) AE120MXTPGH/EU
    5434: "samsung-ehs-mono-r32.webp",  # Samsung EHS Mono R32 AE120RXYDEG/EU
    5436: "samsung-ehs-mono-ht-quiet-r32.webp",  # Samsung EHS Mono HT Quiet R32 AE140BXYDGG/EU
    5443: "samsung-ehs-tdm-plus-r410a.webp",  # Samsung EHS TDM Plus (R410A) AE160MXTPEH/EU
    5444: "samsung-ehs-tdm-plus-r410a.webp",  # Samsung EHS TDM Plus (R410A) AE160MXTPGH/EU
    5445: "samsung-ehs-mono-r32.webp",  # Samsung EHS Mono R32 AE160RXYDEG/EU
    5446: "samsung-ehs-mono-r32.webp",  # Samsung EHS Mono R32 AE160RXYDGG/EU
    5479: "carrier-aquasnap-30awh-m-r32.webp",  # Carrier Aquasnap 30AWH-M (R32) 30AWH004H---M
    5480: "carrier-aquasnap-30awh-m-r32.webp",  # Carrier Aquasnap 30AWH-M (R32) 30AWH006H---M
    5481: "carrier-aquasnap-30awh-m-r32.webp",  # Carrier Aquasnap 30AWH-M (R32) 30AWH008H---M
    5482: "carrier-aquasnap-30awh-m-r32.webp",  # Carrier Aquasnap 30AWH-M (R32) 30AWH010H---M
    5483: "carrier-aquasnap-30awh-m-r32.webp",  # Carrier Aquasnap 30AWH-M (R32) 30AWH012H---M
    5489: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH004HP-C--C-
    5490: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH006HP-C--C-
    5491: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH008HP-C--C-
    5492: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH010HP-C--C-
    5493: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH012HP-C--C-
    5494: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH012HP9C--C-
    5495: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH014HP-C--C-
    5496: "carrier-aquasnap-30awh-p-r290.webp",  # Carrier Aquasnap 30AWH-P (R290) 30AWH014HP9C--C-
    5740: "bosch-compress-7400i-aw.webp",  # Bosch Compress 7400i AW CS7400iAW 5 ORE
    5741: "bosch-compress-7400i-aw.webp",  # Bosch Compress 7400i AW CS7400iAW 7 ORE
    6275: "viessmann-vitocal-222-s.webp",  # Viessmann Vitocal 222-S AWBT-M-E-AC 221.E06
    6276: "viessmann-vitocal-222-s.webp",  # Viessmann Vitocal 222-S AWBT-M-E-AC 221.E08
    6277: "viessmann-vitocal-222-s.webp",  # Viessmann Vitocal 222-S AWBT-M-E-AC 221.E10
    6278: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH004R
    6279: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH006R
    6280: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH008R
    6281: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH010R
    6282: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH012R
    6283: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH014R
    6284: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH016R
    6285: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH012R
    6286: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH014R
    6287: "carrier-aquasnap-30awh-r-r32.webp",  # Carrier Aquasnap 30AWH-R (R32) 30AWH016R
    6300: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE125DXEDEG/EU
    6301: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE125DXEDGG/EU
    6302: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE160DXEDEG/EU
    6303: "samsung-ehs-split-r32-gen-7.webp",  # Samsung EHS Split R32 (Gen 7) AE160DXEDGG/EU
    6310: "viessmann-vitocal-222-g.webp",  # Viessmann Vitocal 222-G BWT 221.B06
    6311: "viessmann-vitocal-222-g.webp",  # Viessmann Vitocal 222-G BWT 221.B08
    6312: "viessmann-vitocal-222-g.webp",  # Viessmann Vitocal 222-G BWT 221.B10
    6313: "viessmann-vitocal-222-g.webp",  # Viessmann Vitocal 222-G BWT-M 221.B06
    6314: "viessmann-vitocal-222-g.webp",  # Viessmann Vitocal 222-G BWT-M 221.B08
    6315: "viessmann-vitocal-300-a.webp",  # Viessmann Vitocal 300-A AWO-AC 301.B07
    6316: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-AC 101.A14
    6317: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-AC 101.A16
    6318: "viessmann-vitocal-100-a.webp",  # Viessmann Vitocal 100-A Vitocal 100-A AWO-AC 101.A18
    6319: "viessmann-vitocal-242-g.webp",  # Viessmann Vitocal 242-G BWT-M 241.A06
    6320: "viessmann-vitocal-242-g.webp",  # Viessmann Vitocal 242-G BWT-M 241.A08
    6321: "viessmann-vitocal-242-g.webp",  # Viessmann Vitocal 242-G BWT-M 241.A10
    # ── Added 27 Oct 2026 - Adlar images supplied in the Images folder ──
    2767: "adlar-aurora-ii-core.webp",  # Adlar Aurora II Core 4kW
    2768: "adlar-aurora-ii-pro.webp",  # Adlar Aurora II Pro 6kW
    2769: "adlar-aurora-ii-pro.webp",  # Adlar Aurora II Pro 10kW
    2770: "adlar-aurora-ii-pro.webp",  # Adlar Aurora II Pro 14kW
    # ── Added 28 Oct 2026 - Aira images supplied in the Images folder ──
    1777: ["aira-6-8kw.webp", "aira-installed-house.webp", "aira-installed-snow.webp", "aira-detail.webp", "aira-range.webp"],  # Aira 6kW
    1778: ["aira-6-8kw.webp", "aira-installed-house.webp", "aira-installed-snow.webp", "aira-detail.webp", "aira-range.webp"],  # Aira 8kW
    1779: ["aira-12kw.webp", "aira-detail.webp", "aira-range.webp"],  # Aira 12kW
    1780: ["aira-12kw.webp", "aira-detail.webp", "aira-range.webp"],  # Aira 12kW (400V)
    # ── Added 29 Oct 2026 - Baxi images supplied in the Images folder ──
    374: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    375: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    376: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    377: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    378: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    379: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    380: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    381: "baxi-hp40-monobloc.webp",  # Baxi HP40 Monobloc
    382: "baxi-hp60-high-monobloc.webp",  # Baxi HP60 High Monobloc
    383: "baxi-hp60-high-monobloc.webp",  # Baxi HP60 High Monobloc
    384: "baxi-hp60-high-monobloc.webp",  # Baxi HP60 High Monobloc
    385: "baxi-hp60-high-monobloc.webp",  # Baxi HP60 High Monobloc
    386: "baxi-hp60-high-monobloc.webp",  # Baxi HP60 High Monobloc
    387: "baxi-hp60-high-monobloc.webp",  # Baxi HP60 High Monobloc
    388: "baxi-hp60-high-monobloc.webp",  # Baxi HP60 High Monobloc
    2723: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    2724: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    2725: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    2726: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    2727: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    2728: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    2729: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    2730: "baxi-hp40-monobloc.webp",  # Baxi HP50 Monobloc (same casing as HP40)
    4716: "baxi-auriga-hp-plus-20-30.webp",  # Baxi Auriga HP+
    4717: "baxi-auriga-hp-plus-20-30.webp",  # Baxi Auriga HP+
    # ── Added 4 Dec 2026 - Sabroe images supplied in the Images folder (one photo per range) ──
    2771: "sabroe-hitemhp.webp",  # Sabroe HitemHP 104 S
    2772: "sabroe-hitemhp.webp",  # Sabroe HitemHP 104 L
    2773: "sabroe-hitemhp.webp",  # Sabroe HitemHP 106 S
    2774: "sabroe-hitemhp.webp",  # Sabroe HitemHP 106 L
    2775: "sabroe-hitemhp.webp",  # Sabroe HitemHP 108 S
    2776: "sabroe-hitemhp.webp",  # Sabroe HitemHP 108 L
    2777: "sabroe-hitemhp.webp",  # Sabroe HitemHP 112 S
    2778: "sabroe-hitemhp.webp",  # Sabroe HitemHP 112 L
    2779: "sabroe-hitemhp.webp",  # Sabroe HitemHP 116 S
    2780: "sabroe-hitemhp.webp",  # Sabroe HitemHP 116 L
    2781: "sabroe-dualpac.webp",  # Sabroe DualPAC 24-W
    2782: "sabroe-dualpac.webp",  # Sabroe DualPAC 26-W
    2783: "sabroe-dualpac.webp",  # Sabroe DualPAC 28-W
    2784: "sabroe-dualpac.webp",  # Sabroe DualPAC 104-W
    2785: "sabroe-dualpac.webp",  # Sabroe DualPAC 106-W
    2786: "sabroe-dualpac.webp",  # Sabroe DualPAC 108-W
    2787: "sabroe-dualpac.webp",  # Sabroe DualPAC 112-W
    2788: "sabroe-dualpac.webp",  # Sabroe DualPAC 116-W
    2789: "sabroe-dualpac.webp",  # Sabroe DualPAC 704-W
    2790: "sabroe-dualpac.webp",  # Sabroe DualPAC 706-W
    2791: "sabroe-dualpac.webp",  # Sabroe DualPAC 708-W
    2792: "sabroe-dualpac.webp",  # Sabroe DualPAC 712-W
    2793: "sabroe-dualpac.webp",  # Sabroe DualPAC 716-W
    2794: "sabroe-heatpac.webp",  # Sabroe HeatPAC 24-W
    2795: "sabroe-heatpac.webp",  # Sabroe HeatPAC 26-W
    2796: "sabroe-heatpac.webp",  # Sabroe HeatPAC 28-W
    2797: "sabroe-heatpac.webp",  # Sabroe HeatPAC 104-W
    2798: "sabroe-heatpac.webp",  # Sabroe HeatPAC 106-W
    2799: "sabroe-heatpac.webp",  # Sabroe HeatPAC 108-W
    2800: "sabroe-heatpac.webp",  # Sabroe HeatPAC 112-W
    2801: "sabroe-heatpac.webp",  # Sabroe HeatPAC 116-W
    2802: "sabroe-heatpac.webp",  # Sabroe HeatPAC 704-W
    2803: "sabroe-heatpac.webp",  # Sabroe HeatPAC 706-W
    2804: "sabroe-heatpac.webp",  # Sabroe HeatPAC 708-W
    2805: "sabroe-heatpac.webp",  # Sabroe HeatPAC 712-W
    2806: "sabroe-heatpac.webp",  # Sabroe HeatPAC 716-W
    2807: "sabroe-hicahp.webp",  # Sabroe HicaHP 193S-W
    2808: "sabroe-hicahp.webp",  # Sabroe HicaHP 233S-W
    2809: "sabroe-hicahp.webp",  # Sabroe HicaHP 273S-W
    2810: "sabroe-hicahp.webp",  # Sabroe HicaHP 273L-W
    2811: "sabroe-hicahp.webp",  # Sabroe HicaHP 273S/283L-W
    2812: "sabroe-hicahp.webp",  # Sabroe HicaHP 273L/355S
}
# Cylinder / tank photos (Nov 2026), keyed by cylinders.json id. Sizes in one range
# share a photo; a few sizes without their own photo reuse a sibling's (noted).
CYL_IMAGE_BY_ID = {
    249: "cyl-es-heat-pumps-mhb-r290-hydrobox.webp",  # ES Heat Pumps MHB Hydro Box (ES MHB R290, 120184)
    1: "cyl-adlar-fjord.webp",  # Adlar Fjord 120L hot water heat pump cylinder
    2: "cyl-adlar-fjord.webp",  # Adlar Fjord 200L hot water heat pump cylinder
    3: "cyl-adlar-fjord.webp",  # Adlar Fjord 300L hot water heat pump cylinder
    4: "cyl-aira-iu-250.webp",  # Aira Indoor Unit 250L
    5: "cyl-aira-iu-100.webp",  # Aira Indoor Unit 100L
    6: "cyl-aira-buffer-100.webp",  # Aira Buffer Tank 100L
    8: "cyl-aira-slim-150.webp",  # Aira Slimline hot water cylinder 150L
    12: "cyl-aira-iu-compact.webp",  # Aira Indoor Unit Compact (hydrobox)
    52: "cyl-amitime-ecostar-pro-m-aio.webp",  # Amitime EcoSTAR Pro M-AIO indoor tower (integrated DHW)
    53: ["cyl-amitime-ecostar-heatstar-m-aio.webp", "cyl-amitime-heatstar-m-aio.webp"],  # Amitime EcoSTAR / HeatSTAR+ M-AIO indoor tower (integrated DHW)
    54: "cyl-amitime-heatstar-s-aio.webp",  # Amitime HeatSTAR+ S-AIO split indoor tower (integrated DHW)
    69: "cyl-ariston-nimbus-compact-m-net.webp",  # Ariston Nimbus Compact M Net R32 integrated cylinder 180L
    70: "cyl-ariston-nimbus5-iu.webp",  # Ariston Nimbus 5 150L indoor unit
    71: "cyl-ariston-nimbus5-iu.webp",  # Ariston Nimbus 5 180L indoor unit
    72: "cyl-ariston-nimbus5-iu.webp",  # Ariston Nimbus 5 210L indoor unit
    78: "cyl-atlantic-extensa-duo.webp",  # Atlantic Alfea Extensa Duo integrated DHW tank 190L
    80: "cyl-atlantic-ixtra-m.webp",  # Atlantic Ixtra M Heating and SHW
    81: "cyl-atlantic-ixtra-m.webp",  # Atlantic Ixtra M Heating Only
    82: "cyl-atlantic-ixtra-m.webp",  # Atlantic Ixtra M Heating Only + Buffer
    83: "cyl-atlantic-hydraulic-module.webp",  # Atlantic Extensa / Excellia hydraulic module
    86: "cyl-baxi-assure-ashp.webp",  # Baxi Assure ASHP cylinder 210L (7837415)
    87: "cyl-baxi-assure-ashp.webp",  # Baxi Assure ASHP cylinder 250L (7837492)
    88: "cyl-baxi-assure-ashp.webp",  # Baxi Assure ASHP cylinder 300L (7837563)
    89: "cyl-baxi-ashp-pp.webp",  # Baxi ASHP pre-plumbed cylinder 210L
    90: "cyl-baxi-ashp-pp.webp",  # Baxi ASHP pre-plumbed cylinder 250L
    91: "cyl-baxi-ashp-pp.webp",  # Baxi ASHP pre-plumbed cylinder 300L
    92: "cyl-baxi-ashp-pp.webp",  # Baxi ASHP pre-plumbed cylinder 170L
    93: "cyl-baxi-assure-hp.webp",  # Baxi Assure heat pump cylinder 210L
    94: "cyl-baxi-assure-hp.webp",  # Baxi Assure heat pump cylinder 250L
    95: "cyl-baxi-assure-hp.webp",  # Baxi Assure heat pump cylinder 300L
    97: "cyl-bosch-greenstorage-wb.webp",  # Bosch Greenstorage WB Range Heat Pump 150 - 300L photo used for range
    98: "cyl-bosch-greenstorage-wb.webp",  # Bosch Greenstorage WB Range Heat Pump 180 - 300L photo used for range
    99: "cyl-bosch-greenstorage-wb.webp",  # Bosch Greenstorage WB Range Heat Pump 210 - 300L photo used for range
    100: "cyl-bosch-greenstorage-wb.webp",  # Bosch Greenstorage WB Range Heat Pump 250 - 300L photo used for range
    101: "cyl-bosch-greenstorage-wb.webp",  # Bosch Greenstorage WB Range Heat Pump 300 - 300L photo used for range
    102: "cyl-bosch-5800i-pp.webp",  # Bosch Compress 5800i AW pre-plumbed cylinder 180L slimline
    103: "cyl-bosch-5800i-pp.webp",  # Bosch Compress 5800i AW pre-plumbed cylinder 210L
    104: "cyl-bosch-5800i-pp.webp",  # Bosch Compress 5800i AW pre-plumbed cylinder 250L
    111: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 120L
    112: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 150L
    113: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 180L
    114: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 200L
    115: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 250L
    116: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 300L
    117: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 400L
    118: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 500L
    119: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder 600L
    120: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder slimline 150L
    121: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder slimline 170L
    122: "cyl-carrier-hp-cyl.webp",  # Carrier Heat pump cylinder slimline 200L
    128: "cyl-carrier-slim-pp.webp",  # Carrier Heat pump cylinder slimline 150L – pre-plumbed
    129: "cyl-carrier-slim-pp.webp",  # Carrier Heat pump cylinder slimline 170L – pre-plumbed
    130: "cyl-carrier-slim-pp.webp",  # Carrier Heat pump cylinder slimline 200L – pre-plumbed
    131: "cyl-clivet-acs-x.webp",  # Clivet ACS200X 200L DHW tank
    132: "cyl-clivet-acs-x.webp",  # Clivet ACS300X 300L DHW tank
    133: "cyl-clivet-acs-x.webp",  # Clivet ACS500X 500L DHW tank
    138: "cyl-coolenergy-ce-inox-dc.webp",  # Cool Energy CE-INOX200DC 200L
    139: "cyl-coolenergy-ce-inox-dc.webp",  # Cool Energy CE-INOX250DC 250L
    140: "cyl-coolenergy-ce-inox-dc.webp",  # Cool Energy CE-INOX300DC 300L
    141: "cyl-coolenergy-ce-b.webp",  # Cool Energy CE-B60 60L buffer tank
    142: "cyl-coolenergy-ce-b.webp",  # Cool Energy CE-B120 120L buffer tank
    152: "cyl-daikin-ekhwsu.webp",  # Daikin EKHWSU150D3V3 150L
    153: "cyl-daikin-ekhwsu.webp",  # Daikin EKHWSU180D3V3 180L
    154: "cyl-daikin-ekhwsu.webp",  # Daikin EKHWSU200D3V3 200L
    155: "cyl-daikin-ekhwsu.webp",  # Daikin EKHWSU250D3V3 250L
    156: "cyl-daikin-ekhwsu.webp",  # Daikin EKHWSU300D3V3 300L
    157: "cyl-daikin-ppc.webp",  # Daikin 150L pre-plumbed cylinder
    158: "cyl-daikin-ppc.webp",  # Daikin 180L pre-plumbed cylinder
    159: "cyl-daikin-ppc.webp",  # Daikin 210L pre-plumbed cylinder
    160: "cyl-daikin-ppc.webp",  # Daikin 250L pre-plumbed cylinder
    161: "cyl-daikin-ppc.webp",  # Daikin 300L pre-plumbed cylinder
    162: "cyl-daikin-ppc-slim.webp",  # Daikin 150L slimline pre-plumbed cylinder
    163: "cyl-daikin-ppc-slim.webp",  # Daikin 180L slimline pre-plumbed cylinder
    164: "cyl-daikin-ekhwp-pb.webp",  # Daikin EKHWP300PB 300L thermal store
    165: "cyl-daikin-ekhwp-pb.webp",  # Daikin EKHWP500PB 500L thermal store
    168: ["cyl-daikin-integrated-1.webp", "cyl-daikin-integrated-2.webp", "cyl-daikin-integrated-3.webp"],  # Daikin Altherma 3 integrated tank 180L
    169: ["cyl-daikin-integrated-1.webp", "cyl-daikin-integrated-2.webp", "cyl-daikin-integrated-3.webp"],  # Daikin Altherma 3 integrated tank 230L
    170: "cyl-daikin-ekhwp-b.webp",  # Daikin EKHWP300B 300L thermal store
    314: "cyl-grant-qr2sc150.webp",  # Grant QR2SC150
    315: "cyl-grant-qr2sc250.webp",  # Grant QR2SC180 - sibling size photo (QR2SC250)
    316: "cyl-grant-qr2sc250.webp",  # Grant QR2SC210 - sibling size photo (QR2SC250)
    317: "cyl-grant-qr2sc250.webp",  # Grant QR2SC250
    318: "cyl-grant-qr2sc300.webp",  # Grant QR2SC300
    319: "cyl-grant-qr2sc150sl.webp",  # Grant QR2SC150SL
    320: "cyl-grant-qr2sc150sl.webp",  # Grant QR2SC180SL - sibling size photo (QR2SC150SL)
    321: "cyl-grant-qr2sc210sl.webp",  # Grant QR2SC210SL
    322: "cyl-grant-qr2sc250pp.webp",  # Grant QR2SC210PP - sibling size photo (QR2SC250PP)
    323: "cyl-grant-qr2sc250pp.webp",  # Grant QR2SC250PP
    324: "cyl-grant-qr2sc300pp.webp",  # Grant QR2SC300PP
    325: "cyl-grant-qr2smart-pp.webp",  # Grant QR2SMART180PP
    326: "cyl-grant-qr2smart-pp.webp",  # Grant QR2SMART210PP
    327: "cyl-grant-qr2smart-pp.webp",  # Grant QR2SMART250PP
    328: "cyl-grant-qr2smart-pp.webp",  # Grant QR2SMART300PP
    329: "cyl-grant-qr2intsc210.webp",  # Grant QR2INTSC210
    330: "cyl-grant-qrtc210.webp",  # Grant QRTC210
    331: "cyl-grant-qrtc250.webp",  # Grant QRTC250
    332: "cyl-grant-qrtc300.webp",  # Grant QRTC300
    402: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 150L 1 zone
    403: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 150L 1 zone slimline
    404: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 180L 1 zone
    405: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 180L 1 zone slimline
    406: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 210L low loss header, 2 zone
    407: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 210L low loss header, 2 zone slimline
    408: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 180L buffer, 1 zone
    409: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 180L buffer, 2 zone
    410: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 210L buffer, 1 zone
    411: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 210L buffer, 2 zone
    412: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 250L buffer, 1 zone
    413: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 250L buffer, 2 zone
    414: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 300L buffer, 1 zone
    415: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 300L buffer, 2 zone
    416: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 150L 1 zone
    417: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 150L 1 zone slimline
    418: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 180L 1 zone
    419: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 180L 1 zone slimline
    420: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 210L low loss header, 2 zone
    421: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 210L low loss header, 2 zone slimline
    422: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 250L low loss header, 2 zone
    423: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 300L low loss header, 2 zone
    424: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 180L buffer, 1 zone
    425: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 180L buffer, 2 zone
    426: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 210L buffer, 1 zone
    427: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 210L buffer, 2 zone
    428: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 250L buffer, 1 zone
    429: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 250L buffer, 2 zone
    430: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 300L buffer, 1 zone
    431: "cyl-ideal-hp290-pp.webp",  # Ideal Heating HP290 pre-plumbed 300L buffer, 2 zone
    432: "cyl-ideal-pp-lite.webp",  # Ideal Heating Pre-plumbed hot water cylinder 180L slimline
    433: "cyl-ideal-pp-lite.webp",  # Ideal Heating Pre-plumbed hot water cylinder 250L
    434: "cyl-ideal-pp-lite.webp",  # Ideal Heating Pre-plumbed hot water cylinder 300L
    435: "cyl-ideal-pp-lite.webp",  # Ideal Heating Pre-plumbed hot water cylinder 150L slimline
    436: "cyl-ideal-pp-lite.webp",  # Ideal Heating Pre-plumbed hot water cylinder 180L
    437: "cyl-ideal-pp-lite.webp",  # Ideal Heating Pre-plumbed hot water cylinder 210L
    438: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 250L low loss header, 2 zone
    439: "cyl-ideal-logic-air-pp.webp",  # Ideal Heating Logic Air pre-plumbed 300L low loss header, 2 zone
    660: "cyl-samsung-climatehub.webp",  # Samsung ClimateHub split indoor unit DHW tank 200L
    661: "cyl-samsung-standalone-slim.webp",  # Samsung Standalone 150L slimline heat pump cylinder
    662: "cyl-samsung-standalone.webp",  # Samsung Standalone 150L heat pump cylinder
    663: "cyl-samsung-standalone.webp",  # Samsung Standalone 180L heat pump cylinder
    664: "cyl-samsung-standalone.webp",  # Samsung Standalone 210L heat pump cylinder
    665: "cyl-samsung-standalone.webp",  # Samsung Standalone 250L heat pump cylinder
    666: "cyl-samsung-standalone.webp",  # Samsung Standalone 300L heat pump cylinder
    667: "cyl-samsung-standalone-slim.webp",  # Samsung Standalone 180L slimline heat pump cylinder
    668: "cyl-samsung-standalone-slim.webp",  # Samsung Standalone 210L slimline heat pump cylinder
    669: "cyl-samsung-pp-slim.webp",  # Samsung Pre-plumbed 150L slimline heat pump cylinder
    670: "cyl-samsung-pp-slim.webp",  # Samsung Pre-plumbed 180L slimline heat pump cylinder
    780: "cyl-viessmann-vitocal-222a.webp",  # Viessmann Vitocal 222-A integrated DHW cylinder 220L
    781: ["cyl-viessmann-vitocal-151a-1.webp", "cyl-viessmann-vitocal-151a-2.webp"],  # Viessmann Vitocal 151-A integrated hot water tank 190L
    782: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 120L
    783: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 150L
    784: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 170L
    785: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 200L
    786: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 250L
    787: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 300L
    788: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 400L
    789: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 500L
    790: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder 600L
    791: "cyl-viessmann-hp-cyl-pp.webp",  # Viessmann Vitocal heat pump cylinder 150L pre-plumbed
    792: "cyl-viessmann-hp-cyl-pp.webp",  # Viessmann Vitocal heat pump cylinder 180L pre-plumbed
    793: "cyl-viessmann-hp-cyl-pp.webp",  # Viessmann Vitocal heat pump cylinder 200L pre-plumbed
    794: "cyl-viessmann-hp-cyl-pp.webp",  # Viessmann Vitocal heat pump cylinder 250L pre-plumbed
    795: "cyl-viessmann-hp-cyl-pp.webp",  # Viessmann Vitocal heat pump cylinder 300L pre-plumbed
    796: "cyl-viessmann-hp-combi.webp",  # Viessmann Vitocal heat pump combi cylinder 150/50L
    797: "cyl-viessmann-hp-combi.webp",  # Viessmann Vitocal heat pump combi cylinder 170/50L
    798: "cyl-viessmann-hp-combi.webp",  # Viessmann Vitocal heat pump combi cylinder 200/50L
    799: "cyl-viessmann-hp-combi.webp",  # Viessmann Vitocal heat pump combi cylinder 225/50L
    800: "cyl-viessmann-hp-combi.webp",  # Viessmann Vitocal heat pump combi cylinder 250/60L
    801: "cyl-viessmann-hp-combi.webp",  # Viessmann Vitocal heat pump combi cylinder 300/60L
    802: ["cyl-viessmann-vitocell-300v-1.webp", "cyl-viessmann-vitocell-300v-2.webp"],  # Viessmann Vitocell 300-V EVIB-160-S4
    803: ["cyl-viessmann-vitocell-300v-1.webp", "cyl-viessmann-vitocell-300v-2.webp"],  # Viessmann Vitocell 300-V EVIB-200-S4
    804: ["cyl-viessmann-vitocell-300v-1.webp", "cyl-viessmann-vitocell-300v-2.webp"],  # Viessmann Vitocell 300-V EVIB-160-S3
    805: ["cyl-viessmann-vitocell-300v-1.webp", "cyl-viessmann-vitocell-300v-2.webp"],  # Viessmann Vitocell 300-V EVIB-200-S3
    806: ["cyl-viessmann-vitocell-300v-1.webp", "cyl-viessmann-vitocell-300v-2.webp"],  # Viessmann Vitocell 300-V EVIC-300-S3
    807: ["cyl-viessmann-vitocell-300v-1.webp", "cyl-viessmann-vitocell-300v-2.webp"],  # Viessmann Vitocell 300-V EVIA-500-S2
    808: ["cyl-viessmann-vitocell-300b-1.webp", "cyl-viessmann-vitocell-300b-2.webp"],  # Viessmann Vitocell 300-B EVBC-300-S3
    809: ["cyl-viessmann-vitocell-300b-1.webp", "cyl-viessmann-vitocell-300b-2.webp"],  # Viessmann Vitocell 300-B EVBA-500-S2
    810: ["cyl-viessmann-vitocell-100e-1.webp", "cyl-viessmann-vitocell-100e-2.webp"],  # Viessmann Vitocell 100-E SVW 200
    811: ["cyl-viessmann-vitocell-100e-1.webp", "cyl-viessmann-vitocell-100e-2.webp"],  # Viessmann Vitocell 100-E 400
    812: ["cyl-viessmann-vitocell-100e-1.webp", "cyl-viessmann-vitocell-100e-2.webp"],  # Viessmann Vitocell 100-E 750
    813: ["cyl-viessmann-vitocell-100e-1.webp", "cyl-viessmann-vitocell-100e-2.webp"],  # Viessmann Vitocell 100-E 950
    814: ["cyl-viessmann-vitocell-140e-1.webp", "cyl-viessmann-vitocell-140e-2.webp"],  # Viessmann Vitocell 140-E 750
    815: ["cyl-viessmann-vitocell-140e-1.webp", "cyl-viessmann-vitocell-140e-2.webp"],  # Viessmann Vitocell 140-E 950
    816: ["cyl-viessmann-vitocell-160e-1.webp", "cyl-viessmann-vitocell-160e-2.webp"],  # Viessmann Vitocell 160-E 750
    817: ["cyl-viessmann-vitocell-160e-1.webp", "cyl-viessmann-vitocell-160e-2.webp"],  # Viessmann Vitocell 160-E 950
    818: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder slimline 150L
    819: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder slimline 170L
    820: "cyl-viessmann-hp-cyl.webp",  # Viessmann Vitocal heat pump cylinder slimline 200L
}
_PRODUCT_IMAGE_CACHE = {}

def _copy_product_image(fname):
    """Copy one registered image file into the build output (cached), return
    its site-relative URL, or None if the source file is missing."""
    if fname in _PRODUCT_IMAGE_CACHE:
        return _PRODUCT_IMAGE_CACHE[fname]
    src = os.path.join(PRODUCT_IMAGE_SRC_DIR, fname)
    if not os.path.isfile(src):
        return None
    out_rel = f"{PRODUCT_IMAGE_OUT_DIR}/{fname}"
    dest = os.path.join(ROOT, out_rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(src, dest)
    url = f"{BASE_URL}/{out_rel}"
    _PRODUCT_IMAGE_CACHE[fname] = url
    return url

def _product_image_entry(p):
    """Look up the raw PRODUCT_IMAGE_BY_CODE/BY_ID entry for a product: a
    single filename, a list of filenames (gallery, first = primary), or
    None."""
    code = p.get("product_code")
    entry = PRODUCT_IMAGE_BY_CODE.get(code) if code else None
    if not entry:
        entry = PRODUCT_IMAGE_BY_ID.get(p.get("id"))
    return entry

def get_product_images(p):
    """Return the full list of site-relative photo URLs for a product (may
    be empty). First item is always the primary/hero photo."""
    entry = _product_image_entry(p)
    if not entry:
        return []
    fnames = entry if isinstance(entry, list) else [entry]
    urls = [_copy_product_image(f) for f in fnames]
    return [u for u in urls if u]

def get_product_image(p):
    """Return the site-relative URL for a product's primary photo, or None
    if this SKU has no photo registered. Writes the file into the build
    output the first time it's needed (same copy-on-build approach as
    get_logo_url)."""
    urls = get_product_images(p)
    return urls[0] if urls else None

def product_card(p):
    bits = [t for t in (p.get("hp_type"), cap_str(p),
            (f"SCOP {num(p['scop'])}" if p.get("scop") is not None else None),
            ("BUS eligible" if p.get("bus_eligible") else None)) if t]
    bits_str = " \u00b7 ".join(bits)
    mfr = p.get("manufacturer", "")
    logo = get_logo_url(mfr)
    return (f'<a class="card has-logo" href="{BASE_URL}/products/{p["_slug"]}/">'
            f'<img class="logo-thumb" src="{logo}" alt="{esc(mfr)} logo" loading="lazy" width="40" height="40">'
            f'<span><div class="m">{esc(p["model"])}</div>'
            f'<div class="s">{esc(bits_str)}</div></span></a>')

def load_suppliers():
    """Parse the MFR_SUPPLIERS map (strict JSON) out of the app's index.html."""
    p = os.path.join(ROOT, "index.html")
    if not os.path.exists(p):
        return {}
    t = open(p, encoding="utf-8").read()
    i = t.find("const MFR_SUPPLIERS = ")
    if i == -1:
        return {}
    start = t.find("{", i)
    end = t.find("\n};", start)
    if end == -1:
        return {}
    try:
        return json.loads(t[start:end + 2])
    except Exception:
        return {}

SUPPLIERS = load_suppliers()

def render_suppliers(p):
    s = SUPPLIERS.get(p.get("manufacturer"))
    if not s:
        return ""
    pid, mfr, model = p.get("id"), p.get("manufacturer"), p.get("model")
    rows = []
    if s.get("direct"):
        onclick = track_attr("manufacturer_direct", pid, mfr, model, None)
        rows.append(f'<tr><th>Availability</th><td>Direct sales from manufacturer: '
                    f'<a href="{esc(s["direct"])}" rel="nofollow" target="_blank" onclick="{onclick}">{esc(p["manufacturer"])}</a></td></tr>')
    for sup in (s.get("suppliers") or [])[:5]:
        onclick = track_attr("retailer", pid, mfr, model, sup["name"])
        rows.append(f'<tr><th>UK Supplier</th><td>'
                    f'<a href="{esc(sup["url"])}" rel="nofollow" target="_blank" onclick="{onclick}">{esc(sup["name"])}</a></td></tr>')
    if not rows:
        return ""
    return '<h2 class="sec">Where to buy (UK)</h2><table class="spec">' + "".join(rows) + "</table>"

def render_mcs(p):
    if not p.get("mcs_listed"):
        return ""
    link = (f' <a href="{esc(p["mcs_url"])}" target="_blank" rel="noopener nofollow" '
            f'style="display:inline-flex;align-items:center;gap:4px;background:#0B6656;color:#fff;'
            f'font-size:11px;font-weight:600;padding:4px 10px;border-radius:20px;text-decoration:none;'
            f'vertical-align:middle">View on MCS &#8599;</a>') if p.get("mcs_url") else ""
    cert = (f' <span style="font-weight:500;color:#5A6A65">Cert no. {esc(p["mcs_cert"])}</span>') if p.get("mcs_cert") else ""
    return ('<p style="margin:14px 0 0;font-size:13.5px;color:#0B6656;font-weight:600">'
            '&#10003; MCS listed product &mdash; eligible for the Boiler Upgrade Scheme, '
            f'subject to an MCS-certified installation.{cert}{link}</p>')

_MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
def nice_date(v):
    """'2026-07-21' or '21/07/2026' -> '21 Jul 2026' (anything else returned as-is)."""
    if not v: return None
    s = str(v).strip()[:10]
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", s) or None
    if m: y, mo, d = m.groups()
    else:
        m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
        if not m: return s
        d, mo, y = m.groups()
    try: return f"{int(d)} {_MONTHS[int(mo)-1]} {y}"
    except Exception: return s

def render_verified(p):
    return ""

def render_correction(p):
    from urllib.parse import quote
    url = f"{BASE_URL}/products/{p['_slug']}/"
    cop = p.get("cop"); scop = p.get("scop")
    subject = f"Data correction: {p.get('manufacturer','')} {p.get('model','')} (ID {p.get('id')})"
    body = (
        "I would like to suggest a correction to the following heat pump record on Heat Pump Database.\n\n"
        "--- Product (please keep this section so we can identify the record) ---\n"
        f"ID: {p.get('id')}\n"
        f"Manufacturer: {p.get('manufacturer','')}\n"
        f"Model: {p.get('model','')}\n"
        + (f"Product code: {p.get('product_code')}\n" if p.get('product_code') else "")
        + f"Page: {url}\n"
        f"Current COP: {cop if cop is not None else '—'}" + (f" ({p.get('cop_cond')})" if p.get('cop_cond') else "") + "\n"
        f"Current SCOP: {scop if scop is not None else '—'}" + (f" ({p.get('scop_cond')})" if p.get('scop_cond') else "") + "\n"
        f"Verification: {p['verified'] if p.get('verified') else 'Awaiting verification'}\n\n"
        "--- Your correction ---\n"
        "Which field(s) are incorrect:\n\n"
        "Correct value(s):\n\n"
        "Source (datasheet link / certificate number, so we can verify):\n\n"
    )
    href = "mailto:info@heatpumpdatabase.com?subject=" + quote(subject) + "&body=" + quote(body)
    return (f'<p style="margin:10px 0 0;font-size:12.5px"><a href="{esc(href)}" '
            f'style="color:#5A6A65">&#9998; Suggest a correction to this data</a></p>')

def _seg(p):
    return "C" if p.get("type") == "Commercial" else "R"

def _cools(p):
    return "cool" in (p.get("mode") or "").lower()

def find_alternatives(p, pool, n=3):
    """Three closest products from OTHER manufacturers: same source type and market segment,
    nearest maximum capacity (log ratio), preferring the same heating/cooling capability.
    The interactive app (index.html, altsFor) uses the identical rule."""
    import math
    cap = p.get("cap_max")
    if not isinstance(cap, (int, float)) or cap <= 0:
        return []
    scored = []
    for q in pool:
        if q is p or q.get("id") == p.get("id") or q.get("manufacturer") == p.get("manufacturer"):
            continue
        qc = q.get("cap_max")
        if not isinstance(qc, (int, float)) or qc <= 0:
            continue
        s = abs(math.log(qc / cap))
        if _cools(p) != _cools(q): s += 0.15
        if q.get("scop") is None: s += 0.05
        if s > 0.7:
            continue
        scored.append((round(s, 6), q.get("id") or 0, q))
    scored.sort(key=lambda t: (t[0], t[1]))
    out, seen = [], set()
    for _, _, q in scored:
        m = q.get("manufacturer")
        if m in seen: continue
        seen.add(m); out.append(q)
        if len(out) == n: break
    return out

def alt_card(q):
    mfr = q.get("manufacturer", "")
    rows = []
    c = cap_str(q)
    if c: rows.append(("Capacity", c))
    if q.get("scop") is not None:
        rows.append(("SCOP", num(q["scop"]) + (f" ({esc(q['scop_cond'])})" if q.get("scop_cond") else "")))
    elif q.get("cop") is not None:
        rows.append(("COP", num(q["cop"]) + (f" ({esc(q['cop_cond'])})" if q.get("cop_cond") else "")))
    if q.get("noise") is not None: rows.append(("Sound power", f"{num(q['noise'])} dB(A)"))
    if q.get("refrigerant"): rows.append(("Refrigerant", esc(q["refrigerant"])))
    if q.get("price_min") is not None:
        pmin, pmax = q["price_min"], q.get("price_max")
        rows.append(("Price", f"~&pound;{money(pmin)}" if (pmax is None or pmax == pmin)
                     else f"&pound;{money(pmin)}&ndash;&pound;{money(pmax)}"))
    dl = "".join(f"<dt>{k}</dt><dd>{v}</dd>" for k, v in rows)
    return (f'<a class="alt-card" href="{BASE_URL}/products/{q["_slug"]}/">'
            f'<div class="ah"><img src="{get_logo_url(mfr)}" alt="{esc(mfr)} logo" loading="lazy" width="32" height="32">'
            f'<div><div class="am">{esc(q.get("model") or "")}</div>'
            f'<div class="amf">{esc(mfr)}{(" &middot; " + esc(q["product_code"])) if q.get("product_code") else ""}</div></div></div>'
            f'<dl>{dl}</dl></a>')

def render_alternatives(p, by_type):
    pool = [q for q in by_type.get(p.get("hp_type"), []) if _seg(q) == _seg(p)]
    alts = find_alternatives(p, pool)
    if not alts:
        return ""
    lbl = TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type"))
    return (f'<h2 class="sec">Alternatives to consider</h2>'
            f'<p class="alt-why">Three {esc(lbl or "")} heat pumps from other manufacturers '
            f'closest in capacity to this one.</p>'
            f'<div class="alt-grid">' + "".join(alt_card(q) for q in alts) + '</div>')

TITLE_MAX = 60

def product_title(display_name, p):
    """SERP title for a product page. Google truncates at roughly 60
    characters, so the old '{name} \u2014 Specifications | Heat Pump Database'
    (37 characters of suffix) was cut off on most pages. Pick the most
    descriptive suffix that still fits; Google shows the site name separately.
    'Datasheet' and 'SCOP' are terms people search alongside model names."""
    # tidy model names that carry a size token after a comma, e.g.
    # "Nimbus Pocket M Net R32, 50" -> "Nimbus Pocket M Net R32 50"
    name = re.sub(r",\s+(?=\d[\w.]*$)", " ", display_name).strip()
    eff = "SCOP" if p.get("scop") is not None else ("COP" if p.get("cop") is not None else None)
    options = ([f"{name} \u2014 Specs, {eff} & Datasheet"] if eff else []) + [
        f"{name} \u2014 Specs & Datasheet",
        f"{name} Specifications",
        f"{name} Specs",
    ]
    for t in options:
        if len(t) <= TITLE_MAX:
            return t
    # Euan (28 Oct 2026): don't abbreviate or cut words from model names.
    # If even "{name} Specs" is too long, use the full name on its own and
    # accept the overrun - Google truncates, but the name stays intact.
    return name

_ABBR = [(r"\((\d{3})V\)", r"\1V"), (r"\s+installation\b", ""), (r"\bGeneration\b", "Gen"), (r"\bHigh Performance\b", "HP"),
         (r"\s*\(bi-bloc / All in One\)", " Bi-bloc AIO"), (r"\bAll[- ]in[- ]One\b", "AIO"),
         (r"\s+-\s+DHW integrated\b", " DHW"), (r"\bmonobloc\b", "Mono"), (r"\bMonobloc\b", "Mono"),
         (r"\bhigh[- ]pressure pump\b", "HP pump"), (r"\bTemperature\b", "Temp"),
         (r"\bSeries\b", ""), (r"\s{2,}", " ")]

def shorten_name(name, limit):
    """Fit a long display name into `limit` characters without losing the
    part that tells same-named SKUs apart (the final bracket, e.g. '(16 kW)'
    or '(PUHZ-W85YAA)'). Abbreviate common words first, then drop earlier
    brackets, then trim words from the end of the series name."""
    n = name
    for pat, sub in _ABBR:
        if len(n) <= limit:
            break
        n = re.sub(pat, sub, n).strip()
    if len(n) <= limit:
        return n
    m = re.match(r"^(.*?)\s*(\([^()]*\))\s*$", n)
    core, tail = (m.group(1), " " + m.group(2)) if m else (n, "")
    while len(core + tail) > limit and re.search(r"\s*\([^()]*\)", core):
        core = re.sub(r"\s*\([^()]*\)(?!.*\()", "", core, count=1).strip()
    words = core.split()
    while len(" ".join(words) + tail) > limit and len(words) > 2:
        words.pop()
    return (" ".join(words) + tail).strip()

def render_product(p, by_mfr, by_type):
    slug = p["_slug"]
    url  = f"{BASE_URL}/products/{slug}/"
    mfr, model = p.get("manufacturer", ""), p.get("model", "")
    mslug = slugify(mfr)

    # Disambiguation: many manufacturers reuse one generic model/series name across
    # several distinct SKUs (capacity variants, phase variants, etc.), distinguished
    # only by product_code. Left alone, every such page would share an identical
    # <title>/<h1> - bad for both search matching and readers. Append whatever
    # actually distinguishes this SKU from its same-named siblings.
    siblings = [q for q in by_mfr.get(mfr, []) if q.get("model") == model]
    disambig = ""
    if len(siblings) > 1:
        caps = set((q.get("cap_min"), q.get("cap_max")) for q in siblings)
        codes = set(str(q.get("product_code")) for q in siblings)
        if len(caps) > 1 and cap_str(p):
            disambig = f" ({cap_str(p)})"
            # Capacity alone is not always enough: several SKUs can share a model
            # name *and* a capacity, differing only by product code. Where that
            # happens, fall back to the code so no two pages end up with an
            # identical name (and therefore an identical title and description).
            same = [q for q in siblings if cap_str(q) == cap_str(p)]
            if len(same) > 1 and len(codes) > 1 and p.get("product_code"):
                disambig = f" ({p['product_code']})"
        elif len(codes) > 1 and p.get("product_code"):
            disambig = f" ({p['product_code']})"
        # Same code listed twice (e.g. Carrier 30AWH-R 1-phase and 3-phase
        # share a code): add the phase so the names stay unique.
        if disambig and p.get("product_code") and disambig == f" ({p['product_code']})":
            twins = [q for q in siblings if str(q.get("product_code")) == str(p.get("product_code"))]
            if len(twins) > 1:
                def _ph(q):
                    el = str(q.get("electrical") or "")
                    return "3-ph" if ("Three" in el or "400" in el) else ("1-ph" if ("Single" in el or "230" in el) else None)
                extra = None
                if len({cap_str(q) for q in twins}) > 1 and cap_str(p):
                    extra = cap_str(p)
                elif len({q.get("refrigerant") for q in twins}) > 1 and p.get("refrigerant"):
                    extra = p["refrigerant"]
                elif len({_ph(q) for q in twins}) > 1 and _ph(p):
                    extra = _ph(p)
                if extra:
                    disambig = f" ({p['product_code']}, {extra})"
    display_name = f"{mfr} {model}{disambig}"

    # Meta description (v309). Leads with the real headline numbers - output,
    # refrigerant, SCOP/COP with its test basis, max flow temperature and sound
    # power - so every product snippet is unique and specific. (An earlier
    # version withheld values to push clicks; the Oct 2026 SEO audit found
    # 4,500+ near-identical template descriptions, so the values are back.)
    # Items are in priority order and dropped from the end to fit ~158 chars;
    # the closing hook points at what the snippet can't show (test conditions,
    # datasheet, comparison).
    hp_word = TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type") or "").split(" (")[0].lower()
    def _cond(v):
        v = str(v or "").strip()
        return f" ({v})" if v and len(v) <= 12 and re.match(r"^[AWBE]-?\d", v, re.I) else ""
    _dn = re.sub(r",\s+(?=\d[\w.]*$)", " ", display_name).strip()
    lead = f"{_dn}: "
    cs = cap_str(p)
    if cs and cs in _dn: cs = None   # capacity already in the product name
    lead += (f"{cs} {hp_word} heat pump" if cs else f"{hp_word} heat pump").strip()
    d_bits = []
    if p.get("refrigerant"): d_bits.append(str(p["refrigerant"]))
    if p.get("scop") is not None: d_bits.append(f"SCOP {num(p['scop'])}{_cond(p.get('scop_cond'))}")
    elif p.get("cop") is not None: d_bits.append(f"COP {num(p['cop'])}{_cond(p.get('cop_cond'))}")
    if p.get("flow_temp_max") is not None: d_bits.append(f"flow up to {num(p['flow_temp_max'])}\u00b0C")
    if p.get("noise") is not None: d_bits.append(f"{num(p['noise'])} dB(A)")
    if p.get("scop") is not None and p.get("cop") is not None: d_bits.append(f"COP {num(p['cop'])}{_cond(p.get('cop_cond'))}")
    if p.get("bus_eligible"): d_bits.append("BUS eligible")
    if p.get("price_min") is not None: d_bits.append(f"from \u00a3{num(p['price_min'])}")
    hooks = [" Full specs, test conditions & datasheet.", " Full specs & datasheet.", ""]
    def _mk(bits, hook):
        body = lead + (", " + ", ".join(bits) if bits else "") + "."
        return body + hook
    desc = None
    for hook in hooks:
        bits = list(d_bits)
        while bits and len(_mk(bits, hook)) > 158:
            bits.pop()
        cand = _mk(bits, hook)
        # prefer keeping at least two figures over keeping the hook
        if len(cand) <= 158 and (len(bits) >= min(2, len(d_bits)) or hook == ""):
            desc = cand; break
    if desc is None:
        desc = _mk([], "")
    if len(desc) < 110:
        # thin spec sheets: add what else we know so the snippet isn't short
        more = []
        if p.get("mode") and "cool" in str(p["mode"]).lower(): more.append("Heats and cools")
        if p.get("op_temp_min") is not None: more.append(f"Runs down to {num(p['op_temp_min'])}\u00b0C outside")
        ph = (p.get("electrical") or "")
        if "Three" in ph: more.append("Three-phase supply")
        elif "Single" in ph: more.append("Single-phase supply")
        if p.get("type"): more.append(f"{p['type']} use")
        more.append(f"Compare it free on {SITE_NAME}")
        for m in more:
            cand = desc + " " + m + "."
            if len(cand) > 160: break
            desc = cand
            if len(desc) >= 110: break

    rows = "".join(f"<tr><th>{l}</th><td>{v}</td></tr>" for l, v in spec_rows(p))
    badges = "".join(f'<span class="badge">{esc(b)}</span>' for b in [
        TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type")),
        p.get("type"), p.get("refrigerant"),
        (cap_str(p) if cap_str(p) else None)] if b)
    if p.get("bus_eligible"):
        badges = '<span class="badge badge-bus">&#10003; BUS eligible</span>' + badges

    extra = ""
    if p.get("description"): extra += f"<p>{esc(p['description'])}</p>"
    notes_html = f'<div class="notes">{extra}</div>' if extra else ""

    mfr_link = ""
    if p.get("product_url"):
        onclick = track_attr("manufacturer", p.get("id"), mfr, model, None)
        mfr_link = (f'<p style="margin-top:16px"><a class="cta" href="{esc(p["product_url"])}" '
                    f'rel="nofollow" target="_blank" onclick="{onclick}">View manufacturer page &rarr;</a></p>')

    # related: same manufacturer, then same type (different mfr)
    same_mfr = [q for q in by_mfr.get(mfr, []) if q["_slug"] != slug][:8]
    same_typ = [q for q in by_type.get(p.get("hp_type"), []) if q.get("manufacturer") != mfr][:6]
    rel = ""
    if same_mfr:
        rel += f'<h2 class="sec">More from {esc(mfr)}</h2><div class="grid">' + \
               "".join(product_card(q) for q in same_mfr) + "</div>"
    if same_typ:
        lbl = TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type"))
        rel += f'<h2 class="sec">Other {esc(lbl)} heat pumps</h2><div class="grid">' + \
               "".join(product_card(q) for q in same_typ) + "</div>"

    _rg = RANGE_BY_PID.get(p.get("id"))
    crumb_items = [("Home", f"{BASE_URL}/"),
                   ("Manufacturers", f"{BASE_URL}/manufacturers/"),
                   (mfr, f"{BASE_URL}/manufacturers/{mslug}/")]
    if _rg and _rg["name"] != model:
        crumb_items.append((_rg["name"], range_url(_rg)))
    crumb_items.append((model, None))
    range_html = ""
    if _rg:
        range_html = (f'<p class="sub" style="margin-top:6px">Part of the <a href="{range_url(_rg)}">{esc(range_label(_rg))} range</a> '
                      f'&mdash; compare all {len(_rg["products"])} sizes side by side &rarr;</p>')

    # "Also known as" line: retailers/datasheets/articles often list the same SKU
    # under slightly different names or codes. Surfacing known aliases helps a
    # visitor confirm they've landed on the right page even if they searched using
    # a different source's naming, and feeds the alternateName values below.
    aliases = [a for a in (p.get("aliases") or []) if a and a.strip() and a.strip() != model]
    aliases_html = ""
    if aliases:
        aliases_html = (f'<p class="sub">Also known as: '
                         f'{esc(", ".join(aliases))}</p>')

    # Minimal schema.org identity block: name/alternateName/sku/manufacturer.
    # We deliberately omit offers/review/aggregateRating rather than fabricate
    # commerce or ratings data this site doesn't have. Google's "Product"
    # rich-result type requires one of those three properties, and flags pages
    # typed as Product without them as a Search Console structured-data error
    # (seen 2026-08-21: "Either offers, review, or aggregateRating should be
    # specified"). Since we're not seeking Product rich results, we use
    # schema.org's ProductModel type instead - "a datasheet or vendor
    # specification of a product", which is exactly what this page is - a
    # spec sheet, not a commerce listing. Google's Product-snippet validator
    # only checks items typed exactly "Product", so ProductModel isn't
    # subject to the offers/review/aggregateRating requirement, and every
    # other property below (brand, sku, image, category, additionalProperty
    # specs) remains valid since ProductModel inherits from Product. (If real
    # pricing/reviews are ever added, switch back to "Product" and add a
    # valid offers/aggregateRating block.)
    # Products with a checked UK retailer price are typed as Product with an
    # AggregateOffer (eligible for Google product snippets); the rest stay
    # ProductModel so Search Console doesn't flag a missing offers field.
    _pmin, _pmax = p.get("price_min"), p.get("price_max")
    _priced = isinstance(_pmin, (int, float)) and _pmin > 0
    product_ld = {
        "@context": "https://schema.org",
        "@type": "Product" if (_priced or ALWAYS_PRODUCT_SCHEMA) else "ProductModel",
        "name": display_name,
        "manufacturer": {"@type": "Organization", "name": mfr},
    }
    alt_names = list(dict.fromkeys(aliases + ([p["product_code"]] if p.get("product_code") else [])))
    if alt_names:
        product_ld["alternateName"] = alt_names
    if p.get("product_code"):
        product_ld["sku"] = p["product_code"]
    if url:
        product_ld["url"] = url
    # Rich attributes: description, brand, image, category, and the key
    # specifications as PropertyValue entries (still no offers/review — see above).
    product_ld["brand"] = {"@type": "Brand", "name": p.get("manufacturer_company") or mfr}
    if _priced:
        _hi = _pmax if isinstance(_pmax, (int, float)) and _pmax >= _pmin else _pmin
        product_ld["offers"] = {"@type": "AggregateOffer", "priceCurrency": "GBP",
                                "lowPrice": round(float(_pmin), 2), "highPrice": round(float(_hi), 2)}
        if url:
            product_ld["offers"]["url"] = url
    if p.get("description"):
        product_ld["description"] = p["description"]
    product_ld["image"] = get_product_image(p) or get_logo_url(mfr)
    if p.get("hp_type"):
        product_ld["category"] = TYPE_LABEL.get(p["hp_type"], p["hp_type"])
    props = []
    def prop(name, value, unit=None):
        if value is None or value == "":
            return
        pv = {"@type": "PropertyValue", "name": name, "value": value}
        if unit:
            pv["unitText"] = unit
        props.append(pv)
    prop("Heat pump type", TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type")))
    prop("Refrigerant", p.get("refrigerant"))
    cap = cap_str(p)
    prop("Heating capacity", cap)
    if p.get("cop") is not None:
        prop("COP" + (f" ({p['cop_cond']})" if p.get("cop_cond") else ""), p["cop"])
    if p.get("scop") is not None:
        prop("SCOP" + (f" ({p['scop_cond']})" if p.get("scop_cond") else ""), p["scop"])
    if p.get("seer") is not None:
        prop("SEER", p["seer"])
    if p.get("flow_temp_max") is not None:
        prop("Max flow temperature", p["flow_temp_max"], "\u00b0C")
    if p.get("noise") is not None:
        prop("Sound power level", p["noise"], "dB(A)")
    if p.get("refrigerant"):
        pass
    if p.get("mode"):
        prop("Mode", p["mode"])
    if p.get("bus_eligible"):
        prop("Boiler Upgrade Scheme", "Listed on Ofgem BUS Product Eligibility List")
    if p.get("electrical"):
        prop("Electrical supply", p["electrical"])
    if props:
        product_ld["additionalProperty"] = props

    logo = get_logo_url(mfr)
    photos = get_product_images(p)
    photo = photos[0] if photos else None
    if photo:
        thumbs_html = ""
        if len(photos) > 1:
            thumb_items = "".join(
                f'<img class="product-photo-thumb{" active" if i == 0 else ""}" src="{u}" '
                f'alt="{esc(display_name)} photo {i+1}" loading="lazy" width="52" height="52" '
                f'onclick="event.stopPropagation();document.querySelector(\'.product-photo\').src=this.src;'
                f'document.querySelectorAll(\'.product-photo-thumb\').forEach(t=>t.classList.remove(\'active\'));'
                f'this.classList.add(\'active\')">'
                for i, u in enumerate(photos))
            thumbs_html = f'<div class="product-photo-thumbs">{thumb_items}</div>'
        photo_html = (f'<div class="product-photo-block"><img class="product-photo" src="{photo}" '
                      f'alt="{esc(display_name)}" width="320" height="320" loading="eager" '
                      f'onclick="openPhotoLightbox(this.src,this.alt)">'
                      f'{thumbs_html}'
                      f'<div class="photo-credit">Image courtesy of {esc(mfr)} &middot; click photo to enlarge</div></div>')
    else:
        photo_html = ""
    body = (crumbs(crumb_items) +
            photo_html +
            f'<div class="mfr-header"><img class="mfr-logo-sm" src="{logo}" alt="{esc(mfr)} logo" width="32" height="32">'
            f"<h1>{esc(display_name)}</h1></div>"
            f'<p class="sub">Specifications and technical data</p>'
            f'{aliases_html}'
            f'<div class="badges">{badges}</div>'
            f'{range_html}'
            f'<table class="spec">{rows}</table>'
            f'<p style="margin-top:14px"><a class="cta" href="{BASE_URL}/products/{slug}/data-sheet/" rel="nofollow">Free data sheet (PDF) &rarr;</a></p>'
            + (f'<p style="margin-top:10px"><a class="cta" href="{BASE_URL}/heat-pump-noise-calculator/?id={p.get("id")}" rel="nofollow">Check noise at a neighbour&rsquo;s window (MCS 020 a) &rarr;</a></p>'
               if p.get("hp_type") == "ASHP" and p.get("noise") is not None and not re.search(r"lpa|pressure|@\s?\d|at \d|distance", (p.get("noise_ref") or "").lower()) else '')
            + (f'<p style="margin-top:10px"><a class="cta" href="{BASE_URL}/knowledge/smart-tariffs/?id={p.get("id")}#calculator" rel="nofollow">Estimate running costs on smart tariffs &rarr;</a></p>'
               if p.get("hp_type") == "ASHP" and p.get("type") == "Residential" and p.get("scop") is not None and str(p.get("scop_cond") or "").upper() == "W35" else '')
            +
            f'{mfr_link}{notes_html}{render_suppliers(p)}{render_verified(p)}{render_correction(p)}'
            f'<div class="disclaimer">Data is compiled from manufacturer sources and may contain errors or '
            f'gaps. Always confirm specifications with the manufacturer before making decisions.</div>'
            f'{render_reviews(p)}'
            f'{render_compatible_cylinders(p)}{render_product_news(p)}'
            f'{render_alternatives(p, by_type)}'
            f'{rel}'
            f'<h2 class="sec">Compare with other products</h2>'
            f'<p><a class="cta" href="{BASE_URL}/">Open the interactive database &rarr;</a></p>'
            f'<p style="margin-top:10px"><a href="{BASE_URL}/heat-pump-comparison/">Compare heat pumps side by side</a> by type, size and refrigerant'
            + (f' &middot; not sure {esc(cap_str(p) or "this size")} is right? Use the <a href="{BASE_URL}/heat-pump-size-calculator/">heat pump size calculator</a>'
               if p.get("type") == "Residential" else '') + '.</p>'
            f'<p class="trademark-note">The {esc(mfr)} name and logo are trademarks of their respective owner '
            f'and are used here for identification purposes only.</p>')

    title = product_title(display_name, p)
    return page(title, desc, url, body,
                [breadcrumb_jsonld(crumb_items, url), product_ld], og_type="product",
                og_image=get_og_image(mfr))

# ───────────────────── Printable data sheet ─────────────────────
# products/<slug>/data-sheet/ : a one-page A4 sheet (print / save as PDF from the
# browser). Free, no account. Not indexed: it repeats the product page, which is
# its canonical, so it can't compete with it in search.
DS_SECTIONS = [
    ("General", ["Heat pump type", "Application", "Refrigerant", "Mode"]),
    ("Heating performance", ["Heating capacity", "Max heating output (low temp)", "COP (heating)",
                             "SCOP (heating)", "Operating range (air)", "Heating flow temperature"]),
    ("Cooling performance", ["Cooling capacity", "Max cooling output (high temp)", "EER (cooling)",
                             "SEER (cooling)", "Cooling flow temperature"]),
    ("Electrical, acoustic and physical", ["Power input", "Electrical supply", "Sound power level",
                                           "Dimensions (H×W×D)", "Operational Weight"]),
]

def render_datasheet(p):
    mfr = p.get("manufacturer", ""); model = p.get("model", "")
    display_name = f"{mfr} {model}".strip()
    url = f"{BASE_URL}/products/{p['_slug']}/"
    rows = dict(spec_rows(p))
    def strip_links(v):
        v = re.sub(r'\s*<a class="type-link"[^>]*>.*?</a>', "", v or "")
        return re.sub(r"</?a\b[^>]*>", "", v)
    table = ""
    for title, labels in DS_SECTIONS:
        body = "".join(f"<tr><th>{l}</th><td>{strip_links(rows[l])}</td></tr>" for l in labels if l in rows)
        if body:
            table += f'<tr class="sec"><th colspan="2">{title}</th></tr>{body}'
    def kpi(label, val, cond=None):
        if val in (None, ""): return ""
        c = f'<div class="c">{esc(cond)}</div>' if cond else ""
        return f'<div class="ds-kpi"><div class="l">{label}</div><div class="v">{val}</div>{c}</div>'
    kpis = (kpi("Heating capacity", cap_str(p)) +
            kpi("SCOP", num(p["scop"]) if p.get("scop") is not None else None,
                p.get("scop_cond") if p.get("scop_cond") not in (None, "", "not stated") else None) +
            kpi("COP", num(p["cop"]) if p.get("cop") is not None else None, p.get("cop_cond")) +
            kpi("Max flow temp", f"{num(p['flow_temp_max'])}°C" if p.get("flow_temp_max") is not None else None) +
            kpi("Sound power", f"{num(p['noise'])} dB(A)" if p.get("noise") is not None else None) +
            kpi("Refrigerant", esc(p.get("refrigerant")) if p.get("refrigerant") else None))
    photo = get_product_image(p)
    photo_html = (f'<div class="ds-photo"><img src="{photo}" alt="{esc(display_name)}"></div>') if photo else ""
    if p.get("bus_eligible"):
        bus = (f'<p class="yes">&#10003; BUS eligible</p><p>{esc(bus_line(p))}.</p>'
               + (f'<p>PEL certificate: {esc(p["bus_cert"])}</p>' if p.get("bus_cert") else "")
               + '<p>Grant also needs an MCS-certified installer and a qualifying system design.</p>')
    elif p.get("bus_over_cap"):
        bus = f'<p class="no">On the Ofgem PEL, but rated above the {BUS_CAP_LIMIT_KW} kW BUS capacity limit.</p>'
    else:
        bus = '<p class="no">Not found on the Ofgem BUS Product Eligibility List.</p>'
    if p.get("mcs_listed"):
        mcs = '<p class="yes">&#10003; MCS listed</p>' + (f'<p>Certificate: {esc(p["mcs_cert"])}</p>' if p.get("mcs_cert") else "")
    else:
        mcs = '<p class="no">No MCS listing recorded.</p>'
    badges = []
    if p.get("bus_eligible"): badges.append('<span class="bus">&#10003; BUS eligible</span>')
    if p.get("mcs_listed"): badges.append('<span>&#10003; MCS listed</span>')
    for t in (TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type")), p.get("type"), p.get("mode")):
        if t: badges.append(f"<span>{esc(t)}</span>")
    has_cond = any(p.get(k) for k in ("cop_cond", "scop_cond", "eer_cond", "seer_cond"))
    cond_note = ('<p class="ds-note"><b>Test conditions:</b> A = outdoor air &deg;C, W = flow water &deg;C '
                 '(e.g. A7/W35 = 7&deg;C air, 35&deg;C flow). Compare COP and SCOP only at the same conditions.</p>') if has_cond else ""
    code = f'<div class="code">Model code: {esc(p["product_code"])}</div>' if p.get("product_code") else ""
    src = esc(p.get("source") or "Manufacturer data")
    added = esc(nice_date(p.get("date_added")) or "")
    title = f"{display_name} — Data Sheet | {SITE_NAME}"
    desc = f"Free printable data sheet for the {display_name} heat pump: specifications, test conditions, MCS and BUS status."
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="noindex,follow">
<link rel="canonical" href="{url}">
<script src="/units.js?v=1" defer></script>
<link rel="icon" href="/favicon.ico?v=2" sizes="any">
<link rel="icon" type="image/svg+xml" href="/favicon.svg?v=2">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400..700&display=swap">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400..700&display=swap" media="print" onload="this.media='all'">
<noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400..700&display=swap"></noscript>
<link rel="stylesheet" href="/datasheet.css?v=2">
</head>
<body>
<div class="ds-bar"><button type="button" onclick="window.print()">Save as PDF / Print</button><a href="{url}">&larr; Back to product page</a><span>Free data sheet, no subscription</span></div>
<article class="ds">
  <header class="ds-head">
    <div class="ds-brand"><img src="/images/brand/mark.svg" alt="">heatpump<span>database</span></div>
    <div class="ds-kind">Product data sheet<b>heatpumpdatabase.com</b></div>
  </header>
  <div class="ds-title"><img class="logo" src="{get_logo_url(mfr)}" alt="{esc(mfr)} logo"><div><h1>{esc(display_name)}</h1>{code}</div></div>
  <div class="ds-badges">{"".join(badges)}</div>
  <div class="ds-main">
    <div>
      {photo_html}
      <div class="ds-kpis">{kpis}</div>
      <div class="ds-box"><h3>Boiler Upgrade Scheme</h3>{bus}</div>
      <div class="ds-box"><h3>MCS certification</h3>{mcs}</div>
    </div>
    <div>
      <table class="ds-spec">{table}</table>
      {cond_note}
    </div>
  </div>
  <footer class="ds-foot">
    <div>Source: {src}{(' &middot; added ' + added) if added else ''} &middot; Verified by a human &middot; Sheet generated {esc(nice_date(TODAY))}.<br>
    Data is compiled from manufacturer sources and may contain errors. Always confirm with the manufacturer before purchase or design.</div>
    <div style="text-align:right;white-space:nowrap"><b>Full specification and comparisons</b><br>{url.replace('https://', '')}</div>
  </footer>
</article>
</body>
</html>"""

def list_table(products):
    head = ("<tr><th>Model</th><th>Product code</th><th>Type</th><th>Capacity</th><th>COP</th>"
            "<th>SCOP</th><th>Refrigerant</th></tr>")
    groups = {}
    order = []
    for p in products:
        m = p.get("model") or ""
        if m not in groups:
            groups[m] = []
            order.append(m)
        groups[m].append(p)
    rows = ""
    for m in order:
        rows += f'<tr class="grp-row"><td colspan="7">{esc(m)}</td></tr>'
        for p in groups[m]:
            rows += (f'<tr><td><a href="{BASE_URL}/products/{p["_slug"]}/">{esc(p["model"])}</a></td>'
                     f'<td>{esc(p.get("product_code") or "")}</td>'
                     f'<td>{esc(p.get("hp_type") or "")}</td>'
                     f'<td>{esc(cap_str(p) or "")}</td>'
                     f'<td>{esc(num(p["cop"]) if p.get("cop") is not None else "")}</td>'
                     f'<td>{esc(num(p["scop"]) if p.get("scop") is not None else "")}</td>'
                     f'<td>{esc(p.get("refrigerant") or "")}</td></tr>')
    return f'<table class="list">{head}{rows}</table>'

def mfr_label(mfr):
    """'Vaillant' -> 'Vaillant Heat Pumps'; 'ES Heat Pumps' stays as is."""
    return mfr if re.search(r"heat pumps?$", mfr, re.I) else f"{mfr} Heat Pumps"

def mfr_title(mfr):
    lab = mfr_label(mfr)
    for t in (f"{lab}: Models & Specs | {SITE_NAME}", f"{lab} \u2014 Models & Specifications",
              f"{lab} \u2014 Models & Specs", f"{lab} Models & Specs"):
        if len(t) <= 60:
            return t
    return lab

def render_manufacturer(mfr, products):
    mslug = slugify(mfr)
    url = f"{BASE_URL}/manufacturers/{mslug}/"
    n = len(products)
    types = sorted({TYPE_LABEL.get(p.get("hp_type"), p.get("hp_type")) for p in products if p.get("hp_type")})
    _tl = ", ".join(t.split(" (")[0].lower() for t in types)
    _nm = f"{n} model{'s' if n != 1 else ''}"
    _caps = [p.get("cap_max") for p in products if isinstance(p.get("cap_max"), (int, float))]
    _caps_lo = [p.get("cap_min") if isinstance(p.get("cap_min"), (int, float)) else p.get("cap_max")
                for p in products if isinstance(p.get("cap_min"), (int, float)) or isinstance(p.get("cap_max"), (int, float))]
    _span = (f"{num(min(_caps_lo))} to {num(max(_caps)) if max(_caps) < 1000 else f'{max(_caps):,.0f}'} kW" if _caps and _caps_lo and min(_caps_lo) != max(_caps)
             else (f"{num(max(_caps))} kW" if _caps else ""))
    _mranges = [r for r in RANGES if r["mfr"] == mfr]
    _tl_and = (", ".join(_tl.split(", ")[:-1]) + " and " + _tl.split(", ")[-1]) if ", " in _tl else _tl
    # SEO (Nov 2026): answer "does <brand> make heat pumps?" directly in the snippet
    desc = (f"Yes \u2014 {mfr} makes {_nm.replace('model', 'heat pump model')}"
            + (f" from {_span}" if _span else "") + f": {_tl_and}. Compare specs, COP, SCOP and noise for free.")
    if len(desc) > 160:
        desc = (f"{mfr} makes {_nm.replace('model', 'heat pump model')}" + (f" ({_span})" if _span else "")
                + f". Compare {_tl} specs, COP and SCOP for free.")
    if len(desc) > 160:
        desc = (f"{mfr_label(mfr)}: {_nm}. Compare {_tl} specs, COP and SCOP for free.")
    _country = MANUFACTURER_COUNTRY.get(mfr)
    _ans = (f"Yes. {esc(mfr)} makes {n} heat pump model{'s' if n != 1 else ''} listed in the {SITE_NAME}"
            + (f", from {esc(_span)}" if _span else "") + (f": {esc(_tl_and)}" if _tl_and else "") + ".")
    if len(_mranges) == 1:
        _r0 = _mranges[0]
        _ans += (f' {"They" if len(_r0["products"]) == n else str(len(_r0["products"])) + " of them"} '
                 f'{"form" if len(_r0["products"]) == n else "belong to"} the <a href="{range_url(_r0)}">{esc(_r0["name"])}</a> range.')
    elif _mranges:
        _ans += (f" They span {len(_mranges)} model range{'s' if len(_mranges) != 1 else ''}, including "
                 + ", ".join(f'<a href="{range_url(r)}">{esc(r["name"])}</a>' for r in
                             sorted(_mranges, key=lambda r: -len(r["products"]))[:3]) + ".")
    if _country:
        _the = "the " if _country in ("United Kingdom", "United States", "Netherlands", "Czech Republic") else ""
        _ans += f" {esc(mfr)} is based in {_the}{esc(_country)}."
    answer_html = f'<p class="mfr-answer" style="max-width:760px;line-height:1.65;font-size:15px;margin:6px 0 14px">{_ans}</p>'
    ranges_html = ""
    if _mranges:
        ranges_html = (f'<h2 class="sec">{esc(mfr)} model ranges</h2><div class="best-toc">'
                       + "".join(f'<a href="{range_url(r)}">{esc(r["name"])} <span class="n">({len(r["products"])})</span></a>'
                                 for r in _mranges) + "</div>"
                       + f'<h2 class="sec">All {esc(mfr)} models</h2>')
    crumb_items = [("Home", f"{BASE_URL}/"),
                   ("Manufacturers", f"{BASE_URL}/manufacturers/"),
                   (mfr, None)]
    logo = get_logo_url(mfr)
    body = (crumbs(crumb_items) +
            f'<div class="mfr-header"><img class="mfr-logo" src="{logo}" alt="{esc(mfr)} logo" width="64" height="64">'
            f"<h1>{esc(mfr_label(mfr))}</h1></div>"
            f'<p class="sub">{n} model{"s" if n != 1 else ""} in the database</p>' +
            answer_html + ranges_html +
            list_table(sorted(products, key=lambda x: (x.get("model") or "", x.get("cap_max") or 0))) +
            f'<p style="margin-top:20px"><a class="cta" href="{BASE_URL}/">Search the full database &rarr;</a></p>'
            f'<p style="margin-top:12px"><a href="{BASE_URL}/manufacturers/">Compare all heat pump manufacturers &rarr;</a></p>'
            f'<p class="trademark-note">The {esc(mfr)} name and logo are trademarks of their respective owner '
            f'and are used here for identification purposes only.</p>')
    item_ld = {"@context": "https://schema.org", "@type": "ItemList",
               "name": f"{mfr} heat pumps",
               "itemListElement": [
                   {"@type": "ListItem", "position": i + 1,
                    "url": f"{BASE_URL}/products/{p['_slug']}/",
                    "name": f"{mfr} {p['model']}"}
                   for i, p in enumerate(products)]}
    title = mfr_title(mfr)
    return page(title, desc, url, body, [item_ld, breadcrumb_jsonld(crumb_items, url)],
                active="manufacturers", og_image=get_og_image(mfr))

# ISO 3166-1 alpha-2 codes, used to render actual flag images (flagcdn.com) instead of
# Unicode flag emoji — Windows' default emoji font has no flag glyphs, so emoji flags render
# as plain letters/boxes there even though they work fine on macOS/iOS.
COUNTRY_CODE = {
    "United Kingdom": "gb", "Ireland": "ie",
    "Germany": "de", "France": "fr",
    "Italy": "it", "Spain": "es",
    "Netherlands": "nl", "Sweden": "se",
    "Denmark": "dk", "Finland": "fi",
    "Austria": "at", "Liechtenstein": "li",
    "Slovenia": "si", "Czech Republic": "cz",
    "Japan": "jp", "South Korea": "kr",
    "China": "cn", "United States": "us",
}

def flag_img(country, css_class="flag-icon"):
    """Return an <img> tag for a country's flag, or '' if the country/code is unknown."""
    code = COUNTRY_CODE.get(country)
    if not code:
        return ""
    return (f'<img class="{css_class}" src="https://flagcdn.com/{code}.svg" '
            f'width="16" height="12" alt="" loading="lazy">')

MANUFACTURER_COUNTRY = {
    "AS Thermal": "China",
    "AUX": "China",
    "AXEN": "China",
    "Advantix (MAXA)": "Italy",
    "Alpha": "United Kingdom",
    "Amitime": "China",
    "Ares Renewables": "United Kingdom",
    "Bexie": "Spain",
    "Climer": "Spain",
    "ELCO": "Germany",
    "ES Heat Pumps": "Sweden",
    "Exinda": "China",
    "Ferroli": "Italy",
    "GT": "China",
    "Hamworthy": "United Kingdom",
    "Immergas": "Italy",
    "Lamborghini Caloreclima": "Italy",
    "Luckingstar": "China",
    "Megawave": "China",
    "PHNIX": "China",
    "SOLARFOCUS": "Austria",
    "SPRSUN": "China",
    "Shenling": "China",
    "SolaX": "China",
    "SolarEast": "China",
    "TCL": "China",
    "Zealux": "China",
    "Gree": "China",
    "Acond": "Czech Republic",
    "Adlar": "United Kingdom",
    "Aira": "Sweden",
    "Airwell": "France",
    "Alpha Innotec": "Germany",
    "Ariston": "Italy",
    "Atlantic": "France",
    "Baxi": "United Kingdom",
    "Beretta": "Italy",
    "Bosch": "Germany",
    "CIAT": "France",
    "CTC": "Sweden",
    "Carrier": "United States",
    "Clade": "United Kingdom",
    "Clivet": "Italy",
    "Cool Energy": "United Kingdom",
    "Daikin": "Japan",
    "Dimplex": "Ireland",
    "Ebac": "United Kingdom",
    "EcoFlow": "China",
    "Ecoforest": "Spain",
    "Fenagy": "Denmark",
    "Firebird": "Ireland",
    "Fujitsu": "Japan",
    "GEA": "Germany",
    "Global Energy Systems": "United Kingdom",
    "Glow-worm": "United Kingdom",
    "Grant": "Ireland",
    "Haier": "China",
    "Harnitek": "China",
    "Heliotherm": "Austria",
    "Hisa": "United Kingdom",
    "Hisense": "China",
    "Hitachi": "Japan",
    "Hoval": "Liechtenstein",
    "Ideal Heating": "United Kingdom",
    "InstaGen": "United Kingdom",
    "Intergas": "Netherlands",
    "Kensa": "United Kingdom",
    "Keyter": "Spain",
    "Kronoterm": "Slovenia",
    "LG": "South Korea",
    "Lochinvar": "United States",
    "Lailey and Coates": "United Kingdom",
    "M-Tec": "Austria",
    "MasterTherm": "Czech Republic",
    "Midea": "China",
    "Mitsubishi": "Japan",
    "Mitsubishi Electric": "Japan",
    "Mitsubishi Heavy Industries": "Japan",
    "Modutherm": "United Kingdom",
    "Navien": "South Korea",
    "Nibe": "Sweden",
    "Ochsner": "Austria",
    "Octopus Energy": "United Kingdom",
    "Oilon": "Finland",
    "Panasonic": "Japan",
    "Peak": "United Kingdom",
    "Qvantum": "Sweden",
    "Rinnai": "Japan",
    "Dethermina": "Italy",
    "Rank": "Spain",
    "Rhoss": "Italy",
    "Riello": "Italy",
    "Sabroe": "Denmark",
    "Samsung": "South Korea",
    "Sime": "Italy",
    "Solid Energy": "Denmark",
    "Star Renewable Energy": "United Kingdom",
    "Stiebel Eltron": "Germany",
    "Swegon": "Sweden",
    "Thermia": "Sweden",
    "Thermonova": "Denmark",
    "Toshiba": "Japan",
    "Trane": "United States",
    "Trianco": "United Kingdom",
    "Vaillant": "Germany",
    "Viessmann": "Germany",
    "Warmflow": "United Kingdom",
    "Wondrwall": "United Kingdom",
    "York": "United States",
}

MFR_DS_CSS = """<style>
/* Manufacturers page: design-system colours, type and shapes (Nov 2026) */
html body #mfr-grid{grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px}
html body #mfr-grid .card{background:#fff;border:1px solid #CFDDD7;border-radius:6px;padding:16px 18px;box-shadow:none;transition:border-color .15s,box-shadow .15s}
html body #mfr-grid .card:hover{border-color:#109680;box-shadow:0 4px 16px rgba(16,150,128,.08)}
html body #mfr-grid .card .m{color:#15221E;font-weight:650;font-size:16px;line-height:1.25;letter-spacing:-.01em;margin-bottom:6px}
html body #mfr-grid .card .s{color:#5A6A65;font-size:13px;line-height:1.45;margin-top:3px}
html body #mfr-grid .card .m + .s{color:#0B6656;font-weight:600}
html body #mfr-grid .card .logo-thumb{width:40px;height:40px;border-radius:8px;background:#EEF4F1;border:1px solid #CFDDD7}
html body .mfr-filter-bar{border:1px solid #CFDDD7;border-radius:6px;padding:16px 18px}
html body .mfr-filter-col label.filter-label{font-size:13.5px;text-transform:none;letter-spacing:0;color:#15221E;font-weight:650;margin-bottom:6px}
html body .mfr-filter-col select.filt{border:1px solid #CFDDD7;border-radius:6px;font-family:inherit;font-size:13.5px;color:#15221E}
html body .mfr-filter-col select.filt:focus{border-color:#109680}
html body .f-slider-val{font-size:13px;color:#5A6A65;font-weight:500}
html body .range-track{background:#E3EDE8}html body .range-fill{background:#109680}html body .range-thumb{border-color:#109680;box-shadow:none}
html body .mfr-filter-footer{border-top-color:#E3EDE8}
html body #mf-count{font-size:13px;color:#5A6A65}
html body .mf-clear-btn{font-family:inherit;font-size:13px;font-weight:600;color:#15221E;border:1px solid #CFDDD7;border-radius:4px;padding:7px 14px;background:#fff}
html body .mf-clear-btn:hover{border-color:#109680;color:#0B6656}
</style>"""

def render_manufacturers_index(by_mfr):
    url = f"{BASE_URL}/manufacturers/"

    # ── per-manufacturer stats, computed straight from the product data so
    # they never drift out of date on rebuild ──
    all_products = [p for ps in by_mfr.values() for p in ps]
    n_countries = len({MANUFACTURER_COUNTRY[m] for m in by_mfr if m in MANUFACTURER_COUNTRY})

    intro = (
        '<p style="color:#3B4D47;font-size:14.5px;line-height:1.7;margin:0 0 24px;max-width:720px">'
        f'{len(by_mfr)} manufacturers, {len(all_products):,} products across {n_countries} countries. '
        'Each card shows country, product mix and MCS-listed models &mdash; use the filters below to narrow the list. '
        f'To compare every size of one series, browse the <a href="{BASE_URL}/ranges/">{len(RANGES)} model ranges</a>.</p>'
    )
    _hp, _app, _ref, _pills = type_links_html()
    _n_types = len(re.findall(r"<a\b", _pills(_hp + _app) + _pills(_ref)))
    intro += ('<div class="type-browse"><h2 class="sec">Browse by type and refrigerant</h2>'
              f'<details class="hub-more"><summary>Show all {_n_types} heat pump types and refrigerants</summary>'
              f'<div class="best-toc">{_pills(_hp + _app)}</div>'
              f'<div class="best-toc">{_pills(_ref)}</div></details></div>')

    country_set = set()
    card_data = []  # (name, html, country) — built once so we can also derive the filter dropdown options

    def _mfr_card(m):
        ps = by_mfr[m]
        n = len(ps)
        mcs_n = sum(1 for p in ps if p.get("mcs_listed") is True)
        # heating flow (flow/return loop) temperature range — NOT the ambient/environmental
        # operating range — so this reflects what water temperature the units can deliver
        flow_los = [p["flow_temp_min"] for p in ps if p.get("flow_temp_min") is not None]
        flow_his = [p["flow_temp_max"] for p in ps if p.get("flow_temp_max") is not None]
        flow_range = f'{num(min(flow_los))}°C to {num(max(flow_his))}°C' if flow_los and flow_his else None

        cap_los = [p["cap_min"] for p in ps if p.get("cap_min") is not None]
        cap_his = [p["cap_max"] for p in ps if p.get("cap_max") is not None]
        cap_lo = min(cap_los) if cap_los else None
        cap_hi = max(cap_his) if cap_his else None

        def _type_count(prefix):
            return sum(1 for p in ps if str(p.get("hp_type") or "").upper().startswith(prefix))
        type_counts = ((_type_count("ASHP"), "ASHP"), (_type_count("GSHP"), "GSHP"), (_type_count("WSHP"), "WSHP"))
        type_parts = [f'{c} {label}' for c, label in type_counts if c > 0]
        types_attr = ",".join(label for c, label in type_counts if c > 0)

        country = MANUFACTURER_COUNTRY.get(m)
        flag = flag_img(country)
        if country:
            country_set.add(country)

        row_lines = [f'{n} model{"s" if n != 1 else ""}']
        if country:
            row_lines.append(f'{flag} {esc(country)}')
        if mcs_n:
            row_lines.append(f'{mcs_n} MCS-listed')
        if flow_range:
            row_lines.append(f'Flow temp {flow_range}')
        if type_parts:
            row_lines.append(' · '.join(type_parts))

        lines = "".join(f'<div class="s">{row}</div>' for row in row_lines)

        data_attrs = (
            f'data-mcs="{1 if mcs_n else 0}" '
            f'data-types="{esc(types_attr)}" '
            f'data-country="{esc(country or "")}" '
            f'data-cap-lo="{cap_lo if cap_lo is not None else ""}" '
            f'data-cap-hi="{cap_hi if cap_hi is not None else ""}"'
        )

        return (f'<a class="card has-logo" {data_attrs} href="{BASE_URL}/manufacturers/{slugify(m)}/">'
                f'<img class="logo-thumb" src="{get_logo_url(m)}" alt="{esc(m)} logo" loading="lazy" width="40" height="40">'
                f'<span><div class="m">{esc(m)}</div>{lines}</span></a>')

    cards = "".join(_mfr_card(m) for m in sorted(by_mfr, key=str.lower))

    country_options = "".join(
        f'<option value="{esc(c)}">{esc(c)}</option>'
        for c in sorted(country_set)
    )

    filter_bar = f'''
<style>{MFR_FILTER_CSS}</style>
<div class="mfr-filter-bar">
  <div class="mfr-filter-grid">
    <div class="mfr-filter-col">
      <label class="filter-label" for="mf-type">Heat pump type</label>
      <select class="filt" id="mf-type" onchange="mfApplyFilters()">
        <option value="">Any type</option>
        <option value="ASHP">Air source (ASHP)</option>
        <option value="GSHP">Ground source (GSHP)</option>
        <option value="WSHP">Water source (WSHP)</option>
      </select>
    </div>
    <div class="mfr-filter-col">
      <label class="filter-label" for="mf-mcs">MCS certification</label>
      <select class="filt" id="mf-mcs" onchange="mfApplyFilters()">
        <option value="">Any</option>
        <option value="mcs">Has MCS-listed products</option>
      </select>
    </div>
    <div class="mfr-filter-col">
      <label class="filter-label" for="mf-country">Country</label>
      <select class="filt" id="mf-country" onchange="mfApplyFilters()">
        <option value="">Any country</option>
        {country_options}
      </select>
    </div>
    <div class="mfr-filter-col">
      <label class="filter-label">Heating capacity <span class="f-slider-val" id="mf-sv-cap">Any</span></label>
      <div class="range-wrap" id="mf-sl-cap"></div>
    </div>
  </div>
  <div class="mfr-filter-footer">
    <span id="mf-count"></span>
    <button type="button" class="mf-clear-btn" onclick="mfClearFilters()">Clear filters</button>
  </div>
</div>
<p class="mfr-empty" id="mfr-empty">No manufacturers match those filters.</p>
'''

    crumb_items = [("Home", f"{BASE_URL}/"), ("Manufacturers", None)]
    yr = TODAY[:4]
    murl = lambda m: f"{BASE_URL}/manufacturers/{slugify(m)}/"
    def _count(pred):
        c = {}
        for m, ps in by_mfr.items():
            k = sum(1 for p in ps if pred(p))
            if k: c[m] = k
        return sorted(c.items(), key=lambda x: (-x[1], x[0]))
    def _pills_for(rows, limit=16):
        return "".join(f'<a href="{murl(m)}">{esc(m)}<span class="n">{k}</span></a>' for m, k in rows[:limit])
    def _names(rows, k=5):
        n = [f'<a href="{murl(m)}">{esc(m)}</a>' for m, _ in rows[:k]]
        return ", ".join(n[:-1]) + " and " + n[-1] if len(n) > 1 else "".join(n)

    by_size = sorted(((m, len(ps)) for m, ps in by_mfr.items()), key=lambda x: (-x[1], x[0]))
    uk = sorted(((m, len(by_mfr[m])) for m in by_mfr if MANUFACTURER_COUNTRY.get(m) == "United Kingdom"),
                key=lambda x: (-x[1], x[0]))
    com = _count(lambda p: p.get("type") == "Commercial")
    wshp = _count(lambda p: str(p.get("hp_type") or "").upper().startswith("WSHP"))
    gshp = _count(lambda p: str(p.get("hp_type") or "").upper().startswith("GSHP"))
    ashp = _count(lambda p: str(p.get("hp_type") or "").upper().startswith("ASHP"))
    bus = _count(lambda p: p.get("bus_eligible"))
    countries = {}
    for m in by_mfr:
        c = MANUFACTURER_COUNTRY.get(m)
        if c: countries[c] = countries.get(c, 0) + 1
    top_c = sorted(countries.items(), key=lambda x: (-x[1], x[0]))[:4]
    _cname = lambda c, k: ("the " if c in ("United Kingdom", "United States", "Netherlands") else "") + f"{esc(c)} ({k})"
    own_url = f"{BASE_URL}/news/who-owns-your-heat-pump-brand-parent-companies/"

    # 'At a glance' block removed (Nov 2026); keep the parent-company link only
    summary = f'<p class="sub" style="margin:4px 0 0">Many brands share a parent company &mdash; see <a href="{own_url}">who owns your heat pump brand</a>.</p>'

    def _cat(h, text, rows, type_slug=None, type_label=None):
        more = (f' <a href="{BASE_URL}/types/{type_slug}/">Browse all {type_label} &rarr;</a>' if type_slug else "")
        shown = min(len(rows), 16)
        label = (f"Show top {shown} of {len(rows)} brands" if len(rows) > shown
                 else f"Show all {len(rows)} brand" + ("s" if len(rows) != 1 else ""))
        return (f'<section class="mfr-cat"><h2 class="sec">{h}</h2><p>{text}{more}</p>'
                f'<details class="hub-more"><summary>{label}</summary>'
                f'<div class="best-toc">{_pills_for(rows)}</div></details></section>')
    n_com = sum(k for _, k in com); n_w = sum(k for _, k in wshp); n_g = sum(k for _, k in gshp)
    n_a = sum(k for _, k in ashp); n_b = sum(k for _, k in bus)
    cats = (
        '<h2 class="sec" style="margin-top:34px">Heat pump manufacturers by category</h2>'
        + _cat("Commercial and industrial heat pump manufacturers",
               f"{len(com)} manufacturers list {n_com:,} commercial heat pumps, from large air source units to industrial water-to-water and high-temperature plant. "
               f"The biggest commercial ranges in the database come from {_names(com)}.",
               com, "commercial-heat-pumps", "commercial heat pumps")
        + _cat("Air source heat pump manufacturers",
               f"{len(ashp)} manufacturers make air source heat pumps ({n_a:,} models), the most common type for homes. "
               f"The largest ranges are from {_names(ashp)}.",
               ashp, "air-source-heat-pumps", "air source heat pumps")
        + _cat("Ground source heat pump manufacturers",
               f"{len(gshp)} manufacturers list {n_g:,} ground source (brine-to-water) heat pumps. "
               f"Specialists with the widest ground source ranges include {_names(gshp)}.",
               gshp, "ground-source-heat-pumps", "ground source heat pumps")
        + _cat("Water source heat pump manufacturers",
               f"{len(wshp)} manufacturers list {n_w:,} water source and water-to-water heat pumps, used with rivers, lakes, boreholes and heat networks. "
               f"The largest water source ranges are from {_names(wshp)}.",
               wshp, "water-source-heat-pumps", "water source heat pumps")
        + (_cat("UK heat pump manufacturers",
               f"{len(uk)} manufacturers in the database are based in the UK: {_names(uk, len(uk))}.", uk) if uk else "")
        + _cat("Manufacturers with Boiler Upgrade Scheme (BUS) eligible models",
               f"{len(bus)} manufacturers have models on Ofgem’s BUS Product Eligibility List ({n_b:,} products in total), "
               f"led by {_names(bus)}. Installation must still be by an MCS-certified installer to claim the grant.",
               bus))

    faqs = [
        ("Who are the largest heat pump manufacturers?",
         f"By number of models in the {SITE_NAME}, the largest manufacturers are {_names(by_size)}. "
         f"This counts published models, not sales &mdash; several big brands also share parent companies "
         f'(see <a href="{own_url}">who owns your heat pump brand</a>).'),
    ]
    if uk:
        faqs.append(("Which heat pump manufacturers are based in the UK?",
                     f"{len(uk)} manufacturers in the database are UK-based, including {_names(uk, 6)}."))
    faqs += [
        ("Who makes commercial and industrial heat pumps?",
         f"{len(com)} manufacturers list commercial heat pumps here; the largest ranges are from {_names(com)}."),
        ("Who makes water source heat pumps?",
         f"{len(wshp)} manufacturers list water source heat pumps, led by {_names(wshp)}."),
        ("Which manufacturers make ground source heat pumps?",
         f"{len(gshp)} manufacturers list ground source heat pumps, including {_names(gshp)}."),
        ("Which heat pump brands are eligible for the Boiler Upgrade Scheme?",
         f"{len(bus)} manufacturers have at least one model on Ofgem’s BUS Product Eligibility List, including {_names(bus)}. "
         f"Each product page shows whether that model is listed."),
    ]
    faq_html, faq_ld = _faq_block(faqs)

    list_ld = {"@context": "https://schema.org", "@type": "ItemList",
               "name": "Heat pump manufacturers", "numberOfItems": len(by_mfr),
               "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": m, "url": murl(m)}
                                   for i, m in enumerate(sorted(by_mfr))]}

    body = (HUB_CSS + MFR_DS_CSS + crumbs(crumb_items) +
            f"<h1>Heat Pump Manufacturers List ({yr})</h1>"
            f'<p class="sub">{len(by_mfr)} brands · {len(all_products):,} models · updated {_nice_date(TODAY)}</p>'
            + summary +
            f'{intro}'
            f'{filter_bar}'
            f'<div class="grid" id="mfr-grid">{cards}</div>'
            + cats + faq_html +
            f'<script>{MFR_FILTER_JS}</script>')
    return page(f"Heat Pump Manufacturers List: {len(by_mfr)} Brands & Companies",
                f"List of {len(by_mfr)} heat pump manufacturers and companies: UK brands, commercial and industrial makers, "
                f"ground and water source specialists — {len(all_products):,} models compared.", url, body,
                [list_ld, faq_ld, breadcrumb_jsonld(crumb_items, url)], active="manufacturers", og_image=get_og_image(), wide=True)

def type_table(products):
    """Type-page table (Nov 2026). Products that belong to a model range are
    collapsed into one row linking to the range page (which lists every size),
    so big type pages (e.g. air source: 3,400+ links, ~840 KB) stay light and
    pass link value to the range pages. Products not in a range keep their own row."""
    head = ("<tr><th>Model</th><th>Sizes</th><th>Type</th><th>Capacity</th><th>COP</th>"
            "<th>SCOP</th><th>Refrigerant</th></tr>")
    seen, rows = set(), ""
    for p in products:
        r = RANGE_BY_PID.get(p.get("id"))
        members = [x for x in products if r is not None and RANGE_BY_PID.get(x.get("id")) is r]
        if r is not None and len(members) >= 2:
            if r["slug"] in seen:
                continue
            seen.add(r["slug"])
            caps = _rng([x.get("cap_max") for x in members], " kW")
            cops = _rng([x.get("cop") for x in members])
            scops = _rng([x.get("scop") for x in members])
            refs = ", ".join(sorted({str(x.get("refrigerant")) for x in members if x.get("refrigerant")}))
            types = ", ".join(sorted({str(x.get("hp_type")) for x in members if x.get("hp_type")}))
            rows += (f'<tr><td><a href="{range_url(r)}">{esc(r["name"])} range</a></td>'
                     f'<td>{len(members)}</td><td>{esc(types)}</td><td>{esc(caps or "")}</td>'
                     f'<td>{esc(cops or "")}</td><td>{esc(scops or "")}</td><td>{esc(refs)}</td></tr>')
        else:
            rows += (f'<tr><td><a href="{BASE_URL}/products/{p["_slug"]}/">{esc(p.get("model") or "")}</a></td>'
                     f'<td>1</td><td>{esc(p.get("hp_type") or "")}</td>'
                     f'<td>{esc(cap_str(p) or "")}</td>'
                     f'<td>{esc(num(p["cop"]) if p.get("cop") is not None else "")}</td>'
                     f'<td>{esc(num(p["scop"]) if p.get("scop") is not None else "")}</td>'
                     f'<td>{esc(p.get("refrigerant") or "")}</td></tr>')
    return f'<div style="overflow-x:auto"><table class="list">{head}{rows}</table></div>'

def render_type(slug, heading, desc, products):
    url = f"{BASE_URL}/types/{slug}/"
    # group by manufacturer for readability
    by_m = {}
    for p in products:
        by_m.setdefault(p.get("manufacturer", ""), []).append(p)
    sections = ""
    for m in sorted(by_m):
        sections += (f'<h2 class="sec">{esc(m)}</h2>' +
                     type_table(sorted(by_m[m], key=lambda x: x.get("cap_max") or 0)))
    crumb_items = [("Home", f"{BASE_URL}/"), (heading, None)]
    body = (crumbs([("Home", f"{BASE_URL}/"), (heading, None)]) +
            f"<h1>{esc(heading)}</h1>"
            f'<p class="sub">{len(products)} products &middot; {len(by_m)} manufacturers</p>'
            f'{sections}'
            f'<p style="margin-top:20px"><a class="cta" href="{BASE_URL}/">Open the interactive database &rarr;</a></p>')
    return page(f"{heading} | {SITE_NAME}", desc, url, body, [breadcrumb_jsonld(crumb_items, url)],
                og_image=get_og_image())


# ───────────────────────── Best-of ranking pages ─────────────────────────
def _cond_is(p, field, prefix):
    return str(p.get(field) or "").replace(" ", "").upper().startswith(prefix)

def _dedupe_variants(ranked, metric):
    """Collapse near-identical variants (same manufacturer, same model family,
    same metric value) so one product family doesn't fill the table."""
    out, seen = [], set()
    for p in ranked:
        fam = " ".join((p.get("model") or "").split()[:2])
        key = (p.get("manufacturer"), fam, p.get(metric))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out

BEST_PAGES = [
    {"slug": "best-air-source-heat-pumps-by-scop",
     "title": "Best Air Source Heat Pumps by SCOP",
     "h1": "Best Air Source Heat Pumps by SCOP",
     "desc": "The most efficient air source heat pumps ranked by SCOP at 35\u00b0C flow. Top {n} of {pool} ASHPs compared on seasonal efficiency.",
     "intro": "Ranked by SCOP (seasonal coefficient of performance) at a 35\u00b0C flow temperature \u2014 the fairest single measure of real-world heating efficiency. Only products with a published SCOP at W35 are included.",
     "filter": lambda p: p.get("hp_type") == "ASHP" and p.get("scop") and "35" in str(p.get("scop_cond") or ""),
     "sort": lambda p: -(p.get("scop") or 0), "metric": "scop", "metric_label": "SCOP (W35)"},

    {"slug": "quietest-air-source-heat-pumps",
     "title": "Quietest Air Source Heat Pumps",
     "h1": "Quietest Air Source Heat Pumps",
     "desc": "The quietest air source heat pumps ranked by sound power level. Top {n} of {pool} ASHPs under 25 kW compared.",
     "intro": "Ranked by published sound power level (dB(A)) \u2014 lowest first. Limited to units up to 25 kW with a declared sound power figure, the measure used for UK permitted-development noise assessments (MCS 020).",
     "filter": lambda p: p.get("hp_type") == "ASHP" and p.get("noise") and (p.get("cap_max") or 99) <= 25
                and "power" in str(p.get("noise_ref") or "").lower(),
     "sort": lambda p: (p.get("noise") or 999), "metric": "noise", "metric_label": "Sound power dB(A)"},

    {"slug": "best-r290-heat-pumps",
     "title": "Best R290 (Propane) Heat Pumps",
     "h1": "Best R290 (Propane) Heat Pumps by SCOP",
     "desc": "The best heat pumps using natural refrigerant R290, ranked by SCOP. Top {n} of {pool} R290 models compared.",
     "intro": "R290 (propane) is a natural refrigerant with a GWP of just 3, and typically enables higher flow temperatures. These are the most efficient R290 heat pumps in the database, ranked by SCOP.",
     "filter": lambda p: p.get("refrigerant") == "R290" and p.get("scop"),
     "sort": lambda p: -(p.get("scop") or 0), "metric": "scop", "metric_label": "SCOP"},

    {"slug": "best-small-heat-pumps-3-6kw",
     "title": "Best Small Heat Pumps (3\u20136 kW)",
     "h1": "Best Small Heat Pumps (3\u20136 kW) by SCOP",
     "desc": "The best small air source heat pumps (3\u20136 kW) for flats and small homes, ranked by SCOP. Top {n} of {pool} compared.",
     "intro": "Small-capacity heat pumps (3\u20136 kW) suit well-insulated flats and smaller homes. Ranked by SCOP \u2014 seasonal efficiency at 35\u00b0C flow.",
     "filter": lambda p: p.get("hp_type") == "ASHP" and p.get("scop") and p.get("cap_max") and 3 <= p["cap_max"] <= 6.5,
     "sort": lambda p: -(p.get("scop") or 0), "metric": "scop", "metric_label": "SCOP"},

    {"slug": "best-medium-heat-pumps-7-12kw",
     "title": "Best Medium Heat Pumps (7\u201312 kW)",
     "h1": "Best Medium Heat Pumps (7\u201312 kW) by SCOP",
     "desc": "The best 7\u201312 kW air source heat pumps for typical UK homes, ranked by SCOP. Top {n} of {pool} compared.",
     "intro": "The 7\u201312 kW band covers most three- and four-bedroom UK homes. Ranked by SCOP \u2014 seasonal efficiency at 35\u00b0C flow.",
     "filter": lambda p: p.get("hp_type") == "ASHP" and p.get("scop") and p.get("cap_max") and 6.5 < p["cap_max"] <= 12,
     "sort": lambda p: -(p.get("scop") or 0), "metric": "scop", "metric_label": "SCOP"},

    {"slug": "best-large-heat-pumps-13-25kw",
     "title": "Best Large Heat Pumps (13\u201325 kW)",
     "h1": "Best Large Heat Pumps (13\u201325 kW) by SCOP",
     "desc": "The best 13\u201325 kW heat pumps for large homes and small commercial buildings, ranked by SCOP. Top {n} of {pool} compared.",
     "intro": "Large-capacity units (13\u201325 kW) suit big or older homes and light commercial use. Ranked by SCOP \u2014 seasonal efficiency at 35\u00b0C flow.",
     "filter": lambda p: p.get("hp_type") == "ASHP" and p.get("scop") and p.get("cap_max") and 12 < p["cap_max"] <= 25,
     "sort": lambda p: -(p.get("scop") or 0), "metric": "scop", "metric_label": "SCOP"},

    {"slug": "best-ground-source-heat-pumps",
     "title": "Best Ground Source Heat Pumps",
     "h1": "Best Ground Source Heat Pumps by SCOP",
     "desc": "The most efficient ground source heat pumps up to 25 kW, ranked by SCOP at 35\u00b0C flow. Top {n} of {pool} GSHPs compared on published data.",
     "intro": "Ground source (brine-to-water) heat pumps up to 25 kW \u2014 the domestic and light-commercial range \u2014 ranked by SCOP at a 35\u00b0C flow temperature. Only products with a published SCOP at W35 are included, so every unit is compared on the same basis.",
     "filter": lambda p: str(p.get("hp_type") or "").startswith("GSHP") and p.get("scop") and "35" in str(p.get("scop_cond") or "")
                and (p.get("cap_max") or 999) <= 25,
     "sort": lambda p: -(p.get("scop") or 0), "metric": "scop", "metric_label": "SCOP (W35)"},

    {"slug": "best-water-source-heat-pumps",
     "title": "Best Water Source Heat Pumps",
     "h1": "Best Water Source Heat Pumps by SCOP",
     "desc": "The most efficient water source heat pumps up to 100 kW, ranked by SCOP at 35\u00b0C flow. Top {n} of {pool} WSHPs compared on published data.",
     "intro": "Water-to-water heat pumps up to 100 kW \u2014 domestic through to light commercial \u2014 ranked by SCOP at a 35\u00b0C flow temperature. Large chiller-based plant is excluded so like is compared with like. Only products with a published SCOP at W35 are included.",
     "filter": lambda p: str(p.get("hp_type") or "").startswith("WSHP") and p.get("scop") and "35" in str(p.get("scop_cond") or "")
                and (p.get("cap_max") or 9999) <= 100,
     "sort": lambda p: -(p.get("scop") or 0), "metric": "scop", "metric_label": "SCOP (W35)"},

    {"slug": "best-air-source-heat-pumps-by-cop",
     "title": "Best Air Source Heat Pumps by COP",
     "h1": "Best Air Source Heat Pumps by COP (A7/W35)",
     "desc": "Air source heat pumps ranked by COP at the standard A7/W35 test point (7\u00b0C outdoor, 35\u00b0C flow). Top {n} of {pool} ASHPs compared.",
     "intro": "Ranked by COP at the standard EN 14511 rating point A7/W35 (7\u00b0C outdoor air, 35\u00b0C leaving water). COP is a single-point snapshot, so read it alongside SCOP \u2014 but it is the most widely published efficiency figure. Only products with a COP quoted at A7/W35 are included.",
     "filter": lambda p: str(p.get("hp_type") or "").startswith("ASHP") and p.get("cop")
                and str(p.get("cop_cond") or "").replace(" ", "").upper() == "A7/W35",
     "sort": lambda p: -(p.get("cop") or 0), "metric": "cop", "metric_label": "COP (A7/W35)"},

]


# ───────── Hub-page helpers (FAQ blocks, readable dates) - added v301 ─────────
def _nice_date(iso):
    try:
        d = datetime.date.fromisoformat(iso)
        return f"{d.day} {d.strftime('%B %Y')}"
    except Exception:
        return iso

def _faq_block(qas, heading="Frequently asked questions"):
    """Render visible FAQ HTML plus a matching FAQPage JSON-LD object.
    qas: list of (question, answer_html). The JSON-LD answer is the same
    text with tags stripped, so the markup always matches what's on the page."""
    items = "".join(
        f'<div class="hub-faq-item"><h3>{esc(q)}</h3><p>{a}</p></div>' for q, a in qas)
    html_out = (f'<section class="hub-faq"><h2 class="sec">{esc(heading)}</h2>{items}</section>')
    ld = {"@context": "https://schema.org", "@type": "FAQPage",
          "mainEntity": [{"@type": "Question", "name": q,
                          "acceptedAnswer": {"@type": "Answer",
                                             "text": re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", a))).strip()}}
                         for q, a in qas]}
    return html_out, ld

HUB_CSS = ("<style>.hub-faq-item{margin:0 0 18px}.hub-faq-item h3{font-size:16px;margin:0 0 6px}"
           ".hub-faq-item p{margin:0;line-height:1.65;max-width:760px}"
           ".hub-howto ul{margin:8px 0 0;padding-left:20px;line-height:1.7;max-width:760px}"
           ".mfr-cat{margin:26px 0}.mfr-cat p{max-width:760px;line-height:1.65}"
           ".mfr-cat .best-toc a .n{opacity:.65;font-weight:400;margin-left:4px}"
           ".hub-more{margin:6px 0 4px}.hub-more>summary{cursor:pointer;display:inline-flex;align-items:center;gap:6px;"
           "list-style:none;font-size:14px;font-weight:600;color:#0B6656;padding:6px 12px;border:1px solid #BFE3D2;"
           "border-radius:999px;background:#fff}"
           ".hub-more>summary::-webkit-details-marker{display:none}"
           ".hub-more>summary::after{content:'\\25BE';font-size:12px;transition:transform .15s}"
           ".hub-more[open]>summary::after{transform:rotate(180deg)}"
           ".hub-more>summary:hover,.hub-more>summary:focus-visible{background:#E4F6EC;outline:none}"
           ".hub-more[open]>.best-toc{margin-top:10px}</style>")

def _pname(p):
    return f"{p.get('manufacturer','')} {p.get('model','')}".strip()

def _plink(p):
    return f'<a href="{BASE_URL}/products/{p["_slug"]}/">{esc(_pname(p))}</a>'

BEST_HUB_N = 3   # rows shown per ranking on the /best/ hub; the full list lives on /best/<slug>/

BEST_TOP_N = 10

COMPOSITE_SCORING_EXPLANATION = (
    "Each qualifying air source heat pump is scored 0\u201310 on three measures - SCOP at "
    "35\u00b0C flow, published sound power level, and price per kW of peak heating capacity - "
    "scaled between the best and worst product in the qualifying pool, with lower noise and "
    "lower price per kW scoring higher. The three 0\u201310 scores are added for a total out of "
    "30. Unlike the single-metric rankings elsewhere on this site, a blended score like this can "
    "place a product highly even if it doesn\u2019t lead on any one measure, and a product with "
    "the single highest SCOP can be overtaken by one that\u2019s merely good across all three. "
    "Limited to residential-sized (under 20kW) air source heat pumps with a published SCOP at "
    "W35, sound power level and price all available.")

def _composite_ashp_ranking(products):
    """'Best Overall' ASHP ranking: SCOP (W35), noise and price-per-kW each
    normalised to a 0-10 score across the qualifying pool, then summed for an
    overall score out of 30. Returns (top_10_ranked, qualifying_pool_size)."""
    pool = [p for p in products
            if p.get("hp_type") == "ASHP"
            and (p.get("cap_max") or 0) > 0 and p.get("cap_max") < 20
            and p.get("scop") and _cond_is(p, "scop_cond", "W35")
            and p.get("noise") is not None
            and p.get("gbp_per_kw") is not None]
    if not pool:
        return [], 0

    scops = [p["scop"] for p in pool]
    noises = [p["noise"] for p in pool]
    gbps = [p["gbp_per_kw"] for p in pool]
    smin, smax = min(scops), max(scops)
    nmin, nmax = min(noises), max(noises)
    gmin, gmax = min(gbps), max(gbps)

    def norm(v, vmin, vmax, invert=False):
        if vmax == vmin:
            return 10.0
        frac = (v - vmin) / (vmax - vmin)
        if invert: frac = 1 - frac
        return round(frac * 10, 2)

    scored = []
    for p in pool:
        q = dict(p)
        q["_scop_score"] = norm(p["scop"], smin, smax)
        q["_noise_score"] = norm(p["noise"], nmin, nmax, invert=True)
        q["_gbp_score"] = norm(p["gbp_per_kw"], gmin, gmax, invert=True)
        q["_total"] = round(q["_scop_score"] + q["_noise_score"] + q["_gbp_score"], 2)
        scored.append(q)
    scored.sort(key=lambda p: -p["_total"])

    # dedupe exact same manufacturer+model (keep the best-scoring listing per model)
    out, seen = [], set()
    for p in scored:
        key = (p.get("manufacturer"), p.get("model"))
        if key in seen:
            continue
        seen.add(key)
        out.append(p)

    return out[:10], len(pool)

def _render_composite_section(ranked, pool_size):
    n = len(ranked)
    rows = ""
    for i, p in enumerate(ranked, 1):
        rank_cls = f' class="rank-{i}"' if i <= 3 else ""
        logo = get_logo_url(p.get("manufacturer", ""))
        rows += (f'<tr{rank_cls}><td class="rank"><span class="rank-badge">{i}</span></td>'
                 f'<td><span class="best-model"><img src="{logo}" alt="" loading="lazy" width="26" height="26">'
                 f'<a href="{BASE_URL}/products/{p["_slug"]}/">{esc(p.get("manufacturer",""))} {esc(p.get("model",""))}</a></span></td>'
                 f'<td>{esc(cap_str(p) or "")}</td>'
                 f'<td>{num(p["scop"])}<span class="composite-sub"> ({p["_scop_score"]:.1f}/10)</span></td>'
                 f'<td>{num(p["noise"])} dB(A)<span class="composite-sub"> ({p["_noise_score"]:.1f}/10)</span></td>'
                 f'<td>\u00a3{num(p["gbp_per_kw"])}<span class="composite-sub"> ({p["_gbp_score"]:.1f}/10)</span></td>'
                 f'<td class="metric-cell"><span class="metric-val">{p["_total"]:.1f}</span>'
                 f'<span class="metric-bar"><i style="width:{round(p["_total"]/30*100)}%"></i></span></td>'
                 f'</tr>')

    w = ranked[0]
    winner_html = (
        f'<div class="best-winner">'
        f'<img src="{get_logo_url(w.get("manufacturer",""))}" alt="{esc(w.get("manufacturer",""))} logo" width="56" height="56">'
        f'<div><div class="bw-crown">#1 \u00b7 Best Overall Air Source Heat Pump</div>'
        f'<div class="bw-name"><a href="{BASE_URL}/products/{w["_slug"]}/">{esc(w.get("manufacturer",""))} {esc(w.get("model",""))}</a></div></div>'
        f'<div class="bw-val"><div class="bw-num">{w["_total"]:.1f}</div><div class="bw-lab">Score / 30</div></div>'
        f'</div>')

    explanation_html = ""
    info_tip = (
        '<style>'
        '.info-tip{position:relative;display:inline-flex;vertical-align:middle;margin-left:8px}'
        '.info-tip>button{width:22px;height:22px;border-radius:50%;border:1.5px solid #0B6656;background:#fff;color:#0B6656;'
        'font:700 13px/1 Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;font-style:italic;cursor:pointer;padding:0;display:inline-flex;align-items:center;justify-content:center}'
        '.info-tip>button:hover,.info-tip>button:focus-visible,.info-tip.open>button{background:#0B6656;color:#fff;outline:none}'
        '.info-tip .tip-pop{display:none;position:absolute;z-index:50;top:30px;left:-12px;width:min(440px,86vw);background:#fff;'
        'border:1px solid #BFE3D2;border-left:4px solid #0B6656;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.14);'
        'padding:12px 14px;font-size:14px;line-height:1.6;font-weight:400;color:#1d2b27;text-align:left}'
        '.info-tip .tip-pop strong{display:block;color:#0B6656;margin-bottom:4px}'
        '.info-tip:hover .tip-pop,.info-tip:focus-within .tip-pop,.info-tip.open .tip-pop{display:block}'
        'h2.sec.has-tip{position:relative}@media(max-width:600px){.info-tip{position:static}.info-tip .tip-pop{left:0;right:0;width:auto;top:calc(100% + 6px)}}'
        '</style>'
        '<span class="info-tip"><button type="button" aria-label="How the Best Overall score works" aria-expanded="false" '
        'onclick="var t=this.parentNode;var o=t.classList.toggle(\'open\');this.setAttribute(\'aria-expanded\',o)">i</button>'
        '<span class="tip-pop" role="tooltip"><strong>Scoring</strong>' + COMPOSITE_SCORING_EXPLANATION + '</span></span>')

    table_html = (f'<div class="best-scroll"><table class="list best-table">'
                  f'<tr><th>#</th><th>Model</th><th>Capacity</th><th>SCOP (W35)</th><th>Noise</th>'
                  f'<th>\u00a3/kW</th><th>Score</th></tr>{rows}</table></div>')

    return (f'<section id="best-overall-ashp" class="best-section">'
            f'<h2 class="sec has-tip">Best Overall Air Source Heat Pumps{info_tip}</h2>'
            f'<p class="sub">Top {n} of {pool_size} qualifying ASHPs \u00b7 updated {TODAY}</p>'
            + explanation_html +
            f'<p>A single blended ranking across efficiency, noise and price, rather than one metric at a time '
            f'like the rankings below.</p>'
            + winner_html + table_html +
            f'</section>')

def _best_table_and_winner(cfg, ranked):
    """Build the ranking <table> and the #1 winner-card HTML for one
    BEST_PAGES config's already-filtered/sorted product list, used by
    render_best_single_page() to render each stacked section."""
    show_cond = cfg.get("show_cond")
    show_flow = cfg.get("show_flow")
    show_type = cfg.get("show_type")
    show_price = cfg.get("show_price")
    metric = cfg["metric"]

    head_cells = "<th>#</th><th>Model</th>"
    if show_type: head_cells += "<th>Type</th>"
    head_cells += "<th>Capacity</th><th>" + cfg["metric_label"] + "</th>"
    if show_price: head_cells += "<th>Price (RRP)</th>"
    if show_cond: head_cells += "<th>Test condition</th>"
    if show_flow: head_cells += "<th>Max flow</th>"
    head_cells += "<th>Refrigerant</th>"
    if metric != "noise": head_cells += "<th>Noise</th>"

    # relative bar widths: for noise lower is better, invert scale
    vals = [p.get(metric) for p in ranked if isinstance(p.get(metric), (int, float))]
    vmin, vmax = (min(vals), max(vals)) if vals else (0, 1)
    def bar_pct(v):
        if not isinstance(v, (int, float)) or vmax == vmin:
            return 100
        if metric in ("noise", "gbp_per_kw"):  # lower is better for both
            return round(30 + 70 * (vmax - v) / (vmax - vmin))
        return round(30 + 70 * (v - vmin) / (vmax - vmin))

    rows = ""
    for i, p in enumerate(ranked, 1):
        mv = p.get(metric)
        mv_s = num(mv) if isinstance(mv, (int, float)) else esc(str(mv or ""))
        if metric == "gbp_per_kw" and isinstance(mv, (int, float)):
            mv_s = f"£{mv_s}"
        noise_s = f"{num(p['noise'])} dB(A)" if p.get("noise") is not None else ""
        price_s = ""
        if show_price:
            pmin, pmax = p.get("price_min"), p.get("price_max")
            if pmin is not None and pmax is not None and pmin != pmax:
                price_s = f"£{num(pmin)}–£{num(pmax)}"
            elif pmin is not None:
                price_s = f"£{num(pmin)}"
            elif pmax is not None:
                price_s = f"£{num(pmax)}"
        rank_cls = f" class=\"rank-{i}\"" if i <= 3 else ""
        logo = get_logo_url(p.get("manufacturer", ""))
        row = (f'<tr{rank_cls}><td class="rank"><span class="rank-badge">{i}</span></td>'
               f'<td><span class="best-model"><img src="{logo}" alt="" loading="lazy" width="26" height="26">'
               f'<a href="{BASE_URL}/products/{p["_slug"]}/">{esc(p.get("manufacturer",""))} {esc(p.get("model",""))}</a></span></td>')
        if show_type:
            row += f'<td>{esc(p.get("hp_type") or "")}</td>'
        row += (f'<td>{esc(cap_str(p) or "")}</td>'
                f'<td class="metric-cell"><span class="metric-val">{mv_s}</span>'
                f'<span class="metric-bar"><i style="width:{bar_pct(mv)}%"></i></span></td>')
        if show_price:
            row += f'<td>{esc(price_s)}</td>'
        if show_cond:
            cond_field = "cop_cond" if metric == "cop" else "scop_cond"
            row += f'<td>{esc(str(p.get(cond_field) or ""))}</td>'
        if show_flow:
            row += f'<td>{num(p["flow_temp_max"])}\u00b0C</td>' if p.get("flow_temp_max") else "<td></td>"
        row += f'<td>{esc(p.get("refrigerant") or "")}</td>'
        if metric != "noise":
            row += f'<td>{noise_s}</td>'
        row += '</tr>'
        rows += row

    w = ranked[0]
    wv = w.get(metric)
    wv_s = num(wv) if isinstance(wv, (int, float)) else esc(str(wv or ""))
    winner_html = (
        f'<div class="best-winner">'
        f'<img src="{get_logo_url(w.get("manufacturer",""))}" alt="{esc(w.get("manufacturer",""))} logo" width="56" height="56">'
        f'<div><div class="bw-crown">#1 \u00b7 {cfg["title"]}</div>'
        f'<div class="bw-name"><a href="{BASE_URL}/products/{w["_slug"]}/">{esc(w.get("manufacturer",""))} {esc(w.get("model",""))}</a></div></div>'
        f'<div class="bw-val"><div class="bw-num">{wv_s}</div><div class="bw-lab">{cfg["metric_label"]}</div></div>'
        f'</div>')

    table_html = f'<div class="best-scroll"><table class="list best-table">{"<tr>" + head_cells + "</tr>"}{rows}</table></div>'
    return winner_html, table_html

def render_best_single_page(composite, sections):
    """The site's one ranking destination: the blended 'Best Overall ASHP'
    score at the top, followed by every single-metric ranking category
    stacked as its own list section on the same page, rather than an index
    of cards linking out to separate per-category pages (this replaced the
    old /top-10/ multi-page section). `composite` is (ranked, pool_size)
    from _composite_ashp_ranking(); `sections` is a list of
    (cfg, ranked, pool_size) tuples in BEST_PAGES order."""
    url = f"{BASE_URL}/best/"
    crumb_items = [("Home", f"{BASE_URL}/"), ("Best Heat Pumps", None)]

    composite_ranked, composite_pool = composite
    toc = ""
    item_lds = []
    if composite_ranked:
        toc += '<a href="#best-overall-ashp">Best Overall Air Source Heat Pumps</a>'
        item_lds.append({"@context": "https://schema.org", "@type": "ItemList",
                          "name": "Best Overall Air Source Heat Pumps", "numberOfItems": len(composite_ranked),
                          "itemListElement": [
                              {"@type": "ListItem", "position": i + 1,
                               "url": f"{BASE_URL}/products/{p['_slug']}/",
                               "name": f"{p.get('manufacturer','')} {p.get('model','')}"}
                              for i, p in enumerate(composite_ranked)]})
    toc += "".join(f'<a href="#{cfg["slug"]}">{cfg["title"]}</a>' for cfg, _, _ in sections)

    section_html = _render_composite_section(composite_ranked, composite_pool) if composite_ranked else ""
    for cfg, ranked, pool_size in sections:
        n = len(ranked)
        shown = ranked[:BEST_HUB_N]
        winner_html, table_html = _best_table_and_winner(cfg, shown)
        _full = f"{BASE_URL}/best/{cfg['slug']}/"
        section_html += (
            f'<section id="{cfg["slug"]}" class="best-section">'
            f'<h2 class="sec"><a href="{_full}">{cfg["title"]}</a></h2>'
            f'<p class="sub">Top {len(shown)} of {pool_size} qualifying products \u00b7 updated {TODAY}</p>'
            f'<p>{cfg["intro"]}</p>'
            + winner_html + table_html +
            f'<p style="margin-top:12px"><a href="{_full}"><strong>See the full top {n}: {cfg["title"]} &rarr;</strong></a></p>'
            f'</section>')
        item_lds.append({"@context": "https://schema.org", "@type": "ItemList",
                          "name": cfg["title"], "numberOfItems": n,
                          "itemListElement": [
                              {"@type": "ListItem", "position": i + 1,
                               "url": f"{BASE_URL}/products/{p['_slug']}/",
                               "name": f"{p.get('manufacturer','')} {p.get('model','')}"}
                              for i, p in enumerate(shown)]})

    total_rankings = len(sections) + (1 if composite_ranked else 0)
    by_slug = {cfg["slug"]: (cfg, ranked, pool) for cfg, ranked, pool in sections}
    def _top(slug, k=0):
        t = by_slug.get(slug)
        return t[1][k] if t and len(t[1]) > k else None
    yr = TODAY[:4]

    # ── quick answer: generated from the #1 of each key ranking ──
    qa_bits = []
    if composite_ranked:
        w = composite_ranked[0]
        qa_bits.append(f"the best-rated air source heat pump overall is the {_plink(w)}, scoring "
                       f"{w['_total']:.1f}/30 across efficiency, noise and price")
    s = _top("best-air-source-heat-pumps-by-scop")
    if s: qa_bits.append(f"the most efficient is the {_plink(s)} (SCOP {num(s['scop'])} at 35°C flow)")
    q = _top("quietest-air-source-heat-pumps")
    if q: qa_bits.append(f"the quietest is the {_plink(q)} ({num(q['noise'])} dB(A) sound power)")
    r = _top("best-r290-heat-pumps")
    if r: qa_bits.append(f"the top R290 (propane) model is the {_plink(r)}")
    g = _top("best-ground-source-heat-pumps")
    quick = ""
    if qa_bits:
        quick = ("Based on published manufacturer specifications, " + "; ".join(qa_bits[:-1]) +
                 ("; and " if len(qa_bits) > 1 else "") + qa_bits[-1] + ".")
        if g:
            quick += f" For ground source, the {_plink(g)} leads on SCOP."
        quick = quick[0].upper() + quick[1:]
    quick_html = (f'<div class="article-tldr"><span class="article-tldr-label">Quick answer</span>'
                  f'<p>{quick}</p></div>') if quick else ""

    howto_html = (
        '<section class="hub-howto"><h2 class="sec">How we rank heat pumps</h2>'
        f'<p>These are independent, data-driven rankings, not reviews or opinions.</p><ul>'
        '<li>Every figure comes from manufacturer datasheets and published technical documentation, and is checked by a person before it goes live.</li>'
        '<li>Products are compared at matching test conditions &mdash; for example SCOP at a 35°C flow temperature, COP at A7/W35 and sound power (not sound pressure) for noise.</li>'
        '<li>Near-identical variants (such as single- and three-phase versions with the same result) are shown once, so one range can’t fill a list.</li>'
        f'<li>Rankings are calculated from the published data alone and update automatically as new products are added (last updated {_nice_date(TODAY)}).</li>'
        f'</ul><p>See the <a href="{BASE_URL}/knowledge/cop-scop/">COP vs SCOP guide</a> for how to read the efficiency figures.</p></section>')

    # ── FAQ: answers computed from the same rankings ──
    faqs = []
    if composite_ranked:
        w = composite_ranked[0]
        faqs.append(("What is the best heat pump in " + yr + "?",
            f"On published data, the {_plink(w)} is the best-rated air source heat pump overall, with a blended score of "
            f"{w['_total']:.1f}/30 across SCOP, noise and price per kW. The right choice still depends on the size of your home and "
            f"heat loss, so check the capacity-band rankings below for the best small, medium and large models."))
    m = _top("best-medium-heat-pumps-7-12kw")
    if m:
        faqs.append(("What is the best heat pump for a typical UK home?",
            f"Most three- and four-bedroom UK homes need 7–12 kW. In that band the {_plink(m)} has the highest SCOP "
            f"({num(m['scop'])}). Get a heat loss calculation first so the unit is sized correctly — "
            f'our <a href="{BASE_URL}/heat-pump-size-calculator/">size calculator</a> gives a quick estimate.'))
    cnt = {}
    for cfg, ranked, pool in sections:
        for p in ranked:
            cnt[p.get("manufacturer")] = cnt.get(p.get("manufacturer"), 0) + 1
    for p in composite_ranked:
        cnt[p.get("manufacturer")] = cnt.get(p.get("manufacturer"), 0) + 1
    topb = sorted(cnt.items(), key=lambda x: (-x[1], x[0]))[:4]
    if topb:
        names = [f'<a href="{BASE_URL}/manufacturers/{slugify(n)}/">{esc(n)}</a> ({c})' for n, c in topb]
        faqs.append(("Which brand makes the best heat pumps?",
            "No single brand leads every category. Counting appearances across all our top-10 lists, the brands that appear most often are "
            + ", ".join(names[:-1]) + " and " + names[-1] + ". Compare individual models rather than brands — efficiency varies a lot within a range."))
    w35 = [p["scop"] for p in by_slug.get("best-air-source-heat-pumps-by-scop", (None, [], 0))[1]]
    if w35:
        faqs.append(("What is a good SCOP for a heat pump?",
            f"SCOP measures seasonal efficiency. For a home air source heat pump at a 35°C flow temperature, around 4.7 or above is good, "
            f"and the very best published figures reach {num(max(w35))}. Always compare SCOP at the same flow temperature — "
            f'see <a href="{BASE_URL}/knowledge/cop-scop/">COP vs SCOP explained</a>.'))
    if q:
        faqs.append(("What is the quietest heat pump?",
            f"Of the air source heat pumps up to 25 kW with a declared sound power level, the {_plink(q)} is the quietest at "
            f"{num(q['noise'])} dB(A). Sound power is the figure used for UK permitted-development noise checks (MCS 020) — "
            f'try the <a href="{BASE_URL}/heat-pump-noise-calculator/">noise calculator</a>.'))
    if r:
        faqs.append(("Are R290 heat pumps better?",
            f"R290 (propane) has a global warming potential of 3, compared with 675 for R32, and typically allows higher flow temperatures, "
            f"which helps with existing radiators. The highest-ranked R290 model on SCOP is the {_plink(r)} \u2014 "
            f'see the <a href="{BASE_URL}/best/best-r290-heat-pumps/">full R290 ranking</a>.'))
    faq_html, faq_ld = _faq_block(faqs)

    body = (HUB_CSS + crumbs(crumb_items) +
            f"<h1>Best Heat Pumps UK {yr}: Top-Rated Models Ranked by Real Data</h1>"
            f'<p class="sub">{total_rankings} data-driven rankings · updated {_nice_date(TODAY)}</p>'
            + quick_html +
            f'<div class="callout" style="margin:16px 0"><strong>Rank them your way.</strong> Pick up to four priorities &ndash; SCOP, noise, weight, price and more &ndash; weight them and set a capacity range in the <a href="{BASE_URL}/heat-pump-finder/">Heat Pump Finder</a>.</div>'
            f'<p>The best heat pumps you can buy in the UK, ranked on published data rather than marketing. Prices are UK retailer prices, and each product page shows whether a model is MCS-listed and eligible for the &pound;7,500 <a href="{BASE_URL}/knowledge/funding/">Boiler Upgrade Scheme</a> grant in England and Wales.</p>'
            f'<p>Every ranking below is generated automatically from the specifications in the {SITE_NAME}, '
            f'compared at matching test conditions wherever possible. Each section shows the top {BEST_HUB_N} — '
            f'follow the link for the full top 10.</p>'
            f'<div class="best-toc">{toc}</div>'
            + section_html + howto_html + faq_html +
            f'<p style="margin-top:20px"><a class="cta" href="{BASE_URL}/#compare">Compare selected products side-by-side &rarr;</a></p>'
            f'<p style="margin-top:10px">Not sure what size you need? Use the <a href="{BASE_URL}/heat-pump-size-calculator/">heat pump size calculator</a>, '
            f'or <a href="{BASE_URL}/heat-pump-comparison/">compare heat pumps side by side</a> by type, size and refrigerant.</p>')

    desc = (f"The best heat pumps in the UK for {yr}, ranked on real data: SCOP, noise, UK price and capacity. "
            f"See which top models are MCS-listed and BUS grant eligible.")
    return page(f"Best Heat Pumps UK {yr}: Top Rated by SCOP & Noise",
                desc, url, body, item_lds + [faq_ld, breadcrumb_jsonld(crumb_items, url)],
                active="best", og_image=get_og_image(), wide=True)



def render_best_category_page(cfg, ranked, pool_size, sections):
    """Standalone /best/<slug>/ page for one ranking. These were folded into the
    single /best/ page earlier in 2026, which left broad searches ("best ground
    source heat pumps") with no page matching them; Search Console showed the
    old URLs still drawing impressions as 404s, so each ranking has its own
    indexable page again and /best/ links to them as a hub."""
    url = f"{BASE_URL}/best/{cfg['slug']}/"
    crumb_items = [("Home", f"{BASE_URL}/"), ("Best Heat Pumps", f"{BASE_URL}/best/"), (cfg["title"], None)]
    n = len(ranked)
    winner_html, table_html = _best_table_and_winner(cfg, ranked)
    others = "".join(f'<a href="{BASE_URL}/best/{c["slug"]}/">{c["title"]}</a>'
                     for c, _r, _p in sections if c["slug"] != cfg["slug"])
    _mv = lambda p: (f"\u00a3{num(p.get(cfg['metric']))}" if cfg["metric"] == "gbp_per_kw" else num(p.get(cfg["metric"])))
    _top3 = ranked[:3]
    _t3l = [f"{_plink(p)} ({cfg['metric_label']} {_mv(p)})" for p in _top3]
    _t3 = ", ".join(_t3l[:-1]) + " and " + _t3l[-1] if len(_t3l) > 1 else "".join(_t3l)
    _subj = cfg["title"].lower()
    for _a, _b2 in (("r290", "R290"), ("kw", "kW"), ("scop", "SCOP"), ("cop", "COP")):
        _subj = re.sub(r"\b" + _a + r"\b", _b2, _subj)
    _subj = _subj[5:] if _subj.startswith("best ") else _subj
    _q1 = (f"What is the {_subj[:-1] if _subj.endswith('s') else _subj}?" if _subj.startswith("quietest")
           else f"What are the best {_subj}?")
    _cat_faq = [
        (_q1, f"On published specifications, the top three are {_t3}. The full top {n} is in the table above."),
        ("How is this ranking calculated?", re.sub(r"\s+", " ", cfg["intro"]) + f" {pool_size} products currently qualify."),
        ("How often is this list updated?", f"It is rebuilt automatically whenever products are added or corrected in the {SITE_NAME} \u2014 last updated {_nice_date(TODAY)}."),
    ]
    _cat_faq_html, _cat_faq_ld = _faq_block(_cat_faq)
    _cat_faq_html = HUB_CSS + _cat_faq_html
    body = (crumbs(crumb_items) +
            f'<h1>{cfg["h1"]} in the UK ({TODAY[:4]})</h1>'
            f'<p class="sub">Top {n} of {pool_size} qualifying products \u00b7 updated {TODAY}</p>'
            f'<p>{cfg["intro"]}</p>'
            f'<p>Every figure comes from the manufacturer\u2019s published specification as recorded in the {SITE_NAME}; '
            f'near-identical variants (e.g. single- and three-phase versions with the same result) are shown once. '
            f'The list updates automatically as new products are added.</p>'
            + winner_html + table_html + _cat_faq_html +
            f'<h2 class="sec" style="margin-top:32px">More heat pump rankings</h2>'
            f'<div class="best-toc"><a href="{BASE_URL}/best/">All rankings</a>{others}</div>'
            f'<p style="margin-top:20px"><a class="cta" href="{BASE_URL}/#compare">Compare selected products side-by-side &rarr;</a></p>'
            f'<p style="margin-top:10px">Not sure what size you need? Use the <a href="{BASE_URL}/heat-pump-size-calculator/">heat pump size calculator</a>, '
            f'or <a href="{BASE_URL}/heat-pump-comparison/">compare heat pumps side by side</a> by type, size and refrigerant.</p>')
    item_ld = {"@context": "https://schema.org", "@type": "ItemList", "name": cfg["title"], "numberOfItems": n,
               "itemListElement": [{"@type": "ListItem", "position": i + 1,
                                    "url": f"{BASE_URL}/products/{p['_slug']}/",
                                    "name": f"{p.get('manufacturer','')} {p.get('model','')}"}
                                   for i, p in enumerate(ranked)]}
    desc = cfg["desc"].format(n=n, pool=pool_size)
    if len(desc) <= 140:
        desc += " Free to compare."
    return page(f"{cfg['title']} UK {TODAY[:4]} \u2014 Top {n} Ranked | {SITE_NAME}", desc, url, body,
                [item_ld, _cat_faq_ld, breadcrumb_jsonld(crumb_items, url)], active="best", og_image=get_og_image(), wide=True)


# ───────────────────── Heat pump comparison hub ─────────────────────
# /heat-pump-comparison/ is the site's landing page for comparison intent.
# The interactive side-by-side tool lives at /#compare, which is a hash route
# inside the app and therefore not separately indexable - this page is the
# crawlable destination that explains what the comparison covers, summarises
# the dataset along the axes people actually compare on, and hands off to the
# tool. Every figure below is computed from products.json at build time, so it
# cannot drift away from the data.

CMP_BANDS = [("3–6 kW", 3, 6.5, "best-small-heat-pumps-3-6kw"),
             ("7–12 kW", 6.5, 12, "best-medium-heat-pumps-7-12kw"),
             ("13–25 kW", 12, 25, "best-large-heat-pumps-13-25kw"),
             ("Over 25 kW", 25, 10**6, None)]

def _cmp_median(vals):
    return _cmp_pct(vals, 0.5)

def _cmp_pct(vals, q):
    """Percentile of the numeric values, rounded to 2dp. Rounding matters:
    an unrounded median of two floats renders as 5.029999999999999."""
    v = sorted(x for x in vals if isinstance(x, (int, float)))
    if not v:
        return None
    if q == 0.5:
        n = len(v)
        m = v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2
        return round(m, 2)
    i = min(len(v) - 1, max(0, int(round(q * (len(v) - 1)))))
    return round(v[i], 2)

def _cmp_stat_table(head, rows):
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return ('<div class="best-scroll"><table class="list best-table"><tr>'
            + "".join(f"<th>{h}</th>" for h in head) + "</tr>" + body + "</table></div>")

def render_comparison_page(products):
    url = f"{BASE_URL}/heat-pump-comparison/"
    crumb_items = [("Home", f"{BASE_URL}/"), ("Compare Heat Pumps", None)]
    total = len(products)
    mfr_count = len({p.get("manufacturer") for p in products if p.get("manufacturer")})

    # ---- compare by heat pump type ----
    type_rows = []
    for code in ("ASHP", "GSHP", "WSHP"):
        pool = [p for p in products if p.get("hp_type") == code]
        if not pool:
            continue
        caps = [p.get("cap_max") for p in pool if isinstance(p.get("cap_max"), (int, float))]
        scops = [p.get("scop") for p in pool if isinstance(p.get("scop"), (int, float))]
        noises = [p.get("noise") for p in pool if isinstance(p.get("noise"), (int, float))]
        flows = [p.get("flow_temp_max") for p in pool if isinstance(p.get("flow_temp_max"), (int, float))]
        mcs = sum(1 for p in pool if p.get("mcs_listed"))
        slug = {"ASHP": "air-source-heat-pumps", "GSHP": "ground-source-heat-pumps",
                "WSHP": "water-source-heat-pumps"}[code]
        type_rows.append([
            f'<a href="{BASE_URL}/types/{slug}/">{esc(TYPE_LABEL.get(code, code))}</a>',
            f"{len(pool):,}",
            (f"{num(_cmp_pct(caps, 0.25))}–{num(_cmp_pct(caps, 0.75))} kW" if caps else "—"),
            num(_cmp_median(scops)) if scops else "—",
            f"{num(_cmp_median(noises))} dB(A)" if noises else "—",
            f"{num(max(flows))}°C" if flows else "—",
            f"{mcs:,}",
        ])
    type_table = _cmp_stat_table(
        ["Type", "Products", "Typical capacity", "Median SCOP", "Median noise", "Highest flow temp", "MCS listed"],
        type_rows)

    # ---- compare by capacity band ----
    band_rows = []
    for label, lo, hi, best_slug in CMP_BANDS:
        pool = [p for p in products if p.get("hp_type") == "ASHP"
                and isinstance(p.get("cap_max"), (int, float)) and lo <= p["cap_max"] <= hi]
        if not pool:
            continue
        scops = [p for p in pool if isinstance(p.get("scop"), (int, float))]
        top = max(scops, key=lambda p: p["scop"]) if scops else None
        band_rows.append([
            esc(label),
            f"{len(pool):,}",
            num(_cmp_median([p['scop'] for p in scops])) if scops else "—",
            (f'<a href="{BASE_URL}/products/{top["_slug"]}/">{esc(top.get("manufacturer",""))} '
             f'{esc(top.get("model",""))}</a> ({num(top["scop"])})') if top else "—",
            (f'<a href="{BASE_URL}/best/{best_slug}/">See the ranking</a>' if best_slug else "—"),
        ])
    band_table = _cmp_stat_table(
        ["Capacity band", "Air source products", "Median SCOP", "Highest SCOP in band", "Full ranking"], band_rows)

    # ---- compare by refrigerant ----
    ref_rows = []
    refs = {}
    for p in products:
        r = p.get("refrigerant")
        if r:
            refs.setdefault(r, []).append(p)
    for r, pool in sorted(refs.items(), key=lambda kv: -len(kv[1]))[:8]:
        flows = [p.get("flow_temp_max") for p in pool if isinstance(p.get("flow_temp_max"), (int, float))]
        scops = [p.get("scop") for p in pool if isinstance(p.get("scop"), (int, float))]
        ref_rows.append([
            esc(r), f"{len(pool):,}",
            num(_cmp_median(scops)) if scops else "—",
            f"{num(_cmp_median(flows))}°C" if flows else "—",
            f"{num(max(flows))}°C" if flows else "—",
        ])
    ref_table = _cmp_stat_table(
        ["Refrigerant", "Products", "Median SCOP", "Median max flow temp", "Highest max flow temp"], ref_rows)

    guide = (
        '<section id="how-to-compare" class="best-section">'
        '<h2 class="sec">Comparing fairly</h2>'
        '<table class="spec">'
        f'<tr><th>SCOP, not COP</th><td>Use SCOP at the same flow temperature (W35 vs W35). '
        f'<a href="{BASE_URL}/knowledge/cop-scop/">More</a></td></tr>'
        '<tr><th>Test conditions</th><td>Only compare figures measured at the same condition, e.g. A7/W35.</td></tr>'
        '<tr><th>Noise</th><td>Compare sound power with sound power, not sound pressure.</td></tr>'
        f'<tr><th>Capacity</th><td>Check output at your design outdoor temperature. '
        f'<a href="{BASE_URL}/heat-pump-size-calculator/">Size calculator</a></td></tr>'
        f'<tr><th>Grants</th><td>Only MCS-certified products qualify for the Boiler Upgrade Scheme. '
        f'<a href="{BASE_URL}/knowledge/funding/">Funding guide</a></td></tr>'
        '</table></section>')

    body = (
        crumbs(crumb_items) +
        "<h1>Compare Heat Pumps by Type, Size &amp; Refrigerant</h1>"
        f'<p class="sub">{total:,} heat pumps from {mfr_count} manufacturers · updated {TODAY}</p>'
        '<p>How the heat pump market compares by type, size and refrigerant, from published manufacturer data.</p>'
        f'<p style="margin:14px 0"><a class="cta" href="{BASE_URL}/#compare">Compare products side by side &rarr;</a></p>'

        '<section id="compare-by-type" class="best-section">'
        '<h2 class="sec">By heat pump type</h2>'
        '<p class="sub">Typical capacity is the middle half of each group; medians cover every product of that type.</p>'
        + type_table + '</section>'

        '<section id="compare-by-size" class="best-section">'
        '<h2 class="sec">By capacity (air source)</h2>'
        + band_table + '</section>'

        '<section id="compare-by-refrigerant" class="best-section">'
        '<h2 class="sec">By refrigerant</h2>'
        f'<p class="sub"><a href="{BASE_URL}/knowledge/refrigerants/">Refrigerant guide</a></p>'
        + ref_table + '</section>'

        + guide
    )

    return page(
        "Compare Heat Pumps Side by Side: SCOP, Noise & Price",
        f"Compare {total:,} heat pumps from {mfr_count} manufacturers side by side: SCOP, noise, price, "
        f"flow temperature and MCS status by type, capacity and refrigerant.",
        url, body, [breadcrumb_jsonld(crumb_items, url)],
        active="comparison", og_image=get_og_image())

# ───────────────────────── Build ─────────────────────────
def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)

def _with_reviews(p, d):
    """Fold a product's visible review/video links into its lastmod fingerprint, so
    adding links refreshes that page's lastmod. Products with no links hash exactly
    as before."""
    ents = REVIEWS_BY_RANGE.get((p.get("manufacturer", "").strip(), derive_range(p.get("model")).strip()))
    if ents:
        urls = sorted(e.get("url", "") for e in ents if not e.get("product_ids") or p.get("id") in e["product_ids"])
        if urls:
            d = dict(d, _reviews=urls)
    return d

def _lastmod_hash(obj):
    """Deterministic content fingerprint used to decide sitemap <lastmod> dates.
    We hash the underlying data behind each page (not the rendered HTML, since
    that can contain build-time-only text like "updated {TODAY}" on the best-of
    pages) so a page's lastmod only advances when something a visitor would
    actually see has changed - not on every rebuild. Google explicitly discounts
    lastmod signals it can't trust, so a sitemap where every URL shares today's
    date on every deploy is worse than no lastmod at all."""
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()[:16]

def _app_html_with_sections():
    """index.html with every on-demand section stub (<div class="page" id=".."
    data-src="app-sections/x.html">) replaced by that file's content. The app
    fetches these sections when they are first opened; build.py treats them as
    if they were still inline, so the static /knowledge/ pages are unchanged."""
    app = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    def _sub(m):
        fp = os.path.join(ROOT, m.group(2).split("?")[0])
        return open(fp, encoding="utf-8").read() if os.path.exists(fp) else m.group(0)
    return re.sub(r'<div class="page" id="([^"]+)" data-src="([^"]+)"></div>', _sub, app)

def extract_app_section(start_id, end_marker):
    """Pull a knowledge page's inner HTML out of the app (index.html) so the
    static SEO page and the in-app page never drift apart."""
    app_path = os.path.join(ROOT, "index.html")
    if not os.path.exists(app_path):
        return None
    app = _app_html_with_sections()
    start = app.find(f'<div class="page" id="{start_id}">')
    if start == -1:
        return None
    end = app.find(end_marker, start)
    block = app[start:end if end != -1 else len(app)]
    marker = '<div style="padding:8px 0 4px">'
    if marker not in block:
        return None
    inner = block.split(marker, 1)[1]
    for _ in range(3):                       # drop padding/container/page wrapper closers
        inner = inner.rstrip()
        if inner.endswith('</div>'):
            inner = inner[:-len('</div>')]
    inner = inner.strip()
    inner = re.sub(r'^\s*<nav\b.*?</nav>', '', inner, count=1, flags=re.S)   # drop in-app breadcrumb
    inner = re.sub(r'\s*onclick="(?:showPage|openFaqItem)\([^)]*\)[^"]*"', '', inner)  # neutralise app handlers
    inner = inner.replace('href="#"', f'href="{BASE_URL}/"')
    return inner.strip()

# Knowledge guides that exist as app sections and are mirrored to static SEO pages.
# end_marker is the HTML comment that opens the NEXT section in index.html.
KNOWLEDGE_PAGES = [
    {"page_id": "page-what-is-a-heat-pump", "end_marker": "<!-- ═══ REFRIGERANT GUIDE ═══ -->",
     "dir": "what-is-a-heat-pump", "active": "what-is-a-heat-pump", "crumb": "What Is a Heat Pump?",
     "headline": "What Is a Heat Pump?",
     "title": "What Is a Heat Pump? How It Works vs a Gas Boiler (UK)",
     "desc": "A heat pump turns 1 unit of electricity into 3–4 units of heat. How air, ground and water source heat pumps work, and how they compare with a gas boiler."},
    {"page_id": "page-refrigerants", "end_marker": "<!-- ═══ COP & SCOP GUIDE ═══ -->",
     "dir": "refrigerants", "active": "refrigerants", "crumb": "Refrigerant Guide",
     "headline": "Heat Pump Refrigerants Compared: R290, R32, R410A and More",
     "title": "R290 vs R32 vs R410A: Heat Pump Refrigerants Compared",
     "desc": "R290 has a GWP of about 3, R32 675 and R410A 2,088. Compare heat pump refrigerants on GWP, safety, flow temperature and the latest UK and EU F-Gas rules."},
    {"page_id": "page-cop-scop", "end_marker": "<!-- ═══ FLOW TEMPERATURE GUIDE ═══ -->",
     "dir": "cop-scop", "active": "cop-scop", "crumb": "What Is a Good SCOP?",
     "headline": "What Is a Good SCOP? COP vs SCOP Explained",
     # Rewritten 23 Sep 2026: the old title ranked 8th for 1,519 impressions at
     # 0.4% CTR. Searchers were asking "cop vs scop", "what is a good scop",
     # "scop test" and "a7/w35" - the title now answers those in their words,
     # and the description leads with a concrete benchmark from our own data
     # (the "What is a good SCOP?" section in index.html; refresh both together).
     # Rewritten again 7 Oct 2026 (GSC: 3,547 impressions, pos 9.4, 0.56% CTR): the
     # 81-char title was being truncated. Now 51 chars, question-first, and the
     # description answers it in the first sentence with our own benchmark.
     "title": "What Is a Good SCOP? Heat Pump COP vs SCOP Explained",
     "desc": ("A good SCOP for a home air source heat pump is 4.7+ at W35; the top quarter score 4.9+. "
              "COP vs SCOP, A7/W35 test conditions and how to compare fairly.")
    },
    {"page_id": "page-flow-temp", "end_marker": "<!-- ═══ INSTALLATION COSTS GUIDE ═══ -->",
     "dir": "flow-temperature", "active": "flow-temp", "crumb": "Flow Temperature & Efficiency",
     "headline": "Heat Pump Flow Temperature: 35°C vs 45°C vs 55°C",
     "title": "Heat Pump Flow Temperature: 35°C vs 45°C vs 55°C Explained",
     "desc": "Each 1°C lower flow temperature saves about 2–2.5% energy. Which flow temperature to run a heat pump at, radiator sizing and weather compensation explained."},
    {"page_id": "page-install-costs", "end_marker": "<!-- ═══ FUNDING GUIDE ═══ -->",
     "dir": "installation-costs", "active": "install-costs", "crumb": "Installation Costs",
     "headline": "Air Source Heat Pump Installation Costs (UK 2026)",
     "title": "Air Source Heat Pump Cost UK 2026: Prices After £7,500 Grant",
     "desc": "A typical UK air source heat pump costs £8,000–£14,000 installed, or about £500–£6,500 after the £7,500 BUS grant. Unit, cylinder and radiator costs."},
    {"page_id": "page-funding", "end_marker": "<!-- ═══ PLANNING PERMISSION GUIDE ═══ -->",
     "dir": "funding", "active": "funding", "crumb": "Funding & Grants",
     "headline": "Heat Pump Grants and Funding in the UK (2026)",
     "title": "Heat Pump Grants UK 2026: £7,500 BUS, 0% VAT & More",
     "desc": "Get £7,500 off a heat pump with the Boiler Upgrade Scheme, plus 0% VAT. Every UK heat pump grant for England, Wales, Scotland and NI and how to apply."},
    {"page_id": "page-planning", "end_marker": "<!-- ═══ FAQ ═══ -->",
     "dir": "planning-permission", "active": "planning", "crumb": "Planning Permission",
     "headline": "Do You Need Planning Permission for a Heat Pump?",
     "title": "Do You Need Planning Permission for a Heat Pump? (UK 2026)",
     "desc": "Most UK heat pumps don’t need planning permission. Permitted development rules, siting limits, listed buildings and fees in England, Wales, Scotland and NI."},
]

def render_knowledge_page(cfg):
    inner = extract_app_section(cfg["page_id"], cfg["end_marker"])
    if not inner:
        return None
    url = f'{BASE_URL}/knowledge/{cfg["dir"]}/'
    crumb_items = [("Home", f"{BASE_URL}/"), (cfg["crumb"], None)]
    article_ld = {"@context": "https://schema.org", "@type": "Article",
                  "headline": cfg["headline"], "description": cfg["desc"], "url": url,
                  "publisher": {"@type": "Organization", "name": SITE_NAME, "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/images/brand/logo-512.png"}},
                  "mainEntityOfPage": url}
    return page(cfg["title"], cfg["desc"], url, crumbs(crumb_items) + inner,
                [article_ld, breadcrumb_jsonld(crumb_items, url)], og_type="article", active=cfg["active"],
                og_image=get_og_image())

# News article images: drop a file under ./news-images/ and reference its
# filename via the "image" field on the article entry in news.json - mirrors
# get_product_image()/get_logo_url() above (copy-on-build, cached).
NEWS_IMAGE_SRC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "news-images")
NEWS_IMAGE_OUT_DIR = "images/news"
_NEWS_IMAGE_CACHE = {}

def get_news_image(article):
    fname = article.get("image")
    if not fname:
        return None
    if fname in _NEWS_IMAGE_CACHE:
        return _NEWS_IMAGE_CACHE[fname]
    src = os.path.join(NEWS_IMAGE_SRC_DIR, fname)
    if not os.path.isfile(src):
        return None
    out_rel = f"{NEWS_IMAGE_OUT_DIR}/{fname}"
    dest = os.path.join(ROOT, out_rel)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(src, dest)
    url = f"{BASE_URL}/{out_rel}"
    _NEWS_IMAGE_CACHE[fname] = url
    return url

# ─── News (product press releases, site updates, insights) ───
# Source of truth is news.json - a plain list of articles, newest-first isn't
# required in the file (we sort on load). Add a new article by appending an
# entry there and rebuilding; no other code change needed.
NEWS_CATEGORY_LABEL = {"insight": "Insight", "product": "Product News", "update": "Site Update"}
NEWS_CATEGORY_CLASS = {"insight": "article-cat-insight", "product": "article-cat-product", "update": "article-cat-update"}

def load_news():
    if not os.path.isfile(NEWS_DATA):
        return []
    with open(NEWS_DATA, encoding="utf-8") as f:
        articles = json.load(f)
    articles.sort(key=lambda a: a.get("date", ""), reverse=True)
    return articles

def _news_date_str(iso_date):
    try:
        return datetime.date.fromisoformat(iso_date).strftime("%-d %B %Y")
    except Exception:
        return iso_date or ""

def _news_cat_badge(article):
    cat = article.get("category", "update")
    label = NEWS_CATEGORY_LABEL.get(cat, cat.title())
    cls = NEWS_CATEGORY_CLASS.get(cat, "article-cat-update")
    return f'<span class="article-cat {cls}">{esc(label)}</span>'

def _news_card(article):
    url = f'{BASE_URL}/news/{article["slug"]}/'
    return (f'<a class="news-card" href="{url}">'
            f'{_news_cat_badge(article)}'
            f'<h3>{esc(article["title"])}</h3>'
            f'<p>{esc(article.get("summary", ""))}</p>'
            f'<div class="article-meta" style="margin-top:10px">{esc(_news_date_str(article.get("date")))}</div>'
            f'</a>')

def _img_dims_attr(img_url):
    """width/height attributes for a locally-built image (prevents layout shift)."""
    try:
        from PIL import Image as _I
        rel = img_url.replace(BASE_URL + "/", "").lstrip("/")
        for base in (ROOT, os.path.dirname(os.path.abspath(__file__))):
            f = os.path.join(base, rel)
            if os.path.isfile(f):
                w, h = _I.open(f).size
                return f' width="{w}" height="{h}"'
    except Exception:
        pass
    return ""

def _news_row(article):
    """Full-width preview row with an image thumbnail, used on the news index."""
    url = f'{BASE_URL}/news/{article["slug"]}/'
    img_url = get_news_image(article)
    if img_url:
        thumb = f'<div class="news-row-thumb"><img src="{img_url}" alt="{esc(article["title"])}"{_img_dims_attr(img_url)} loading="lazy"></div>'
    else:
        thumb = '<div class="news-row-thumb placeholder">Heat Pump Database</div>'
    cat = article.get("category", "update")
    return (f'<a class="news-row" data-cat="{esc(cat)}" href="{url}">'
            f'{thumb}'
            f'<div class="news-row-body">'
            f'{_news_cat_badge(article)}'
            f'<h2>{esc(article["title"])}</h2>'
            f'<p>{esc(article.get("summary", ""))}</p>'
            f'<div class="article-meta" style="margin-top:10px">{esc(_news_date_str(article.get("date")))}</div>'
            f'</div>'
            f'</a>')

NEWS_FILTER_CSS = ("<style>"
    ".news-filter{display:flex;gap:8px;flex-wrap:wrap;margin:0 0 22px}"
    "html body .news-chip{display:inline-flex;align-items:center;background:#fff;border:1px solid #CFDDD7;color:#3B4D47;"
    "font:600 13px/1 Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;padding:8px 15px;border-radius:20px;cursor:pointer;transition:all .15s}"
    "html body .news-chip:hover{border-color:#22C79A;color:#0B6656}"
    "html body .news-chip.active{background:#0B6656;border-color:#0B6656;color:#fff}"
    "html body .news-chip .nf-n{font-weight:500;opacity:.7;margin-left:6px}"
    "html body .news-chip.is-empty{opacity:.5}"
    ".news-empty{display:none;color:#5A6A65;font-size:14px;padding:34px 0;text-align:center}"
    "</style>")

NEWS_FILTER_JS = """
function newsFilter(btn){
  var cat=btn.getAttribute('data-cat');
  var chips=document.querySelectorAll('#news-filter .news-chip');
  for(var i=0;i<chips.length;i++){chips[i].classList.toggle('active',chips[i]===btn);}
  var rows=document.querySelectorAll('#news-list .news-row'),shown=0;
  for(var j=0;j<rows.length;j++){
    var match=(cat==='all'||rows[j].getAttribute('data-cat')===cat);
    rows[j].style.display=match?'':'none';
    if(match)shown++;
  }
  document.getElementById('news-empty').style.display=shown?'none':'block';
}
"""

def render_news_index(articles):
    url = f"{BASE_URL}/news/"
    title = f"News & Insight | {SITE_NAME}"
    desc = ("Heat pump product news, site updates and data-driven insights from Heat Pump Database, "
            "including deep dives into the specs behind every model.")
    crumb_items = [("Home", f"{BASE_URL}/"), ("News & Insight", None)]
    if articles:
        rows = "".join(_news_row(a) for a in articles)
        # Category filter. Every category in NEWS_CATEGORY_LABEL gets a chip
        # (not just the ones currently populated) so the taxonomy stays visible
        # as new articles land; empty ones are dimmed but still selectable.
        counts = {}
        for a in articles:
            c = a.get("category", "update")
            counts[c] = counts.get(c, 0) + 1
        chips = [f'<button type="button" class="news-chip active" data-cat="all" '
                 f'onclick="newsFilter(this)">All<span class="nf-n">{len(articles)}</span></button>']
        for key, label in NEWS_CATEGORY_LABEL.items():
            n = counts.get(key, 0)
            empty = " is-empty" if n == 0 else ""
            chips.append(f'<button type="button" class="news-chip{empty}" data-cat="{esc(key)}" '
                         f'onclick="newsFilter(this)">{esc(label)}<span class="nf-n">{n}</span></button>')
        filter_bar = (NEWS_FILTER_CSS +
                      f'<div class="news-filter" id="news-filter">{"".join(chips)}</div>')
        body_inner = (filter_bar
                      + f'<div class="news-list" id="news-list">{rows}</div>'
                      + '<p class="news-empty" id="news-empty">No articles in this category yet.</p>'
                      + f'<script>{NEWS_FILTER_JS}</script>')
    else:
        body_inner = '<p style="color:#5A6A65">No articles published yet - check back soon.</p>'
    body = (crumbs(crumb_items) +
            '<h1 style="font-size:28px;letter-spacing:-.02em;margin:0 0 8px">News &amp; Insight</h1>'
            '<p style="color:#5A6A65;font-size:15px;line-height:1.6;margin:0 0 24px;max-width:680px">'
            'New product press releases, site updates, and insights drawn directly from the specification '
            'data in this database.</p>' + body_inner)
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "News & Insight",
          "description": desc, "url": url, "publisher": {"@type": "Organization", "name": SITE_NAME, "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/images/brand/logo-512.png"}}}
    return page(title, desc, url, body, [ld, breadcrumb_jsonld(crumb_items, url)], og_type="website",
                active="news", og_image=get_og_image())

NEWS_PRODUCTS = {}

def _news_product_block(article):
    """'Product listings' table at the end of a product-news article, linking
    to every listing named in the article's "product_ids" (news.json)."""
    ps = [NEWS_PRODUCTS[i] for i in article.get("product_ids", []) if i in NEWS_PRODUCTS]
    if not ps:
        return ""
    rows = []
    for p in ps:
        eff = (f"SCOP {num(p['scop'])}" if p.get("scop") is not None
               else (f"COP {num(p['cop'])}" if p.get("cop") is not None else "&mdash;"))
        rows.append(f'<tr><td><a href="{BASE_URL}/products/{p["_slug"]}/">{esc(p["manufacturer"])} {esc(p["model"])}</a></td>'
                    f'<td>{esc(p.get("product_code") or "")}</td><td>{esc(cap_str(p) or "")}</td>'
                    f'<td>{eff}</td><td>{esc(p.get("refrigerant") or "")}</td></tr>')
    head = article.get("products_heading") or "Product listings on Heat Pump Database"
    return (f'<h2 style="font-size:20px;margin:34px 0 12px">{esc(head)}</h2>'
            '<div style="overflow-x:auto;max-width:760px"><table class="list"><tr><th>Model</th><th>Code</th>'
            '<th>Capacity</th><th>Efficiency</th><th>Refrigerant</th></tr>' + "".join(rows) + '</table></div>')

NEWS_TEXT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "news-text")

def _news_pasted_body(article):
    """If Euan has pasted a manufacturer's article into news-text/<slug>.txt,
    use it verbatim as the article body. Blank lines separate paragraphs;
    a line starting with '## ' becomes a sub-heading and '- ' a bullet.
    Lines starting with '#' only (comments) are ignored."""
    f = os.path.join(NEWS_TEXT_DIR, article["slug"] + ".txt")
    if not os.path.isfile(f):
        return None
    raw = open(f, encoding="utf-8").read()
    lines = [l for l in raw.splitlines() if not (l.startswith("#") and not l.startswith("## "))]
    text = "\n".join(lines).strip()
    if not text:
        return None
    out = []
    for block in re.split(r"\n\s*\n", text):
        bl = [l.strip() for l in block.splitlines() if l.strip()]
        if not bl:
            continue
        if all(l.startswith("- ") for l in bl):
            out.append("<ul>" + "".join(f"<li>{esc(l[2:])}</li>" for l in bl) + "</ul>")
        elif bl[0].startswith("## ") and len(bl) == 1:
            out.append(f"<h2>{esc(bl[0][3:])}</h2>")
        else:
            out.append("<p>" + "<br>".join(esc(l) for l in bl) + "</p>")
    src = article.get("source_url")
    if src:
        out.append(f'<p>Source: <a href="{esc(src)}" rel="nofollow" target="_blank">{esc(article.get("source_name") or src)}</a>.</p>')
    return "".join(out)

# ─── Related news: score other articles by shared manufacturers, shared products,
# shared category and recency, so each article links to its closest neighbours. ───
NEWS_PID_MFR = {}   # product id -> manufacturer, filled in main()
def _news_mfrs(a):
    ms = {NEWS_PID_MFR.get(i) for i in (a.get("product_ids") or []) if NEWS_PID_MFR.get(i)}
    t = (a.get("title") or "").lower()
    for m in set(NEWS_PID_MFR.values()):
        if m and len(m) > 2 and re.search(r"\b" + re.escape(m.lower()) + r"\b", t):
            ms.add(m)
    return ms
def _related_news(article, all_articles, n=3):
    me, mp = _news_mfrs(article), set(article.get("product_ids") or [])
    def score(a):
        sc = 0.0
        sc += 6 * len(me & _news_mfrs(a))
        sc += 4 * len(mp & set(a.get("product_ids") or []))
        sc += 2 if a.get("category") == article.get("category") else 0
        sc += (str(a.get("date") or "") > "2000") * (int(str(a.get("date") or "0000")[:4] + str(a.get("date") or "0000-00")[5:7]) / 1e6)
        return sc
    pool = [a for a in all_articles if a["slug"] != article["slug"]]
    return sorted(pool, key=lambda a: (score(a), str(a.get("date") or "")), reverse=True)[:n]

def render_news_article(article, all_articles):
    url = f'{BASE_URL}/news/{article["slug"]}/'
    title = article.get("seo_title") or f'{article["title"]} | {SITE_NAME} News'
    if len(title) > 60:
        title = article["title"]
    desc = article.get("meta_description") or article.get("summary", article["title"])
    crumb_items = [("Home", f"{BASE_URL}/"), ("News & Insight", f"{BASE_URL}/news/"), (article["title"], None)]
    date_str = _news_date_str(article.get("date"))
    author = article.get("author")
    author_bit = f'<span> &middot; by {esc(author)}</span>' if author else ""
    _upd = (f'<span>Updated {esc(_news_date_str(article["updated"]))}</span>' if article.get("updated") and article.get("updated") != article.get("date") else "")
    header = f'<div class="article-meta">{_news_cat_badge(article)}<span>{esc(date_str)}</span>{_upd}{author_bit}</div>'
    img_url = get_news_image(article)
    hero = ""
    if img_url:
        img_credit = article.get("image_credit", SITE_NAME)
        hero = (f'<div class="article-hero"><img src="{img_url}" alt="{esc(article["title"])}"{_img_dims_attr(img_url)} '
                f'onclick="openPhotoLightbox(this.src,this.alt)">'
                f'<div class="article-hero-credit">{esc(img_credit)}'
                f'<span class="article-hero-zoom">Click to enlarge</span></div></div>')
    # Optional "TL;DR" summary strip - one or two sentences, rendered right
    # after the hero image and before the full body. Set via the "tldr" field
    # on the article entry in news.json (a plain string). Purely optional -
    # articles without one render exactly as before.
    tldr_text = article.get("tldr") or ""
    if isinstance(tldr_text, list):  # tolerate the old list-of-bullets shape
        tldr_text = " ".join(tldr_text)
    tldr_block = ""
    if tldr_text:
        tldr_block = (f'<div class="article-tldr"><span class="article-tldr-label">TL;DR</span>'
                       f'<p>{esc(tldr_text)}</p></div>')
    others = _related_news(article, all_articles, 3)
    related = ""
    if others:
        related = ('<h2 style="font-size:18px;margin:34px 0 12px">Related news</h2>'
                    f'<div class="news-grid">{"".join(_news_card(a) for a in others)}</div>'
                    f'<p style="margin-top:12px"><a href="{BASE_URL}/news/">All News &amp; Insight &rarr;</a></p>')
    body = (crumbs(crumb_items) +
            f'<h1 style="font-size:28px;letter-spacing:-.02em;margin:0 0 10px;max-width:760px">{esc(article["title"])}</h1>'
            + header + hero + tldr_block +
            f'<div class="article-body">{_news_pasted_body(article) or article.get("body_html", "")}</div>'
            + _news_product_block(article)
            + related)
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": article["title"],
          "description": desc, "url": url, "datePublished": article.get("date"), "dateModified": article.get("updated") or article.get("date"),
          "publisher": {"@type": "Organization", "name": SITE_NAME, "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/images/brand/logo-512.png"}},
          "mainEntityOfPage": url}
    if author:
        ld["author"] = {"@type": "Organization", "name": author}
    if img_url:
        ld["image"] = img_url
    return page(title, desc, url, body, [ld, breadcrumb_jsonld(crumb_items, url)], og_type="article",
                active="news", og_image=img_url or get_og_image())

def size_guide_html():
    """Explanatory text under the size calculator (SEO, Nov 2026: the page ranked
    ~#32 with little text beyond the tool). Returns (html, FAQPage JSON-LD)."""
    B = BASE_URL
    sizes = (
        '<div class="tbl-wrap" style="overflow-x:auto"><table class="list">'
        '<tr><th>Home (typical)</th><th>Floor area</th><th>Typical heat pump size</th><th>Compare</th></tr>'
        f'<tr><td>1&ndash;2 bed flat or small terrace</td><td>50&ndash;70 m&sup2;</td><td>3&ndash;5 kW</td><td><a href="{B}/best/best-small-heat-pumps-3-6kw/">Best 3&ndash;6 kW</a></td></tr>'
        f'<tr><td>2&ndash;3 bed terrace or semi</td><td>70&ndash;100 m&sup2;</td><td>5&ndash;8 kW</td><td><a href="{B}/best/best-medium-heat-pumps-7-12kw/">Best 7&ndash;12 kW</a></td></tr>'
        f'<tr><td>3&ndash;4 bed semi or detached</td><td>100&ndash;150 m&sup2;</td><td>7&ndash;12 kW</td><td><a href="{B}/best/best-medium-heat-pumps-7-12kw/">Best 7&ndash;12 kW</a></td></tr>'
        f'<tr><td>Large 4&ndash;5 bed detached</td><td>150&ndash;250 m&sup2;</td><td>11&ndash;16 kW</td><td><a href="{B}/best/best-large-heat-pumps-13-25kw/">Best 13&ndash;25 kW</a></td></tr>'
        '</table></div>'
        '<p class="sub">Indicative only. A well-insulated modern home can need half these figures; an uninsulated solid-wall house can need more.</p>')
    example = (
        '<h2 class="sec">Worked example</h2>'
        '<p style="max-width:760px;line-height:1.7">A 1960s three-bed semi of about 90&nbsp;m&sup2;, with cavity wall insulation, '
        '270&nbsp;mm of loft insulation and double glazing, loses roughly 55&ndash;65&nbsp;W per m&sup2; on a cold design day '
        '(&minus;2&nbsp;&deg;C outside, 21&nbsp;&deg;C inside). That is about <strong>5&ndash;6&nbsp;kW</strong> of design heat loss, '
        'so a heat pump rated around <strong>6&nbsp;kW</strong> at the design temperature would cover it. Over a year the same home '
        'might use around 9,000&ndash;11,000&nbsp;kWh of heat; at a SCOP of 3.5 that is roughly 2,600&ndash;3,100&nbsp;kWh of electricity. '
        'Multiply by your electricity unit rate to estimate running costs.</p>'
        '<p style="max-width:760px;line-height:1.7">Check the capacity a heat pump delivers <em>at your design temperature</em>, '
        'not just its headline rating: output falls as outdoor temperature drops. Product pages in this database show the '
        'maximum output at low outdoor temperature where the manufacturer publishes it.</p>')
    qas = [
        ("What size heat pump do I need for a 3-bed house?",
         "Most three-bed UK homes need between 5 and 9 kW. A well-insulated semi often needs 5&ndash;6 kW; a draughty or "
         "solid-wall detached house can need 9 kW or more. The calculator above gives an estimate for your home."),
        ("How is heat pump size calculated?",
         "An MCS installer calculates the heat loss of every room (to BS EN 12831, as required by MCS MIS 3005-D) at your local "
         "design outdoor temperature, then adds the rooms up. The heat pump must cover that total at the design temperature."),
        ("Does a heat pump need to be as big as my boiler?",
         "No. Gas combi boilers are usually 24&ndash;35 kW because they heat hot water instantly. Most homes need a heat pump of "
         "only 5&ndash;12 kW, because it heats the house steadily and reheats a hot water cylinder in the background."),
        ("Is it bad to oversize a heat pump?",
         "Yes. An oversized heat pump switches on and off more often (short cycling), which lowers efficiency, increases wear "
         "and costs more to buy. Size to the calculated heat loss rather than adding a large margin."),
        ("Does hot water change the size I need?",
         "Usually only slightly. Hot water is stored in a cylinder and reheated on a timer, so it rarely sets the heat pump "
         "size. It does affect the cylinder size: see the <a href=\"" + B + "/cylinders/\">hot water cylinders</a> section."),
    ]
    faq_html, faq_ld = _faq_block(qas, heading="Heat pump sizing: common questions")
    html_out = (HUB_CSS + '<h2 class="sec">What size heat pump do I need?</h2>'
                '<p style="max-width:760px;line-height:1.7">Heat pump size is set by your home&rsquo;s <strong>design heat loss</strong>: '
                'the heat it loses on a cold day. It depends on floor area, insulation, glazing, draughts and where you live in the UK. '
                'As a rough guide:</p>' + sizes + example + faq_html)
    return html_out, faq_ld

def render_size_calculator_page():
    title = "Heat Pump Size Calculator: What kW Do You Need?"
    desc = ("Free UK heat pump size calculator: estimate the kW your home needs and your yearly "
            "running cost, then see matching heat pumps from the database.")
    canonical = f"{BASE_URL}/heat-pump-size-calculator/"
    SIZE_GUIDE_HTML, _size_faq_ld = size_guide_html()
    jsonld = [_size_faq_ld, {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Heat Pump Size Calculator",
        "url": canonical,
        "applicationCategory": "UtilitiesApplication",
        "operatingSystem": "Any (web browser)",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "GBP"},
        "description": desc,
        "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{BASE_URL}/"}
    }]
    body = f"""
<style>{CALC_CSS}</style>
<nav class="crumbs"><a href="{BASE_URL}/">Home</a> &rsaquo; <span>Heat Pump Size Calculator</span></nav>
<div class="dm-tabs" style="margin-top:4px"><span class="dm-tab active">Size calculator</span><a class="dm-tab" href="{BASE_URL}/heat-pump-noise-calculator/" style="text-decoration:none">Noise calculator</a></div>
<h1>Heat Pump Size Calculator</h1>
<p class="sub">Get a ballpark design heat loss (for sizing) and annual heat demand (for running costs) for a home, then see which heat pumps in the database could cover it. Start with a quick estimate, or switch to the detailed version to refine it.</p>
<p class="dm-note">For residential properties only. This is an indicative planning tool, not a substitute for a full room-by-room heat loss survey &mdash; get one from an <a href="https://mcscertified.com/product-directory/" target="_blank" rel="noopener">MCS-certified installer</a> before sizing or buying a system.</p>

<div class="dm-tabs">
  <button class="dm-tab active" id="dm-tab-simple" onclick="demandSetMode('simple')">Simple estimate</button>
  <button class="dm-tab" id="dm-tab-detailed" onclick="demandSetMode('detailed')">Detailed estimate</button>
</div>

<div id="dm-form-simple">
  <div class="dm-grid">
    <div class="dm-field">
      <label for="dm-s-floorarea">Total floor area, all storeys (m&sup2;)</label>
      <input type="number" id="dm-s-floorarea" min="20" max="1000" step="1" value="90" oninput="demandRecalc()">
      <div class="dm-hint">Total internal floor area added up across every floor of the home &mdash; the same figure as on an EPC, not just the ground-floor footprint.</div>
    </div>
    <div class="dm-field">
      <label for="dm-s-ptype">Property type</label>
      <select id="dm-s-ptype" onchange="demandRecalc()"></select>
    </div>
    <div class="dm-field">
      <label for="dm-s-ageband">Age of property</label>
      <select id="dm-s-ageband" onchange="demandRecalc()"></select>
    </div>
    <div class="dm-field">
      <label for="dm-s-insulation">Insulation upgrades</label>
      <select id="dm-s-insulation" onchange="demandRecalc()">
        <option value="asbuilt">As built for its age</option>
        <option value="upgraded">Some upgrades (loft + cavity wall insulated)</option>
        <option value="high">Well insulated (external wall insulation / near current Building Regs)</option>
      </select>
    </div>
    <div class="dm-field">
      <label for="dm-s-scop">Assumed SCOP</label>
      <input type="number" id="dm-s-scop" value="3.5" min="2" max="6" step="0.1" oninput="demandRecalc()">
      <div class="dm-hint">Seasonal efficiency of the heat pump you might install &mdash; check a model's SCOP on its product page.</div>
    </div>
    <div class="dm-field">
      <label for="dm-s-price">Electricity price (p/kWh)</label>
      <input type="number" id="dm-s-price" value="25.3" min="5" max="60" step="0.1" oninput="demandRecalc()">
      <div class="dm-hint">Defaults to the current Ofgem price cap unit rate &mdash; edit for your own tariff.</div>
    </div>
  </div>
</div>

<div id="dm-form-detailed" style="display:none">
  <div class="dm-grid">
    <div class="dm-field">
      <label for="dm-d-floorarea">Total floor area, all storeys (m&sup2;)</label>
      <input type="number" id="dm-d-floorarea" min="20" max="1000" step="1" value="90" oninput="demandRecalc()">
      <div class="dm-hint">Total internal floor area added up across every floor of the home &mdash; the same figure as on an EPC, not just the ground-floor footprint.</div>
    </div>
    <div class="dm-field">
      <label for="dm-d-ptype">Property type</label>
      <select id="dm-d-ptype" onchange="demandRecalc()"></select>
    </div>
    <div class="dm-field">
      <label for="dm-d-storeys">Number of storeys</label>
      <select id="dm-d-storeys" onchange="demandRecalc()">
        <option value="1">1 (single storey)</option>
        <option value="1.5">1.5 (dormer / chalet)</option>
        <option value="2" selected>2</option>
        <option value="3">3+</option>
      </select>
      <div class="dm-hint">Only used to split your total floor area above into per-floor wall &amp; roof area &mdash; doesn't need to be exact.</div>
    </div>
    <div class="dm-field">
      <label for="dm-d-ageband">Age of property</label>
      <select id="dm-d-ageband" onchange="demandRecalc()"></select>
    </div>
    <div class="dm-field">
      <label for="dm-d-region">UK region</label>
      <select id="dm-d-region" onchange="demandRecalc()"></select>
    </div>
    <div class="dm-field">
      <label for="dm-d-glazing">Glazing</label>
      <select id="dm-d-glazing" onchange="demandRecalc()"></select>
    </div>
    <div class="dm-field">
      <label for="dm-d-ventilation">Ventilation</label>
      <select id="dm-d-ventilation" onchange="demandRecalc()"></select>
    </div>
    <div class="dm-field">
      <label for="dm-d-internaltemp">Target indoor temp (&deg;C)</label>
      <input type="number" id="dm-d-internaltemp" min="16" max="24" step="0.5" value="21" oninput="demandRecalc()">
    </div>
    <div class="dm-field">
      <label for="dm-d-scop">Assumed SCOP</label>
      <input type="number" id="dm-d-scop" value="3.5" min="2" max="6" step="0.1" oninput="demandRecalc()">
      <div class="dm-hint">Seasonal efficiency of the heat pump you might install &mdash; check a model's SCOP on its product page.</div>
    </div>
    <div class="dm-field">
      <label for="dm-d-price">Electricity price (p/kWh)</label>
      <input type="number" id="dm-d-price" value="25.3" min="5" max="60" step="0.1" oninput="demandRecalc()">
      <div class="dm-hint">Defaults to the current Ofgem price cap unit rate &mdash; edit for your own tariff.</div>
    </div>
  </div>
  <div class="dm-check-row">
    <input type="checkbox" id="dm-d-wallupgrade" onchange="demandRecalc()"><label for="dm-d-wallupgrade">Walls insulated beyond original build (cavity fill / external wall insulation)</label>
  </div>
  <div class="dm-check-row">
    <input type="checkbox" id="dm-d-roofupgrade" onchange="demandRecalc()"><label for="dm-d-roofupgrade">Loft/roof insulation topped up to modern standard (~270mm)</label>
  </div>
  <div class="dm-assumptions" id="dm-assumptions"></div>
</div>

<div class="dm-results">
  <div class="dm-result-row">
    <div class="dm-result-block">
      <div class="dm-result-label">Design heat loss (peak)</div>
      <div class="dm-result-value" id="dm-peak-value">&mdash;</div>
      <div class="dm-result-sub" id="dm-peak-sub"></div>
    </div>
    <div class="dm-result-block">
      <div class="dm-result-label">Estimated annual heat demand</div>
      <div class="dm-result-value" id="dm-annual-value">&mdash;</div>
      <div class="dm-result-sub" id="dm-annual-sub"></div>
    </div>
    <div class="dm-result-block">
      <div class="dm-result-label">Estimated annual running cost</div>
      <div class="dm-result-value" id="dm-cost-value">&mdash;</div>
      <div class="dm-result-sub" id="dm-cost-sub"></div>
    </div>
  </div>
</div>

<h2 class="sec">Heat pumps that could cover this</h2>
<p class="sub" style="margin-bottom:4px">Residential models from the database whose rated heating capacity covers the estimated design heat loss above: up to 6 air source (ASHP) and 2 ground source (GSHP) options.</p>
<div id="dm-rec-groups"></div>

<p class="dm-note">Method: whole-dwelling fabric and ventilation heat loss following the CIBSE Domestic Heating Design Guide approach, using indicative UK regional design temperatures and degree-day data. U-values are typical defaults for the age band selected, not measured values for your actual property, and envelope areas are estimated from floor area, storeys and property shape rather than measured room-by-room. Figures exclude solar and internal gains, which in practice reduce real-world running costs somewhat. Always confirm sizing with a full MCS heat-loss survey before purchase &mdash; see our <a href="{BASE_URL}/knowledge/installation-costs/">installation costs guide</a> for what that typically involves.</p>

{SIZE_GUIDE_HTML}
<h2 class="sec">Related reading</h2>
<div class="grid">
  <a class="card" href="{BASE_URL}/knowledge/installation-costs/"><div class="m">Installation costs</div><div class="s">What a UK ASHP install actually costs, broken down</div></a>
  <a class="card" href="{BASE_URL}/knowledge/cop-scop/"><div class="m">Understanding COP &amp; SCOP</div><div class="s">How to compare running-cost efficiency between models</div></a>
  <a class="card" href="{BASE_URL}/knowledge/flow-temperature/"><div class="m">Flow temperature &amp; efficiency</div><div class="s">Why radiator sizing matters for running costs</div></a>
  <a class="card" href="{BASE_URL}/"><div class="m">Browse the full database</div><div class="s">3,000+ heat pumps with full specifications</div></a>
</div>
<script src="/demand-calc.js" defer></script>
"""
    return page(title, desc, canonical, body, jsonld, active="size-calc", og_image=get_og_image())

NOISE_CSS = """
.nc-head{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
.nc-units{display:inline-flex;border:1px solid #E3EDE8;border-radius:10px;overflow:hidden;margin:4px 0 16px}
.nc-units button{background:#fff;border:0;padding:8px 16px;font:inherit;font-size:13.5px;font-weight:600;color:#3B4D47;cursor:pointer}
.nc-units button.active{background:#0B6656;color:#fff}
.nc-card{background:#fff;border:1px solid #E3EDE8;border-radius:14px;padding:16px 18px;margin:0 0 16px}
.nc-card h2{font-size:16px;margin:0 0 10px;color:#083F35;display:flex;align-items:center;gap:6px}
.nc-row{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-end}
.nc-row .dm-field{flex:1 1 220px}
.nc-row .nc-lw{flex:0 1 190px}
.nc-search-wrap{position:relative}
.nc-search-wrap input,.nc-lw input,.nc-pos input[type=text]{width:100%;height:40px;padding:9px 12px;border:1px solid #E3EDE8;border-radius:10px;font:inherit;font-size:13.5px;box-sizing:border-box}
.nc-results{display:none;position:absolute;left:0;right:0;top:44px;z-index:20;background:#fff;border:1px solid #CFDDD7;border-radius:10px;box-shadow:0 12px 30px rgba(8,63,53,.15);max-height:330px;overflow:auto}
.nc-hit{display:flex;justify-content:space-between;gap:12px;width:100%;text-align:left;background:#fff;border:0;border-bottom:1px solid #EEF4F1;padding:9px 12px;font:inherit;font-size:13px;cursor:pointer;color:#083F35}
.nc-hit:hover{background:#E4F6EC}
.nc-hit-meta{color:#5A6A65;white-space:nowrap;font-size:12px}
.nc-hit-empty{padding:10px 12px;font-size:13px;color:#5A6A65}
.nc-picked{font-size:12.5px;color:#0B6656;margin-top:6px;min-height:1px}
.nc-q{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin-top:4px}
.nc-q label{display:block;border:1.5px solid #E3EDE8;border-radius:12px;padding:8px 10px;cursor:pointer;background:#fff;text-align:center}
.nc-q input{position:absolute;opacity:0}
.nc-q label:has(input:checked){border-color:#0B6656;background:#F2FAF6;box-shadow:0 0 0 3px rgba(34,199,154,.2)}
.nc-q svg{display:block;width:100%;height:auto;max-height:80px}
.nc-q b{display:block;font-size:13px;color:#083F35;margin-top:4px}
.nc-q span{display:block;font-size:11.5px;font-weight:400;color:#5A6A65;line-height:1.4;margin-top:2px}
.nc-pos{border:1px solid #E3EDE8;border-radius:12px;padding:12px 14px;margin:0 0 12px;background:#FBFDFC}
.nc-pos-head{display:flex;gap:10px;align-items:center;margin-bottom:8px}
.nc-pos-num{font-weight:700;color:#083F35;font-size:14px;white-space:nowrap}
.nc-pos-head input{flex:1}
.nc-pos-unit{margin-top:8px}
.nc-unit-lab{font-size:11.5px;font-weight:700;color:#109680;text-transform:uppercase;letter-spacing:.05em;margin-bottom:4px}
.nc-grid3{display:grid;grid-template-columns:120px minmax(0,1fr) minmax(0,1fr);gap:12px}
.nc-grid3 label{display:flex;align-items:center;gap:5px}
.nc-link{background:none;border:0;color:#B02A2A;font:inherit;font-size:12.5px;cursor:pointer;text-decoration:underline;white-space:nowrap}
.nc-btn{background:#fff;border:1px solid #0B6656;color:#0B6656;border-radius:10px;padding:8px 16px;font:inherit;font-size:13.5px;font-weight:600;cursor:pointer}
.nc-btn.solid{background:#0B6656;color:#fff}
.nc-pos-result{margin-top:10px}
.nc-pending{font-size:12.5px;color:#5A6A65}
.nc-verdict{display:flex;align-items:center;gap:10px;flex-wrap:wrap;border-radius:10px;padding:8px 12px}
.nc-verdict.pass{background:#E4F6EC;color:#0B6656}.nc-verdict.fail{background:#FBE6E6;color:#B02A2A}
.nc-v-num{font-size:20px;font-weight:700}.nc-v-txt{font-size:13px;font-weight:600}
.nc-v-work{margin-left:auto}
.nc-work{font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;font-variant-numeric:tabular-nums;font-size:12px;color:#3B4D47;margin:3px 0}
.nc-help{font-size:12.5px;color:#3B4D47;background:#FFF7E6;border:1px solid #F3DDB0;border-radius:8px;padding:7px 12px;margin-top:6px;line-height:1.5}
.nc-summary{background:#083F35;color:#fff;border-radius:14px;padding:16px 20px;margin:4px 0 16px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.nc-summary.pass{background:#0B6656}.nc-summary.fail{background:#8E2525}
.nc-sum-big{font-size:30px;font-weight:700;letter-spacing:-.02em;white-space:nowrap}.nc-sum-big span{font-size:15px;font-weight:600;opacity:.8}
.nc-sum-title{font-size:15px;font-weight:700}
.nc-sum-sub{font-size:12.5px;opacity:.85}
.nc-actions{display:flex;gap:10px;flex-wrap:wrap;margin:0 0 22px}
/* info icons with hover / tap tooltips */
.nc-i{position:relative;display:inline-flex;align-items:center;justify-content:center;width:17px;height:17px;border-radius:50%;background:#E4F6EC;color:#0B6656;font:700 11px/1 Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;font-style:italic;cursor:help;flex:none;vertical-align:middle;outline:none}
.nc-i:hover,.nc-i:focus{background:#0B6656;color:#fff}
.nc-i .nc-tip{display:none;position:absolute;left:50%;top:calc(100% + 8px);transform:translateX(-50%);width:max-content;max-width:min(280px,78vw);background:#083F35;color:#fff;font:400 12.5px/1.5 'Instrument Sans',system-ui,sans-serif;font-style:normal;text-align:left;padding:9px 12px;border-radius:9px;box-shadow:0 10px 26px rgba(8,63,53,.3);z-index:40;white-space:normal;text-transform:none;letter-spacing:0}
.nc-i .nc-tip::before{content:"";position:absolute;top:-5px;left:50%;margin-left:-5px;border:5px solid transparent;border-top:0;border-bottom-color:#083F35}
.nc-i:hover .nc-tip,.nc-i:focus .nc-tip{display:block}
.nc-i.r .nc-tip{left:auto;right:-8px;transform:none}.nc-i.r .nc-tip::before{left:auto;right:12px}
.nc-i.l .nc-tip{left:-8px;transform:none}.nc-i.l .nc-tip::before{left:12px}
.nc-more{border:1px solid #E3EDE8;border-radius:12px;background:#fff;padding:0 16px;margin:0 0 14px}
.nc-more summary{cursor:pointer;font-weight:600;color:#083F35;padding:12px 0;font-size:14.5px}
.nc-more p,.nc-more li{font-size:13.5px;line-height:1.6}
.nc-table{width:100%;border-collapse:collapse;font-size:12.5px;margin:6px 0 12px}
.nc-table th,.nc-table td{border:1px solid #E3EDE8;padding:6px 9px;text-align:left}
.nc-table th{background:#F6FAF8;color:#3B4D47}
.nc-print-only{display:none}
@media (max-width:760px){.nc-grid3{grid-template-columns:1fr 1fr}.nc-grid3 .dm-field:first-child{grid-column:1/-1}.nc-q{grid-template-columns:1fr}.nc-q label{display:grid;grid-template-columns:96px 1fr;grid-template-rows:auto auto;column-gap:12px;align-items:center;text-align:left}.nc-q svg{grid-row:1/3;grid-column:1}.nc-q b{grid-column:2;margin-top:0;align-self:end}.nc-q span{grid-column:2;align-self:start}.nc-v-work{margin-left:0}}
@media print{header.site,footer.site,.crumbs,.nc-actions,.nc-search-wrap,.nc-units,#cookie-banner,.nc-noprint,.nc-link,.nc-i{display:none!important}
 .nc-print-only{display:block}.nc-summary{-webkit-print-color-adjust:exact;print-color-adjust:exact}.nc-more[open],.nc-more{display:none}
 .nc-card,.nc-pos{break-inside:avoid}body{background:#fff}}
"""

def _info(text, cls=""):
    return f'<span class="nc-i{(" " + cls) if cls else ""}" tabindex="0" role="button" aria-label="More information">i<span class="nc-tip" role="tooltip">{text}</span></span>'

def _q_svg(kind):
    ground = '<rect x="0" y="78" width="160" height="6" fill="#BFD8CC"/>'
    wall = '<rect x="18" y="8" width="8" height="70" fill="#9DBFB1"/>'
    wall2 = '<rect x="136" y="8" width="8" height="70" fill="#9DBFB1"/>'
    hp = ('<rect x="{x}" y="44" width="52" height="34" rx="3" fill="#fff" stroke="#083F35" stroke-width="2"/>'
          '<circle cx="{c}" cy="61" r="11" fill="none" stroke="#109680" stroke-width="2"/>')
    if kind == 2:
        body = ground + hp.format(x=54, c=72)
    elif kind == 4:
        body = ground + wall + hp.format(x=27, c=45)
    else:
        body = ground + wall + wall2 + hp.format(x=54, c=72)
    return f'<svg viewBox="0 0 160 88" aria-hidden="true">{body}</svg>'

def _q_cards(u):
    opts = [(2, "Q2 &middot; Ground only", "Free-standing on the ground, or wall-mounted on one wall. +3 dB"),
            (4, "Q4 &middot; Ground + wall", "On the ground against one wall, or wall-mounted in the angle of two walls. +6 dB"),
            (8, "Q8 &middot; Corner", "On the ground between two walls, or wall-mounted between three walls. +9 dB")]
    return '<div class="nc-q">' + "".join(
        f'<label><input type="radio" name="nc-q-{u}" value="{q}"{" checked" if q == 4 else ""}>{_q_svg(q)}<b>{t}</b><span>{d}</span></label>'
        for q, t, d in opts) + '</div>'

_LW_TIP = ("The A-weighted <b>sound power</b> level from the product fiche, energy label or MCS product directory. "
           "Don&rsquo;t use the &ldquo;low noise&rdquo; or night-mode figure, or a sound <i>pressure</i> figure measured at a distance.")
_Q_TIP = ("Count hard surfaces within 1 m of the unit that extend at least 1 m beyond it (the ground counts, plants don&rsquo;t). "
          "<b>Q2</b>: ground only, or one wall if wall-mounted (+3 dB). <b>Q4</b>: ground + one wall, or two walls if wall-mounted (+6 dB). "
          "<b>Q8</b>: a corner, or three walls if wall-mounted (+9 dB). More than three surfaces (e.g. a lightwell) can&rsquo;t comply.")

def _unit_card(u):
    return f"""
<div class="nc-card" id="nc-unit-{u + 1}"{' style="display:none"' if u else ''}>
  <h2>Heat pump {u + 1 if u else ''}</h2>
  <div class="nc-row">
    <div class="dm-field"><label for="nc-search-{u}">Find in the database</label>
      <div class="nc-search-wrap" id="nc-search-wrap-{u}"><input type="search" id="nc-search-{u}" placeholder="Brand, model or code&hellip;" autocomplete="off"><div class="nc-results" id="nc-results-{u}"></div></div></div>
    <div class="dm-field nc-lw"><label for="nc-lw-{u}" class="nc-head">Sound power dB(A) {_info(_LW_TIP, "r")}</label>
      <input type="number" id="nc-lw-{u}" min="30" max="100" step="0.1" placeholder="e.g. 58"></div>
  </div>
  <div class="nc-picked" id="nc-picked-{u}"></div>
  <div class="dm-field" style="margin-top:12px"><label class="nc-head">Reflecting surfaces {_info(_Q_TIP, "l")}</label>
    {_q_cards(u)}</div>
</div>"""


GWP = {"R290": 3, "R32": 675, "R410A": 2088, "R-410A": 2088, "R454B": 466, "R513A": 631, "R1234ZE": 7, "R744": 1,
       "R717": 0, "R134A": 1430, "R407C": 1774, "R452B": 698, "R454C": 148, "R515B": 293, "R600A": 3,
       "R1233ZD": 1, "R1234YF": 4, "R290 (PROPANE)": 3, "CO2": 1}

def _gwp(r):
    if not r:
        return None
    k = str(r).upper().replace(" ", "").replace("-", "")
    for key, v in GWP.items():
        if key.replace("-", "").replace(" ", "") == k:
            return v
    return None

def finder_products(products):
    def _lw(p):
        ref = (p.get("noise_ref") or "").lower()
        return p.get("noise") if (p.get("noise") is not None and not re.search(r"lpa|pressure|@\s?\d|at \d|distance", ref)) else None
    out = []
    for p in products:
        k = p.get("cap_max")
        if not isinstance(k, (int, float)) or k <= 0:
            continue
        t = (p.get("hp_type") or "")[:4].upper()
        pr = p.get("price_min")
        out.append({
            "i": p["id"], "m": p.get("manufacturer"), "n": p.get("model"), "c": p.get("product_code"),
            "t": t, "a": p.get("type"), "r": p.get("refrigerant"), "k": k,
            "s": p["scop"] if (p.get("scop") is not None and str(p.get("scop_cond") or "").upper() in ("W35", "B0/W35", "W10/W35")) else None,
            "p": p["cop"] if (p.get("cop") is not None and str(p.get("cop_cond") or "").upper() in ("A7/W35", "B0/W35", "W10/W35")) else None,
            "lw": _lw(p), "w": p.get("weight"), "f": p.get("flow_temp_max"), "o": p.get("op_temp_min"),
            "pk": round(pr / k, 1) if isinstance(pr, (int, float)) and pr > 0 else None,
            "g": _gwp(p.get("refrigerant")), "u": p["_slug"]})
    return out

FINDER_CSS = """
.fd-card{background:#fff;border:1px solid #E3EDE8;border-radius:14px;padding:18px 20px;margin:0 0 18px}
.fd-card h2{font-size:17px;margin:0 0 12px}
.fd-row{display:flex;flex-wrap:wrap;gap:14px;align-items:flex-end}
.fd-row label{display:flex;flex-direction:column;font-size:13px;color:#3B4D47;gap:5px}
.fd-row select,.fd-row input[type=number]{font:inherit;font-size:14px;padding:8px 10px;border:1px solid #CFDDD7;border-radius:8px;min-width:130px;background:#fff}
.fd-crit{display:flex;flex-wrap:wrap;gap:8px}
.fd-crit button{font:inherit;font-size:13px;font-weight:600;padding:8px 14px;border-radius:20px;border:1px solid #CFDDD7;background:#fff;color:#3B4D47;cursor:pointer}
.fd-crit button.on{background:#0B6656;border-color:#0B6656;color:#fff}
.fd-crit button:disabled{opacity:.45;cursor:not-allowed}
.fd-weights{margin-top:14px;display:grid;gap:10px}
.fd-w{display:grid;grid-template-columns:170px 1fr 52px;gap:12px;align-items:center;font-size:14px}
.fd-w input{width:100%;accent-color:#0B6656}
.fd-w .pct{font-weight:700;color:#0B6656;text-align:right}
.fd-hint{font-size:12.5px;color:#5A6A65;margin:8px 0 0}
.fd-res table{width:100%;border-collapse:collapse;font-size:14px}
.fd-res th,.fd-res td{padding:9px 8px;border-bottom:1px solid #EEF4F1;text-align:left;vertical-align:middle}
.fd-res th{font-size:12px;text-transform:uppercase;letter-spacing:.03em;color:#5A6A65}
.fd-rank{font-weight:700;color:#083F35;width:28px}
.fd-score{min-width:120px}
.fd-bar{height:8px;background:#E3EDE8;border-radius:5px;overflow:hidden;margin-top:4px}
.fd-bar i{display:block;height:100%;background:#22C79A}
.fd-meta{font-size:13px;color:#5A6A65;margin:0 0 10px}
.fd-empty{padding:24px 0;color:#5A6A65}
@media(max-width:640px){.fd-w{grid-template-columns:1fr 1fr 44px}.fd-hide-sm{display:none}}
"""

FINDER_JS = """
(function(){
var C=[
 {id:'s',label:'SCOP',unit:'',hi:true,fmt:function(v){return v.toFixed(2)},tip:'Seasonal efficiency at 35 °C flow'},
 {id:'p',label:'COP',unit:'',hi:true,fmt:function(v){return v.toFixed(2)},tip:'Efficiency at A7/W35 (or B0/W35)'},
 {id:'lw',label:'Quietness',unit:' dB(A)',hi:false,fmt:function(v){return v.toFixed(0)},tip:'Lower sound power scores higher'},
 {id:'w',label:'Lightness',unit:' kg',hi:false,fmt:function(v){return v.toFixed(0)},tip:'Lower weight scores higher'},
 {id:'f',label:'Max flow temp',unit:' °C',hi:true,fmt:function(v){return v.toFixed(0)},tip:'Higher suits radiators'},
 {id:'o',label:'Cold operation',unit:' °C',hi:false,fmt:function(v){return v.toFixed(0)},tip:'Lowest outdoor temperature it runs at'},
 {id:'pk',label:'Price per kW',unit:' £/kW',hi:false,fmt:function(v){return '£'+v.toFixed(0)},tip:'UK retailer price, unit only'},
 {id:'g',label:'Low-GWP refrigerant',unit:'',hi:false,fmt:function(v){return v},tip:'Refrigerant global warming potential'}];
var MAX=4,D=[],sel=['s','lw','f'],wt={s:3,lw:3,pk:3,p:3,w:3,f:3,o:3,g:3};
function $(id){return document.getElementById(id)}
function readHash(){try{var h=decodeURIComponent(location.hash.slice(1));if(!h)return;var q={};h.split('&').forEach(function(x){var a=x.split('=');q[a[0]]=a[1]});
 if(q.c){sel=q.c.split(',').filter(function(c){return C.some(function(x){return x.id===c})}).slice(0,MAX);}
 if(q.w){q.w.split(',').forEach(function(v,i){if(sel[i])wt[sel[i]]=Math.max(1,Math.min(5,+v||3))})}
 ['type','app','kmin','kmax'].forEach(function(k){if(q[k]!=null&&$('fd-'+k))$('fd-'+k).value=q[k]})}catch(e){}}
function writeHash(){var h='c='+sel.join(',')+'&w='+sel.map(function(c){return wt[c]}).join(',')+'&type='+$('fd-type').value+'&app='+$('fd-app').value+'&kmin='+$('fd-kmin').value+'&kmax='+$('fd-kmax').value;history.replaceState(null,'','#'+h)}
function drawCrit(){var b=$('fd-crit');b.innerHTML='';C.forEach(function(c){var x=document.createElement('button');x.type='button';x.textContent=c.label;x.title=c.tip;
 var on=sel.indexOf(c.id)>=0;if(on)x.className='on';if(!on&&sel.length>=MAX)x.disabled=true;
 x.onclick=function(){var i=sel.indexOf(c.id);if(i>=0){if(sel.length>1)sel.splice(i,1)}else if(sel.length<MAX)sel.push(c.id);drawCrit();drawW();run()};b.appendChild(x)});
 $('fd-count').textContent=sel.length+' of '+MAX+' selected'}
function drawW(){var w=$('fd-weights');w.innerHTML='';var tot=sel.reduce(function(a,c){return a+wt[c]},0);
 sel.forEach(function(id){var c=C.filter(function(x){return x.id===id})[0];var r=document.createElement('div');r.className='fd-w';
  r.innerHTML='<span>'+c.label+'</span><input type="range" min="1" max="5" step="1" value="'+wt[id]+'" aria-label="Weight for '+c.label+'"><span class="pct">'+Math.round(wt[id]/tot*100)+'%</span>';
  r.querySelector('input').oninput=function(e){wt[id]=+e.target.value;drawW();run()};w.appendChild(r)})}
function pct(a,q){var i=(a.length-1)*q,lo=Math.floor(i),hi=Math.ceil(i);return a[lo]+(a[hi]-a[lo])*(i-lo)}
function run(){writeHash();var type=$('fd-type').value,app=$('fd-app').value,kmin=parseFloat($('fd-kmin').value)||0,kmax=parseFloat($('fd-kmax').value)||1e9;
 var base=D.filter(function(p){return (type==='ANY'||p.t===type)&&(app==='Any'||p.a===app)&&p.k>=kmin&&p.k<=kmax});
 var pool=base.filter(function(p){return sel.every(function(c){return typeof p[c]==='number'})});
 var res=$('fd-results');
 if(pool.length<3){res.innerHTML='<p class="fd-empty">Only '+pool.length+' of '+base.length+' heat pumps in this range publish all the selected figures. Try fewer criteria or a wider capacity range.</p>';return}
 var rng={};sel.forEach(function(c){var v=pool.map(function(p){return p[c]}).sort(function(a,b){return a-b});rng[c]=[pct(v,.05),pct(v,.95)]});
 var tot=sel.reduce(function(a,c){return a+wt[c]},0);
 pool.forEach(function(p){var s=0;sel.forEach(function(id){var c=C.filter(function(x){return x.id===id})[0];var lo=rng[id][0],hi=rng[id][1];var n=hi>lo?(p[id]-lo)/(hi-lo):1;n=Math.max(0,Math.min(1,n));if(!c.hi)n=1-n;s+=n*wt[id]});p._s=s/tot*100});
 pool.sort(function(a,b){return b._s-a._s||b.k-a.k});
 var top=pool.slice(0,10);
 var head='<tr><th>#</th><th>Heat pump</th><th class="fd-hide-sm">Output</th>'+sel.map(function(id){return '<th>'+C.filter(function(x){return x.id===id})[0].label+'</th>'}).join('')+'<th>Score</th></tr>';
 var rows=top.map(function(p,i){return '<tr><td class="fd-rank">'+(i+1)+'</td><td><a href="/products/'+p.u+'/">'+esc(p.m+' '+p.n)+'</a>'+(p.c?'<div style="font-size:12px;color:#5A6A65">'+esc(p.c)+'</div>':'')+'</td><td class="fd-hide-sm">'+p.k+' kW</td>'+
  sel.map(function(id){var c=C.filter(function(x){return x.id===id})[0];var v=p[id];return '<td>'+(id==='g'?esc(p.r||'')+' <span style="color:#5A6A65;font-size:12px">('+v+')</span>':c.fmt(v)+(id==='pk'?'':c.unit))+'</td>'}).join('')+
  '<td class="fd-score"><b>'+p._s.toFixed(0)+'</b>/100<div class="fd-bar"><i style="width:'+p._s.toFixed(0)+'%"></i></div></td></tr>'}).join('');
 res.innerHTML='<p class="fd-meta">Top 10 of <b>'+pool.length+'</b> heat pumps that publish all selected figures ('+(base.length-pool.length)+' others in this range left out for missing data).</p><div style="overflow-x:auto"><table>'+head+rows+'</table></div>';
 if(window.gtag)try{gtag('event','finder_run',{criteria:sel.join(','),pool:pool.length})}catch(e){}}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
readHash();drawCrit();drawW();
['fd-type','fd-app','fd-kmin','fd-kmax'].forEach(function(id){$(id).addEventListener('input',run)});
$('fd-reset').onclick=function(){sel=['s','lw','f'];C.forEach(function(c){wt[c.id]=3});$('fd-type').value='ASHP';$('fd-app').value='Residential';$('fd-kmin').value=4;$('fd-kmax').value=16;drawCrit();drawW();run()};
fetch('/finder-products.json').then(function(r){return r.json()}).then(function(d){D=d;run()}).catch(function(){$('fd-results').innerHTML='<p class="fd-empty">Could not load product data.</p>'});
})();
"""

def render_finder_page(n_products):
    title = "Heat Pump Finder: Build Your Own Top 10 Ranking"
    desc = ("Rank heat pumps your way: pick up to four priorities such as SCOP, noise, weight or price, "
            f"weight them, set a capacity range and get a top 10 from {n_products:,} models.")
    canonical = f"{BASE_URL}/heat-pump-finder/"
    jsonld = [{"@context": "https://schema.org", "@type": "WebApplication", "name": "Heat Pump Finder",
               "url": canonical, "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any (web browser)",
               "offers": {"@type": "Offer", "price": "0", "priceCurrency": "GBP"}, "description": desc,
               "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{BASE_URL}/"}},
              breadcrumb_jsonld([("Home", f"{BASE_URL}/"), ("Best Heat Pumps", f"{BASE_URL}/best/"), ("Heat Pump Finder", None)], canonical)]
    how = ("Each heat pump is scored 0&ndash;10 on every criterion you pick, scaled between the 5th and 95th percentile of the "
           "heat pumps in your filtered range (so one extreme model can&rsquo;t distort the scale). Lower is better for noise, "
           "weight, cold operation, price and GWP. Scores are combined using your weights into a total out of 100. Only heat "
           "pumps that publish every selected figure are ranked. SCOP is taken at 35&nbsp;&deg;C flow and COP at A7/W35 so models "
           "are compared at the same conditions.")
    body = f"""
<style>{FINDER_CSS}</style>
{crumbs([("Home", f"{BASE_URL}/"), ("Best Heat Pumps", f"{BASE_URL}/best/"), ("Heat Pump Finder", None)])}
<h1>Heat Pump Finder: Build Your Own Top 10</h1>
<p class="sub">Choose what matters to you, weight it, and we&rsquo;ll rank {n_products:,} heat pumps on their published specifications. Free and independent.</p>
<div class="fd-card">
 <h2>1. What are you looking for?</h2>
 <div class="fd-row">
  <label>Heat pump type<select id="fd-type"><option value="ASHP">Air source</option><option value="GSHP">Ground source</option><option value="WSHP">Water source</option><option value="ANY">Any</option></select></label>
  <label>Application<select id="fd-app"><option value="Residential">Residential</option><option value="Commercial">Commercial</option><option value="Any">Any</option></select></label>
  <label>Min output (kW)<input type="number" id="fd-kmin" value="4" min="0" step="0.5"></label>
  <label>Max output (kW)<input type="number" id="fd-kmax" value="16" min="0" step="0.5"></label>
 </div>
 <p class="fd-hint">Output is the maximum heating capacity. Not sure what size you need? Try the <a href="{BASE_URL}/heat-pump-size-calculator/">size calculator</a>.</p>
</div>
<div class="fd-card">
 <h2>2. Pick up to four priorities <span id="fd-count" style="font-size:13px;font-weight:500;color:#5A6A65;margin-left:6px"></span></h2>
 <div class="fd-crit" id="fd-crit"></div>
 <h2 style="margin-top:18px">3. Weight them</h2>
 <div class="fd-weights" id="fd-weights"></div>
 <p class="fd-hint">Slide right to make a priority count for more. Percentages show each one&rsquo;s share of the final score. <button type="button" id="fd-reset" style="font:inherit;font-size:12.5px;background:none;border:0;color:#0B6656;text-decoration:underline;cursor:pointer;padding:0">Reset</button></p>
</div>
<div class="fd-card fd-res">
 <h2>Your top 10</h2>
 <div id="fd-results" aria-live="polite"><p class="fd-empty">Loading products&hellip;</p></div>
</div>
<details class="hub-faq-item" style="margin:8px 0 20px"><summary style="cursor:pointer;font-weight:600">How is the score calculated?</summary><p>{how}</p></details>
<p>Prefer our fixed rankings? See the <a href="{BASE_URL}/best/">best heat pumps of the year</a>, or check a shortlist against the <a href="{BASE_URL}/heat-pump-noise-calculator/">37&nbsp;dB noise limit</a>.</p>
<script>{FINDER_JS}</script>
"""
    return page(title, desc, canonical, body, jsonld, active="finder", og_image=get_og_image())

SMART_TARIFF_CSS = """
.st-card{background:#fff;border:1px solid #E3EDE8;border-radius:14px;padding:18px 20px;margin:0 0 18px}
.st-card h2{font-size:18px;margin:0 0 12px}
.st-card h3{font-size:16px;margin:0 0 10px}
.st-types{display:grid;grid-template-columns:repeat(auto-fill,minmax(270px,1fr));gap:14px;margin:14px 0 22px}
.st-type{background:#fff;border:1px solid #E3EDE8;border-radius:12px;padding:14px 16px}
.st-type h3{font-size:15px;margin:0 0 4px}
.st-type p{font-size:13.5px;line-height:1.55;margin:8px 0 0;color:#3B4D47}
.st-tag{display:inline-block;font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.04em;border-radius:10px;padding:2px 8px;background:#DDF3E8;color:#0B6656}
.st-rib{display:grid;grid-template-columns:repeat(48,1fr);height:16px;border-radius:5px;overflow:hidden;margin-top:10px}
.st-rib i{display:block}
.st-rib-ax{display:flex;justify-content:space-between;font-size:10.5px;color:#5A6A65;margin-top:2px}
.st-key{display:flex;flex-wrap:wrap;gap:14px;font-size:12.5px;color:#3B4D47;margin:6px 0 0}
.st-key i{display:inline-block;width:12px;height:12px;border-radius:3px;vertical-align:-2px;margin-right:5px}
.st-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px 16px}
.st-grid label,.st-edit label{display:flex;flex-direction:column;font-size:13px;color:#3B4D47;gap:5px}
.st-grid input[type=number],.st-grid input[type=text],.st-grid select,.st-edit input{font:inherit;font-size:14px;padding:8px 10px;border:1px solid #CFDDD7;border-radius:8px;background:#fff;min-width:0}
.st-radio{display:flex;gap:18px;flex-wrap:wrap;font-size:14px;margin:0 0 12px}
.st-check{display:flex;align-items:center;gap:8px;font-size:14px;font-weight:600;color:#083F35;margin:14px 0 8px}
.st-check input{accent-color:#0B6656;width:16px;height:16px}
.st-range{display:grid;grid-template-columns:1fr 52px;gap:10px;align-items:center}
.st-range input{accent-color:#0B6656}
.st-hint{font-size:12.5px;color:#5A6A65;margin:8px 0 0;line-height:1.5}
.st-eff{font-size:13px;color:#083F35;margin-top:8px}
.st-tab{width:100%;border-collapse:collapse;font-size:14px}
.st-tab th,.st-tab td{padding:10px 8px;border-bottom:1px solid #EEF4F1;text-align:left;vertical-align:top}
.st-tab th{font-size:11.5px;text-transform:uppercase;letter-spacing:.03em;color:#5A6A65}
.st-tab tr[data-id]{cursor:pointer}
.st-tab tr[data-id]:hover td{background:#F6FAF8}
.st-tab tr.on td{background:#EAF6F1}
.st-tab .st-r{text-align:right;white-space:nowrap}
.st-eg{font-size:12px;color:#5A6A65;font-weight:400}
.st-best{font-size:10.5px;font-weight:700;text-transform:uppercase;background:#0B6656;color:#fff;border-radius:9px;padding:2px 7px;margin-left:4px;vertical-align:1px}
.st-bar{height:6px;background:#E3EDE8;border-radius:4px;overflow:hidden;margin-top:6px;max-width:260px}
.st-bar i{display:block;height:100%;background:#22C79A}
.st-save{color:#0B6656;font-weight:700}.st-more{color:#A33A2B;font-weight:700}
.st-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.st-kpi{border:1px solid #E3EDE8;border-radius:12px;padding:12px 14px;display:flex;flex-direction:column;gap:3px}
.st-kpi span{font-size:12.5px;color:#5A6A65}.st-kpi b{font-size:22px;color:#083F35}.st-kpi em{font-style:normal;font-size:12px;color:#5A6A65}
.st-kpi-g{background:#EAF6F1;border-color:#BFE7D8}
.st-edit{display:flex;flex-wrap:wrap;gap:10px 14px;align-items:flex-end;margin-top:14px}
.st-edit input{width:120px}
.st-edit button{font:inherit;font-size:13px;background:none;border:1px solid #CFDDD7;border-radius:8px;padding:8px 12px;cursor:pointer;color:#0B6656}
.st-svg{width:100%;height:auto;margin-top:14px;display:block}
.st-leg{display:flex;flex-wrap:wrap;gap:14px;font-size:12px;color:#3B4D47;margin-top:4px}
.st-leg i{display:inline-block;width:12px;height:10px;border-radius:2px;margin-right:5px;vertical-align:0}
.st-list{font-size:14px;line-height:1.65;padding-left:20px}
.st-list li{margin:0 0 8px}
.st-tt{width:100%;border-collapse:collapse;font-size:13.5px;margin:10px 0}
.st-tt th,.st-tt td{padding:9px 8px;border-bottom:1px solid #EEF4F1;text-align:left;vertical-align:top}
.st-tt th{font-size:11.5px;text-transform:uppercase;letter-spacing:.03em;color:#5A6A65}
.st-scroll{overflow-x:auto}
@media(max-width:640px){.st-tab .st-hide{display:none}.st-tab th,.st-tab td{padding:9px 5px}.st-edit input{width:100px}}
"""

SMART_TARIFF_FAQ = [
    ("Do I need a smart meter for a heat pump tariff?",
     "Yes. Every time-of-use tariff needs a smart meter that sends half-hourly readings to your supplier, otherwise it can&rsquo;t tell when you used the electricity. Smart meters are free from your supplier."),
    ("Does my heat pump need to have been installed by the supplier?",
     "Usually not. Most heat pump tariffs accept any working heat pump, whoever installed it. Some suppliers ask for evidence, such as an MCS certificate or a photo of the unit. EV tariffs are different: they need an eligible car or charger."),
    ("Will shifting my heating make my heat pump less efficient?",
     "A little. Pre-heating the house before a peak means running slightly warmer, and every extra degree of flow temperature costs roughly 2&ndash;3% of efficiency. A small boost of 1&ndash;2&nbsp;&deg;C is normally well worth it when the cheap rate is half price. Big boosts usually aren&rsquo;t. The calculator includes this as the &ldquo;shifting penalty&rdquo;."),
    ("Which tariff is best for a heat pump?",
     "It depends on how much of your use you can move, and when. Tariffs with an afternoon window suit heat pumps because the air is warmest then, so efficiency is highest. Tariffs with a 4&ndash;7pm peak reward homes that can coast through the evening. If you can&rsquo;t shift anything, a flat or discount-window tariff with no peak is the safer choice. Put your own numbers into the calculator above."),
    ("Is a smart tariff worth it without a battery?",
     "Often, yes. A house is itself a heat store and a hot water cylinder is a ready-made thermal battery. Scheduling the cylinder reheat into a cheap window alone can save money without any change to comfort. A home battery widens the gap further because it lets the whole house run on the cheap rate."),
    ("How often do these rates change?",
     "Most variable smart tariffs move with the Ofgem price cap every three months. Dynamic tariffs change every half hour. The next cap announcement is due on 25 November 2026 for January to March 2027."),
]

def render_smart_tariffs_page():
    url = f"{BASE_URL}/knowledge/smart-tariffs/"
    title = "Smart Tariffs for Heat Pumps: Running Cost Calculator"
    desc = ("How UK smart and time-of-use tariffs work with an air source heat pump, which suit you, "
            "and a free calculator to compare annual running costs.")
    crumb_items = [("Home", f"{BASE_URL}/"), ("Smart Tariffs for Heat Pumps", None)]
    faq_html = "".join(f'<div class="hub-faq-item"><h3>{q}</h3><p>{a}</p></div>' for q, a in SMART_TARIFF_FAQ)
    def _plain(s):
        return html.unescape(re.sub(r"<[^>]+>", "", s))
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage",
              "mainEntity": [{"@type": "Question", "name": _plain(q), "acceptedAnswer": {"@type": "Answer", "text": _plain(a)}} for q, a in SMART_TARIFF_FAQ]}
    article_ld = {"@context": "https://schema.org", "@type": "Article", "headline": "Smart tariffs for heat pumps",
                  "description": desc, "url": url, "dateModified": "2026-11-02",
                  "publisher": {"@type": "Organization", "name": SITE_NAME, "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/images/brand/logo-512.png"}},
                  "mainEntityOfPage": url}
    app_ld = {"@context": "https://schema.org", "@type": "WebApplication", "name": "Heat pump smart tariff calculator",
              "url": url + "#calculator", "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any (web browser)",
              "offers": {"@type": "Offer", "price": "0", "priceCurrency": "GBP"}}
    types = [
        ("flat", "Flat rate", "Standard variable or fixed", "One price all day, every day. The Ofgem price cap sets the maximum for standard variable tariffs. Simple, but there&rsquo;s nothing to gain from timing your heating."),
        ("e7", "Two-rate", "Economy 7 / Economy 10", "Older tariffs with a cheaper night rate and a dearer day rate. They were designed for storage heaters. A heat pump runs most of the day, so the higher day rate often outweighs the cheap nights."),
        ("cosy", "Heat pump tariff", "Fixed cheap windows", "Built for heat pumps, with set cheap periods every day, often including an afternoon slot. Some also have a 4&ndash;7pm peak that costs more than the standard rate. Others have no peak at all."),
        ("ev", "EV tariff", "Long overnight window", "A very cheap 5&ndash;7 hour overnight rate for the whole home, but you need an eligible electric car or charger. Worth comparing if you have an EV and a heat pump."),
        ("agile", "Dynamic tariff", "Half-hourly prices", "Prices follow the wholesale market and change every half hour, published a day ahead. Overnight and windy, sunny periods can be very cheap, and occasionally prices go below zero. The 4&ndash;7pm peak is expensive. Best with automation."),
    ]
    types_html = "".join(
        f'<div class="st-type"><span class="st-tag">{tag}</span><h3 style="margin-top:8px">{name}</h3>'
        f'<div data-rib="{rid}"></div><p>{txt}</p></div>' for rid, tag, name, txt in types)
    tariffs = [
        ("Cosy Octopus", "Octopus Energy", "04:00&ndash;07:00, 13:00&ndash;16:00, 22:00&ndash;00:00, about 51% below the day rate", "16:00&ndash;19:00, about 50% above the day rate", "Heat pump, electric boiler or electric radiators", "https://octopus.energy/smart/cosy-octopus/"),
        ("Heat Pump Tracker", "EDF", "04:00&ndash;07:00 and 13:00&ndash;16:00, 10p/kWh below the standard rate", "None", "Any heat pump", "https://www.moneysupermarket.com/gas-and-electricity/heat-pump-tariffs/"),
        ("Heat pump tariff", "British Gas", "Half price 00:00&ndash;07:00 and 13:00&ndash;16:00, paid back as a weekly credit", "None", "Heat pump; rates by postcode quote", "https://www.moneysupermarket.com/gas-and-electricity/heat-pump-tariffs/"),
        ("Next Pumped", "E.ON Next", "Super off-peak 22:00&ndash;06:00; off-peak 06:00&ndash;16:00 and 19:00&ndash;22:00", "16:00&ndash;19:00", "Heat pump", "https://www.eonnext.com/air-source-heat-pumps/guides/time-of-use-tariffs-for-heat-pumps"),
        ("Heat Pump Saver", "ScottishPower", "14p/kWh 11:00&ndash;16:00 every day", "None", "Heat pump, monthly Direct Debit", "https://www.scottishpower.co.uk/heat-pump-tariff"),
        ("Intelligent Octopus Go", "Octopus Energy", "23:30&ndash;05:30 for the whole home, plus smart-charging slots", "None", "Eligible EV or charger", "https://octopus.energy/smart/intelligent-octopus-go/"),
        ("Agile Octopus", "Octopus Energy", "Changes every half hour; cheapest overnight and at windy or sunny times", "Usually 16:00&ndash;19:00", "Smart meter only", "https://octopus.energy/smart/agile/"),
    ]
    tt = "".join(f'<tr><td><b>{n}</b><div class="st-eg">{s}</div></td><td>{c}</td><td>{p}</td><td>{e}</td>'
                 f'<td><a href="{u}" rel="nofollow noopener" target="_blank">Details</a></td></tr>' for n, s, c, p, e, u in tariffs)
    body = f"""
<style>{SMART_TARIFF_CSS}</style>
{crumbs(crumb_items)}
<h1>Smart Tariffs for Heat Pumps</h1>
<p class="sub">How time-of-use electricity tariffs work, which types suit an air source heat pump, and what they could mean for your running costs.</p>
<p>A heat pump uses most of a home&rsquo;s electricity, so <em>when</em> it runs matters as much as how efficient it is. Smart tariffs charge less at quieter times of day. A heat pump can take advantage of that because a house holds its warmth for hours and a hot water cylinder can be heated in advance. This guide explains the main tariff types, how to set a heat pump up to use them, and includes a <a href="#calculator">calculator</a> so you can test the numbers for your home.</p>

<h2>Types of smart tariff</h2>
<p>All smart tariffs need a smart meter that records half-hourly readings. The coloured strip on each card shows a typical day, from midnight to midnight.</p>
<div class="st-key"><span><i style="background:#22C79A"></i>Cheapest</span><span><i style="background:#7FD1B2"></i>Cheaper</span><span><i style="background:#E4E7EA;box-shadow:inset 0 0 0 1px #C9CED2"></i>Standard</span><span><i style="background:#F6D38A"></i>Dearer</span><span><i style="background:#E8836B"></i>Peak</span></div>
<div class="st-types">{types_html}</div>

<h2>How a heat pump works with a smart tariff</h2>
<ul class="st-list">
<li><b>Your home is a heat store.</b> Heat pumps run best low and slow. Raising the room temperature by a degree or two in a cheap window lets the house coast through the dearer hours that follow. Well-insulated homes and underfloor heating screeds hold heat longest.</li>
<li><b>Your cylinder is a thermal battery.</b> Hot water is often 15&ndash;25% of a heat pump&rsquo;s electricity. Scheduling the daily reheat into a cheap window is the easiest saving, with no change to comfort.</li>
<li><b>Afternoons are a bonus.</b> Efficiency (COP) rises by roughly 2&ndash;3% for every degree warmer it is outside, so a 1&ndash;4pm window gets cheaper electricity <em>and</em> more heat per kWh.</li>
<li><b>Mind the peak.</b> Some tariffs charge 40p/kWh or more from 4&ndash;7pm. Turning the heating down during the peak saves money, but turning it right off can make the house cold and the catch-up costly. A modest setback usually works best.</li>
<li><b>Don&rsquo;t overdo the boost.</b> Pre-heating means running at a higher flow temperature, which lowers efficiency (see <a href="{BASE_URL}/knowledge/flow-temperature/">flow temperature &amp; efficiency</a>). Small, regular boosts beat one big one.</li>
<li><b>Controls do the work.</b> Most heat pump controllers allow time-based setpoints and separate hot water schedules. Some apps and smart controls can follow tariff windows automatically. Keep weather compensation on so the heat pump still runs at the lowest flow temperature it can.</li>
<li><b>Batteries and solar change the maths.</b> A home battery can be charged in the cheap window and run the heat pump through the peak. Solar panels can cover daytime running in spring and autumn.</li>
</ul>

<h2>UK heat pump and smart tariffs, November 2026</h2>
<p>Times and structures as published by each supplier or reported by comparison sites. Rates depend on your region and change, usually every quarter, so always get a quote for your postcode. OVO&rsquo;s Heat Pump Plus has closed to new customers. Ofgem&rsquo;s price cap for 1 October to 31 December 2026 is 26.32p/kWh for electricity, with a 54.83p daily standing charge (averages). VAT has been removed from electricity bills from 1 October 2026 to 31 March 2027.</p>
<div class="st-scroll"><table class="st-tt"><thead><tr><th>Tariff</th><th>Cheaper periods</th><th>Peak</th><th>Who can join</th><th></th></tr></thead><tbody>{tt}</tbody></table></div>

<h2 id="calculator" style="scroll-margin-top:80px">Heat pump running cost calculator</h2>
<p>Change the inputs to see an estimated annual cost on each tariff type. Click a tariff to see its daily profile and enter your own rates.</p>
<div id="st-inputs">
<div class="st-card">
 <h3>1. Your heat demand</h3>
 <div class="st-radio"><label><input type="radio" name="st-mode" id="st-mode-gas" checked> From my gas bill</label><label><input type="radio" name="st-mode" id="st-mode-heat"> I know my heat demand</label></div>
 <div class="st-grid" id="st-gasbox">
  <label>Annual gas use (kWh)<input type="number" id="st-gas" value="11500" min="0" step="100"></label>
  <label>Current boiler efficiency (%)<input type="number" id="st-eff" value="85" min="50" max="100" step="1"></label>
  <label>Share used for hot water (%)<input type="number" id="st-dhwpct" value="20" min="0" max="60" step="1"></label>
 </div>
 <div class="st-grid" id="st-heatbox" style="display:none">
  <label>Space heating (kWh of heat a year)<input type="number" id="st-heat" value="8000" min="0" step="100"></label>
  <label>Hot water (kWh of heat a year)<input type="number" id="st-dhwkwh" value="2000" min="0" step="100"></label>
 </div>
 <p class="st-hint">Your annual gas use is on your bill or supplier app. A heat-loss survey or our <a href="{BASE_URL}/heat-pump-size-calculator/">size calculator</a> gives heat demand directly.</p>
</div>
<div class="st-card">
 <h3>2. Your heat pump</h3>
 <div class="st-grid">
  <label style="grid-column:1/-1">Pick a heat pump from the database (optional)<input type="text" id="st-prod" list="st-plist" placeholder="Start typing a brand or model&hellip;" autocomplete="off"><datalist id="st-plist"></datalist><span class="st-hint" id="st-prod-note" style="margin:0"></span></label>
  <label>SCOP at 35&nbsp;&deg;C (datasheet)<input type="number" id="st-scop" value="4.4" min="1.5" max="7" step="0.05"></label>
  <label>Your flow temperature<select id="st-flow"><option value="35">35&nbsp;&deg;C (underfloor)</option><option value="45" selected>45&nbsp;&deg;C (large radiators)</option><option value="50">50&nbsp;&deg;C</option><option value="55">55&nbsp;&deg;C (standard radiators)</option></select></label>
  <label>Hot water efficiency (COP)<input type="number" id="st-dcop" value="2.8" min="1" max="5" step="0.05"></label>
 </div>
 <p class="st-eff">Effective space-heating efficiency: <b id="st-eff-scop">&ndash;</b></p>
</div>
<div class="st-card">
 <h3>3. How you&rsquo;ll run it</h3>
 <label class="st-check"><input type="checkbox" id="st-shift-on" checked> Shift heating into cheap periods</label>
 <div class="st-grid">
  <label>Share of heating moved out of dearer hours<div class="st-range"><input type="range" id="st-shift" min="0" max="80" step="5" value="30"><b id="st-shift-v">30%</b></div></label>
  <label>Shifting penalty (% extra heat)<input type="number" id="st-pen" value="5" min="0" max="30" step="1"></label>
 </div>
 <p class="st-hint">Heat is moved from the most expensive half hours first. The penalty covers the extra losses and lower efficiency from pre-heating. On cold days a short window can&rsquo;t take all the load, so keep this realistic.</p>
 <label class="st-check"><input type="checkbox" id="st-dhw-cheap" checked> Heat hot water in the cheapest 2 hours</label>
 <p class="st-hint" style="margin-top:0">Untick to use a typical timer (05:30 and 17:30).</p>
 <label class="st-check"><input type="checkbox" id="st-diurnal" checked> Allow for warmer afternoons</label>
 <div class="st-grid"><label>Day/night temperature swing (&deg;C)<input type="number" id="st-swing" value="5" min="0" max="12" step="1"></label></div>
 <label class="st-check"><input type="checkbox" id="st-house-on" checked> Include the rest of the home&rsquo;s electricity</label>
 <div class="st-grid"><label>Other electricity use (kWh a year)<input type="number" id="st-house" value="2700" min="0" step="100"></label></div>
</div>
<details class="st-card"><summary style="cursor:pointer;font-weight:600">Gas comparison rates</summary>
 <div class="st-grid" style="margin-top:12px">
  <label>Gas unit rate (p/kWh)<input type="number" id="st-gasrate" value="7.97" min="0" step="0.01"></label>
  <label>Gas standing charge (p/day)<input type="number" id="st-gassc" value="29.68" min="0" step="0.01"></label>
 </div>
 <p class="st-hint">Defaults are Ofgem price cap averages for October&ndash;December 2026.</p>
</details>
</div>
<div class="st-card">
 <h3>Estimated annual cost by tariff</h3>
 <div class="st-scroll" id="st-results" aria-live="polite"><p class="st-hint">Calculating&hellip;</p></div>
 <p class="st-hint">Total bill = heat pump + rest of home + electricity standing charge. Click a row to view it below.</p>
</div>
<div class="st-card" id="st-detail"></div>
<div class="st-card">
 <h3>Compared with a gas boiler</h3>
 <div class="st-kpis" id="st-gas-out"></div>
 <p class="st-hint">Heating and hot water only. Your electricity standing charge is paid either way, so it&rsquo;s left out of this comparison. The gas standing charge is only saved if you cap the gas supply.</p>
</div>
<details class="hub-faq-item st-card"><summary style="cursor:pointer;font-weight:600">Method and assumptions</summary>
<p>The day is split into 48 half hours. Space heating follows outdoor temperature, which is coldest before dawn and warmest mid-afternoon. Efficiency rises 2.5% per degree, scaled so the yearly average equals your effective SCOP. Effective SCOP is the 35&nbsp;&deg;C datasheet figure reduced for higher flow temperatures (45&nbsp;&deg;C &times;0.85, 50&nbsp;&deg;C &times;0.79, 55&nbsp;&deg;C &times;0.73). When shifting is on, the chosen share of heating is taken from the most expensive half hours and added to the cheapest periods, plus the shifting penalty. Dynamic tariffs use an illustrative winter price shape scaled to your average and treat the cheapest six hours as the cheap periods. The rest of the home follows a typical UK household profile. The model uses one representative day, so it doesn&rsquo;t capture very cold spells, defrosting, seasonal price changes or saving-session rewards. Default tariff rates are indicative examples, not quotes. Enter the rates you are offered for an accurate result.</p></details>
<p class="st-hint">Rates and tariff details checked 2 November 2026 against supplier pages, Ofgem and comparison sites. Heat Pump Database is independent and isn&rsquo;t paid by any energy supplier.</p>

<h2>Frequently asked questions</h2>
{faq_html}
<h2>Related guides</h2>
<div class="grid">
  <a class="card" href="{BASE_URL}/knowledge/cop-scop/"><div class="m">Understanding COP &amp; SCOP</div><div class="s">How efficiency figures are measured</div></a>
  <a class="card" href="{BASE_URL}/knowledge/flow-temperature/"><div class="m">Flow temperature &amp; efficiency</div><div class="s">Why lower flow temperatures cut running costs</div></a>
  <a class="card" href="{BASE_URL}/heat-pump-finder/"><div class="m">Heat Pump Finder</div><div class="s">Rank heat pumps by SCOP, noise, price and more</div></a>
</div>
<script src="/smart-tariff-calc.js?v=3" defer></script>
"""
    return page(title, desc, url, body, [article_ld, app_ld, faq_ld, breadcrumb_jsonld(crumb_items, url)],
                og_type="article", active="smart-tariffs", og_image=get_og_image())


def render_noise_calculator_page(n_products):
    title = "Heat Pump Noise Calculator: MCS 020 a) 37 dB Check"
    desc = ("Free MCS 020 a) noise calculator: check a heat pump meets the 37 dB(A) permitted "
            f"development limit at a neighbour's window. Data for {n_products:,} models.")
    canonical = f"{BASE_URL}/heat-pump-noise-calculator/"
    jsonld = [{
        "@context": "https://schema.org", "@type": "WebApplication", "name": "Heat Pump Noise Calculator",
        "url": canonical, "applicationCategory": "UtilitiesApplication", "operatingSystem": "Any (web browser)",
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "GBP"}, "description": desc,
        "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{BASE_URL}/"}},
        {"@context": "https://schema.org", "@type": "HowTo", "name": "How to check heat pump noise against the MCS 020 a) 37 dB limit",
         "step": [{"@type": "HowToStep", "name": n, "text": t} for n, t in [
            ("Get the sound power level", "Find the A-weighted sound power level (LW) of the heat pump from the manufacturer's data. Do not use low-noise mode or a sound pressure figure."),
            ("Choose the directivity Q", "Count hard reflecting surfaces within 1 m of the unit: Q2 for one, Q4 for two, Q8 for three."),
            ("Measure the distance", "Measure in a straight line from the centre of the heat pump to 1 m outside the centre of each neighbouring habitable-room window or door, to 0.1 m."),
            ("Apply any barrier correction", "A solid barrier with no gaps reduces the level by up to 10 dB depending on its type and the line of sight."),
            ("Calculate and compare", "Lp = LW + 10 log(Q / 4 pi r^2) - barrier. Round to 0.1 dB. Every assessment position must be 37.0 dB(A) or lower.")]]}]
    intro_tip = ("Follows MCS 020 a) Issue 1.1, the calculation required for permitted development in England since 29 May 2025. "
                 "It&rsquo;s a planning aid: your installer must still complete the official calculation. "
                 "Scotland, Wales and Northern Ireland use the older MCS 020, which isn&rsquo;t covered here.")
    pos_tip = ("Check every neighbouring window or door to a <b>habitable room</b> (bedroom, living, dining, study) on every side and floor. "
               "Bathrooms, halls, landings and utility rooms don&rsquo;t count. The nearest window isn&rsquo;t always the loudest.")
    body = f"""
<style>{CALC_CSS}{NOISE_CSS}</style>
<nav class="crumbs"><a href="{BASE_URL}/">Home</a> &rsaquo; <span>Heat Pump Noise Calculator</span></nav>
<div class="dm-tabs nc-noprint" style="margin-top:4px"><a class="dm-tab" href="{BASE_URL}/heat-pump-size-calculator/" style="text-decoration:none">Size calculator</a><span class="dm-tab active">Noise calculator</span></div>
<h1>Heat Pump Noise Calculator</h1>
<p class="sub nc-head">Will your heat pump meet the <b>37&nbsp;dB(A)</b> limit at your neighbours&rsquo; windows? Uses the official MCS 020 a) method. {_info(intro_tip)}</p>
<div class="nc-print-only"><p><b>MCS 020 a) sound calculation</b> &middot; <span id="nc-print-date"></span> &middot; heatpumpdatabase.com/heat-pump-noise-calculator/</p></div>

<div id="nc-app">
<div class="nc-units" role="group" aria-label="Number of heat pumps"><button type="button" id="nc-units-1" class="active">One heat pump</button><button type="button" id="nc-units-2">Two (detached house)</button></div>
{_unit_card(0)}{_unit_card(1)}
<div class="nc-card">
  <h2>Neighbours&rsquo; windows {_info(pos_tip)}</h2>
  <div id="nc-positions"></div>
  <button type="button" class="nc-btn" id="nc-add-pos">+ Add window</button>
</div>
<div class="nc-summary" id="nc-summary" aria-live="polite"></div>
<div class="nc-actions"><button type="button" class="nc-btn solid" id="nc-print">Print / save as PDF</button></div>
</div>

<details class="nc-more nc-noprint"><summary>How the calculation works</summary>
<p style="font-family:Instrument Sans,system-ui,-apple-system,Segoe UI,sans-serif;font-variant-numeric:tabular-nums;background:#F6FAF8;border-radius:8px;padding:10px 14px">L<sub>p</sub> = L<sub>W</sub> + 10&middot;log<sub>10</sub>( Q &divide; 4&pi;r&sup2; ) &minus; A<sub>B</sub></p>
<table class="nc-table"><tr><th>Barrier</th><th>No view</th><th>Partial</th><th>Full view</th></tr>
<tr><td>Masonry wall / solid fence &ge;18&nbsp;mm</td><td>10 dB</td><td>5 dB</td><td>0</td></tr>
<tr><td>Solid fence &lt;18&nbsp;mm</td><td>5 dB</td><td>2.5 dB</td><td>0</td></tr>
<tr><td>Open or gappy fence, hedge</td><td>0</td><td>0</td><td>0</td></tr></table>
<p>Two heat pumps add logarithmically (two equal units are +3 dB). Round to 0.1 dB; every window must be 37.0 dB(A) or lower. Example from MCS 020 a): 60 dB(A), Q4, 8.0 m, brick wall with partial view &rarr; <b>32.0 dB(A)</b>.</p>
</details>
<details class="nc-more nc-noprint"><summary>Where this applies</summary>
<ul>
<li><b>England</b>, permitted development, since 29 May 2025 &ndash; whether or not the installer is MCS certified.</li>
<li>Other conditions still apply (size up to 1.5&nbsp;m&sup3;, max two units on a detached house, listed buildings and Article 4 areas excluded). See the <a href="{BASE_URL}/knowledge/planning-permission/">planning guide</a>.</li>
<li>Scotland, Wales and Northern Ireland follow the earlier MCS 020.</li>
</ul>
<p class="dm-note">Source: <a href="https://mcscertified.com/wp-content/uploads/2025/07/MCS-020-a-Issue-1.1-Final.pdf" target="_blank" rel="noopener nofollow">MCS 020 a) Issue 1.1 (14 April 2025)</a>. Sound power figures are manufacturers&rsquo; published data &ndash; confirm against the current product fiche.</p>
</details>

<div class="grid nc-noprint" style="margin-top:22px">
  <a class="card" href="{BASE_URL}/best/quietest-air-source-heat-pumps/"><div class="m">Quietest air source heat pumps</div><div class="s">Ranked by sound power</div></a>
  <a class="card" href="{BASE_URL}/knowledge/planning-permission/"><div class="m">Planning &amp; permitted development</div><div class="s">All the conditions</div></a>
  <a class="card" href="{BASE_URL}/heat-pump-size-calculator/"><div class="m">Size calculator</div><div class="s">Estimate the kW you need</div></a>
</div>
<script src="/noise-calc.js?v=4" defer></script>
"""
    return page(title, desc, canonical, body, jsonld, active="noise-calc", og_image=get_og_image())

def refresh_home_page(products, by_mfr):
    """Keep the app's <head> counts and the crawlable 'Browse the database' link
    block in index.html in step with the data. Counts are rounded down to the
    nearest 100 so the title doesn't change on every small import."""
    path = os.path.join(ROOT, "index.html")
    app = open(path, encoding="utf-8").read()
    n = len(products)
    n_r = f"{(n // 100) * 100:,}+"
    n_m = len([m for m in by_mfr if m])
    title = f"Free Heat Pump Database \u2014 Compare {n_r} Heat Pumps"
    desc = (f"Free heat pump database \u2014 no subscription. Compare {n_r} air, ground and "
            f"water source heat pumps from {n_m} brands: specs, SCOP, noise and UK prices.")
    og_desc = desc
    tw_desc = f"Free to use: compare {n_r} heat pumps from {n_m} brands \u2014 specs, COP/SCOP, noise and rankings."
    app = re.sub(r"<title>[^<]*</title>", f"<title>{esc(title)}</title>", app, count=1)
    # hero figures and subtitle, so crawlers that don't run scripts see real numbers (the app recomputes them live)
    _hero = {"hero-count": n, "hero-mfr": n_m,
             "hero-ashp": sum(1 for p in products if p.get("hp_type") == "ASHP"),
             "hero-wshp": sum(1 for p in products if p.get("hp_type") in ("WSHP", "GSHP"))}
    for _id, _v in _hero.items():
        app = re.sub(r'(id="%s">)[^<]*(<)' % _id, lambda m, v=_v: f"{m.group(1)}{v}{m.group(2)}", app, count=1)
    _sub = HERO_SUBTITLE.replace(
        "from UK manufacturers.",
        f'from <a href="{BASE_URL}/manufacturers/" style="color:inherit;text-decoration:underline">{n_m} heat pump manufacturers</a>.')
    app = re.sub(r'(<p[^>]*id="hero-subtitle">).*?(</p>)',
                 lambda m: m.group(1) + _sub + m.group(2), app, count=1, flags=re.S)
    app = re.sub(r'<meta name="description" content="[^"]*">', f'<meta name="description" content="{esc(desc)}">', app, count=1)
    app = re.sub(r'<meta property="og:title" content="[^"]*">', f'<meta property="og:title" content="{esc(title)}">', app, count=1)
    app = re.sub(r'<meta property="og:description" content="[^"]*">', f'<meta property="og:description" content="{esc(og_desc)}">', app, count=1)
    app = re.sub(r'<meta name="twitter:title" content="[^"]*">', f'<meta name="twitter:title" content="{esc(title)}">', app, count=1)
    app = re.sub(r'<meta name="twitter:description" content="[^"]*">', f'<meta name="twitter:description" content="{esc(tw_desc)}">', app, count=1)
    app = re.sub(r'("@type": "WebSite",[^{}]*?"description": )"[^"]*"', lambda m: m.group(1) + json.dumps(desc, ensure_ascii=False), app, count=1, flags=re.S)

    # crawlable link block at the foot of the Browse page
    hp, appl, ref, pills = type_links_html()
    top_m = sorted(((m, len(ps)) for m, ps in by_mfr.items() if m), key=lambda t: -t[1])[:24]
    mfr_items = [(f"{BASE_URL}/manufacturers/{slugify(m)}/", m, c) for m, c in top_m]
    best = "".join(f'<a href="{BASE_URL}/best/{c["slug"]}/">{esc(c["title"])}</a>' for c in BEST_PAGES)
    block = ('<section class="home-links" aria-labelledby="home-links-h">'
             '<style>.home-links{max-width:1200px;margin:8px auto 40px;padding:0 24px}'
             '.home-links h2{font-size:20px;margin:0 0 6px}.home-links h2.hl-sub{font-size:14px;margin:18px 0 8px;color:#3B4D47;text-transform:uppercase;letter-spacing:.04em}'
             '.hl-pills{display:flex;flex-wrap:wrap;gap:8px}.hl-pills a{display:inline-block;background:#E4F6EC;color:#0B6656;border:1px solid #BFE3D2;'
             'border-radius:999px;padding:5px 14px;font-size:13px;font-weight:500;text-decoration:none}.hl-pills a:hover{background:#BFE3D2}'
             '.hl-pills a span{color:#5A6A65;font-weight:400}</style>'
             '<h2 id="home-links-h">Browse the database</h2>'
             f'<h2 class="hl-sub">By heat pump type</h2><div class="hl-pills">{pills(hp + appl)}</div>'
             f'<h2 class="hl-sub">By refrigerant</h2><div class="hl-pills">{pills(ref)}</div>'
             f'<h2 class="hl-sub">Rankings</h2><div class="hl-pills"><a href="{BASE_URL}/best/">All rankings</a>{best}</div>'
             f'<h2 class="hl-sub">Manufacturers</h2><div class="hl-pills">{pills(mfr_items)}<a href="{BASE_URL}/manufacturers/">All {n_m} manufacturers &rarr;</a></div>'
             '</section>')
    app = re.sub(r"(<!-- BUILD:home-links[^>]*-->).*?(<!-- /BUILD:home-links -->)",
                 lambda m: m.group(1) + "\n" + block + "\n" + m.group(2), app, count=1, flags=re.S)
    with open(path, "w", encoding="utf-8") as f:
        f.write(app)


BUS_CAP_LIMIT_KW = 45   # BUS: maximum installed capacity 45 kWth
BUS_PEL_META = {}

def apply_bus_pel(products):
    """Mark products listed on Ofgem's BUS Product Eligibility List (bus-pel.json,
    produced by tools/pel_match.py). A PEL match on a unit rated over the 45 kW
    BUS capacity limit is not badged. Writes bus-pel.js for the app."""
    global BUS_PEL_META
    path = os.path.join(ROOT, "bus-pel.json")
    if not os.path.exists(path):
        return
    data = json.load(open(path, encoding="utf-8"))
    BUS_PEL_META = {k: v for k, v in data.items() if k != "items"}
    items = data.get("items", {})
    js = {}
    for p in products:
        it = items.get(str(p.get("id")))
        if not it:
            continue
        caps = [v for v in (p.get("cap_min"), p.get("cap_max")) if isinstance(v, (int, float))]
        if caps and max(caps) > BUS_CAP_LIMIT_KW:
            p["bus_over_cap"] = True
            continue
        p["bus_eligible"] = True
        p["bus_cert"] = it.get("cert")
        p["bus_until"] = it.get("until")
        js[p["id"]] = [it.get("cert"), it.get("until")]
    with open(os.path.join(ROOT, "bus-pel.js"), "w", encoding="utf-8") as f:
        f.write("// Generated by build.py from bus-pel.json (Ofgem BUS Product Eligibility List).\n")
        f.write("window.BUS_PEL_DATE=" + json.dumps(BUS_PEL_META.get("pel_updated", "")) + ";\n")
        f.write("window.BUS_PEL=" + json.dumps(js, separators=(",", ":")) + ";\n")
    print(f"BUS: {len(js)} products badged BUS eligible (PEL {BUS_PEL_META.get('pel_updated','')}).")

def bus_line(p):
    """Plain-text BUS status for spec tables and data sheets."""
    d = BUS_PEL_META.get("pel_updated")
    on = f"Ofgem BUS Product Eligibility List{(' (' + d + ')') if d else ''}"
    return f"Listed on the {on}"

# ───────────────────────── Hot water cylinders & tanks ─────────────────────────
# Data: cylinders.json (exported from Euan's Hot Water Cylinder Review workbook by
# cylinders/export_site.py - only the user-facing columns he chose). Each cylinder
# lists hp_ids = compatible heat pump product IDs; heat pump pages show the matching
# cylinders, and each cylinder gets its own page under /cylinders/<slug>/.
CYL_DATA = os.path.join(ROOT, "cylinders.json")
# SEO audit (Nov 2026): type every product/cylinder as schema.org Product. Note: Product items
# without offers/review/aggregateRating are flagged by Google's Product-snippet report (seen
# 2026-08-21). Set to False to go back to ProductModel for unpriced items.
ALWAYS_PRODUCT_SCHEMA = False
CYL_BY_HP = {}
CYL_BY_MFR = {}
CYL_COUNT = [0]
NEWS_BY_PID = {}
CYL_DUP_NAMES = set()
CYL_LABELS = [
    ("manufacturer_company", "Made by", ""), ("cylinder_type", "Type", ""), ("pre_plumbed", "Pre-plumbed", ""), ("product_code", "Product code", ""),
    ("volume_nominal_l", "Nominal volume", " L"), ("volume_actual_l", "Actual / usable volume", " L"),
    ("max_temp_c", "Max operating temperature", " &deg;C"), ("heat_loss_kwh_24h", "Standing heat loss", " kWh/24h"),
    ("heat_loss_w", "Standing heat loss (watts)", " W"), ("erp_class", "ErP class", ""), ("coil_type", "Coil type", ""),
    ("coil_rating_kw", "Coil rating", " kW"), ("secondary_coil", "Solar / secondary coil", ""),
    ("immersion_kw", "Immersion heater", " kW"), ("max_pressure_bar", "Max operating pressure", " bar"),
    ("expansion_vessel_l", "Expansion vessel", " L"), ("height_mm", "Height", " mm"), ("width_mm", "Diameter / width", " mm"),
    ("depth_mm", "Depth", " mm"), ("shape", "Shape", ""), ("footprint_m2", "Footprint", " m&sup2;"),
    ("weight_empty_kg", "Weight (empty)", " kg"), ("weight_full_kg", "Weight (full)", " kg"),
    ("inner_material", "Inner material", ""), ("warranty_yrs", "Warranty", " years"),
]

def _cv(c, k, unit=""):
    v = c.get(k)
    if v is None or v == "":
        return ""
    if isinstance(v, float):
        v = num(v) if k != "footprint_m2" else f"{v:.2f}"
    s = esc(str(v))
    # only append the unit when the value is a bare number
    return s + (unit if unit and re.fullmatch(r"[\d.,]+", str(v)) else "")

def _cyl_dims(c):
    h, w, d = c.get("height_mm"), c.get("width_mm"), c.get("depth_mm")
    if not (h or w):
        return ""
    parts = [str(num(x)) for x in (h, w, d) if isinstance(x, (int, float))]
    return " &times; ".join(parts) + " mm" if parts else ""

def _cyl_vol(c):
    v = c.get("volume_nominal_l") or c.get("volume_actual_l")
    return f"{num(v)} L" if isinstance(v, (int, float)) else (esc(str(v)) if v else "")

def _cyl_url(c):
    return f"{BASE_URL}/cylinders/{c['_slug']}/"

def load_cylinders(products):
    """Load cylinders.json, give each a unique slug and index them by heat pump ID."""
    global CYL_BY_HP
    try:
        with open(CYL_DATA, encoding="utf-8") as f:
            cyls = json.load(f)
    except FileNotFoundError:
        return []
    ids = {p.get("id") for p in products}
    seen = {}
    for c in cyls:
        base = slugify(f"{c.get('manufacturer','')} {c.get('model','')}")
        slug = base
        if slug in seen:
            code = slugify(str(c.get("product_code") or "")) or str(c["id"])
            slug = f"{base}-{code}"
            k = 2
            while slug in seen:
                slug = f"{base}-{code}-{k}"; k += 1
        seen[slug] = True
        c["_slug"] = slug
        c["hp_ids"] = [i for i in (c.get("hp_ids") or []) if i in ids]
    global CYL_DUP_NAMES
    _nc = Counter(f"{c.get('manufacturer','')} {c.get('model','')}" for c in cyls)
    CYL_DUP_NAMES = {n for n, k in _nc.items() if k > 1}
    global CYL_BY_MFR
    CYL_BY_MFR = {}
    for c in cyls:
        CYL_BY_MFR.setdefault(c.get("manufacturer"), []).append(c)
    CYL_COUNT[0] = len(cyls)
    CYL_BY_HP = {}
    for c in cyls:
        for i in c["hp_ids"]:
            CYL_BY_HP.setdefault(i, []).append(c)
    return cyls

def _cyl_table(cyls, show_mfr=False):
    head = (("<th>Manufacturer</th>" if show_mfr else "") +
            "<th>Model</th><th>Type</th><th>Volume</th><th>Heat loss</th><th>H &times; W &times; D</th><th>Price</th>")
    rows = ""
    for c in cyls:
        hl = c.get("heat_loss_kwh_24h")
        rows += ("<tr" + (f' data-type="{esc(c.get("cylinder_type") or "")}" data-mfr="{esc(c.get("manufacturer") or "")}"'
                          f' data-vol="{c.get("volume_nominal_l") if isinstance(c.get("volume_nominal_l"), (int, float)) else ""}"' if show_mfr else "") + ">"
                 + (f'<td>{esc(c.get("manufacturer") or "")}</td>' if show_mfr else "")
                 + f'<td><a href="{_cyl_url(c)}">{esc(c.get("model") or "")}</a></td>'
                 f'<td>{esc(c.get("cylinder_type") or "")}</td><td>{_cyl_vol(c)}</td>'
                 f'<td style="white-space:nowrap">{(esc(num(hl)) + " kWh/24h") if isinstance(hl, (int, float)) else ""}</td>'
                 f'<td style="white-space:nowrap">{_cyl_dims(c)}</td><td style="white-space:nowrap">{esc(str(c.get("price") or ""))}</td></tr>')
    return f'<table class="list">{"<tr>" + head + "</tr>"}{rows}</table>'

def render_compatible_cylinders(p):
    """'Compatible cylinders' block on every residential heat pump page (SEO audit Nov 2026):
    1) cylinders listed as compatible with this model, else 2) cylinders from the same
    manufacturer (clearly labelled as not confirmed), else 3) a link into the cylinder browser."""
    cyls = CYL_BY_HP.get(p.get("id")) or []
    hpname = f'{p.get("manufacturer","")} {p.get("model","")}' + (f' ({p["product_code"]})' if p.get("product_code") else "")
    if cyls:
        cyls = sorted(cyls, key=lambda c: (c.get("cylinder_type") or "", c.get("volume_nominal_l") if isinstance(c.get("volume_nominal_l"), (int, float)) else 9e9))
        q = urllib.parse.urlencode({"hpid": p.get("id"), "hpname": hpname})
        return ('<h2 class="sec">Compatible cylinders &amp; tanks</h2>'
                f'<p class="sub">{len(cyls)} cylinder{"s" if len(cyls) != 1 else ""}, buffer{"s" if len(cyls) != 1 else ""} and indoor units listed for this heat pump.</p>'
                + _cyl_table(cyls) +
                f'<p style="margin-top:10px"><a class="cta" href="{BASE_URL}/cylinders/?{q}">Compare these in Cylinders &amp; Tanks &rarr;</a></p>')
    if p.get("type") != "Residential":
        return ""
    mfr = p.get("manufacturer") or ""
    same = sorted(CYL_BY_MFR.get(mfr) or [], key=lambda c: (c.get("cylinder_type") or "", c.get("volume_nominal_l") if isinstance(c.get("volume_nominal_l"), (int, float)) else 9e9))
    if same:
        q = urllib.parse.urlencode({"mfr": mfr})
        return ('<h2 class="sec">Compatible cylinders &amp; tanks</h2>'
                f'<p class="sub">No cylinders are confirmed for this exact model yet. These {min(len(same), 8)} of {len(same)} are from {esc(mfr)}; check compatibility with {esc(mfr)} or your installer.</p>'
                + _cyl_table(same[:8]) +
                f'<p style="margin-top:10px"><a class="cta" href="{BASE_URL}/cylinders/?{q}">All {len(same)} {esc(mfr)} cylinders &amp; tanks &rarr;</a></p>')
    return ('<h2 class="sec">Compatible cylinders &amp; tanks</h2>'
            '<p class="sub">No cylinders are listed for this heat pump yet. Most heat pumps work with a heat pump cylinder whose coil is rated for the unit&rsquo;s output; '
            'check the manufacturer&rsquo;s recommended pairing with your installer.</p>'
            f'<p style="margin-top:10px"><a class="cta" href="{BASE_URL}/cylinders/">Browse {CYL_COUNT[0]:,} cylinders &amp; tanks &rarr;</a></p>')

def render_product_news(p):
    arts = [a for a in NEWS_BY_PID.get(p.get("id"), [])][:3]
    if not arts:
        return ""
    items = "".join(f'<li><a href="{BASE_URL}/news/{a["slug"]}/">{esc(a["title"])}</a> <span class="sub">{esc(str(a.get("date") or ""))}</span></li>' for a in arts)
    return f'<h2 class="sec">In the news</h2><ul>{items}</ul>'

def get_cylinder_images(c):
    e = CYL_IMAGE_BY_ID.get(c.get("id"))
    if not e:
        return []
    return [u for u in (_copy_product_image(f) for f in (e if isinstance(e, list) else [e])) if u]

def render_cylinder(c, pid):
    url = _cyl_url(c)
    mfr, model = c.get("manufacturer", ""), c.get("model", "")
    name = f"{mfr} {model}"
    photos = get_cylinder_images(c)
    photo_html = ""
    if photos:
        thumbs = ""
        if len(photos) > 1:
            thumbs = '<div class="product-photo-thumbs">' + "".join(
                f'<img class="product-photo-thumb{" active" if i == 0 else ""}" src="{u}" alt="{esc(name)} photo {i+1}" '
                f'loading="lazy" width="52" height="52" onclick="event.stopPropagation();'
                f'document.querySelector(\'.product-photo\').src=this.src;document.querySelectorAll(\'.product-photo-thumb\')'
                f'.forEach(t=>t.classList.remove(\'active\'));this.classList.add(\'active\')">' for i, u in enumerate(photos)) + '</div>'
        photo_html = (f'<div class="product-photo-block"><img class="product-photo" src="{photos[0]}" alt="{esc(name)}" '
                      f'width="320" height="320" loading="eager" onclick="openPhotoLightbox(this.src,this.alt)">{thumbs}'
                      f'<div class="photo-credit">Image courtesy of {esc(mfr)} &middot; click photo to enlarge</div></div>')
    rows = ""
    for k, label, unit in CYL_LABELS:
        v = _cv(c, k, unit)
        if v:
            rows += f"<tr><th>{label}</th><td>{v}</td></tr>"
    if c.get("price"):
        ps = c.get("price_sources") or {}
        src = (f' <span class="sub">({esc(ps.get("text") or "")})</span>' if ps.get("text") else "")
        if ps.get("url"):
            src = f' <a href="{esc(ps["url"])}" rel="nofollow noopener" target="_blank">source</a>' + src
        rows += f'<tr><th>Price (unit only, inc VAT)</th><td>{esc(str(c["price"]))}{src}</td></tr>'
        if c.get("price_check_date"):
            rows += f'<tr><th>Price checked</th><td>{esc(str(c["price_check_date"]))}</td></tr>'
    if c.get("manufacturer_url"):
        rows += (f'<tr><th>Manufacturer page</th><td><a href="{esc(c["manufacturer_url"])}" rel="nofollow noopener" '
                 f'target="_blank">View on {esc(mfr)} website</a></td></tr>')
    rets = c.get("retailer_urls") or []
    if rets:
        links = " &middot; ".join(f'<a href="{esc(x["url"])}" rel="nofollow noopener sponsored" target="_blank">{esc(x["name"])}</a>' for x in rets)
        rows += f'<tr><th>Retailers</th><td>{links}</td></tr>'
    elif c.get("product_url") and not c.get("manufacturer_url"):
        rows += f'<tr><th>Product page</th><td><a href="{esc(c["product_url"])}" rel="nofollow noopener" target="_blank">View product page</a></td></tr>'
    hps = [pid[i] for i in c.get("hp_ids") or [] if i in pid]
    hp_html = ""
    if hps:
        groups = {}
        for q in sorted(hps, key=lambda q: (q.get("manufacturer", ""), q.get("model", ""), q.get("cap_max") or 0)):
            groups.setdefault((q.get("manufacturer", ""), q.get("model", "")), []).append(q)
        items = ""
        for (m, mo), qs in groups.items():
            links = ", ".join(f'<a href="{BASE_URL}/products/{q["_slug"]}/">{esc(cap_str(q) or q.get("product_code") or mo)}</a>' for q in qs)
            items += f"<li><strong>{esc(m)} {esc(mo)}</strong>: {links}</li>"
        hp_html = (f'<h2 class="sec">Compatible heat pumps ({len(hps)})</h2><ul class="cyl-hps">{items}</ul>')
    crumb_items = [("Home", f"{BASE_URL}/"), ("Cylinders", f"{BASE_URL}/cylinders/"), (name, None)]
    vol = _cyl_vol(c)
    _vt = re.sub('<[^>]+>', '', vol) if vol else ''
    _code = str(c.get("product_code") or "").strip()
    _bits = [(c.get("cylinder_type") or "cylinder").lower()]
    if _vt and _vt.replace(" ", "").lower() not in name.replace(" ", "").lower():
        _bits.append(_vt)
    if isinstance(c.get("heat_loss_kwh_24h"), (int, float)):
        _bits.append(f"{num(c['heat_loss_kwh_24h'])} kWh/24h heat loss")
    _dm = re.sub('<[^>]+>|&times;', lambda m: '\u00d7' if m.group(0) == '&times;' else '', _cyl_dims(c))
    if _dm:
        _bits.append(_dm)
    _nhp = len(c.get("hp_ids") or [])
    desc = (f"{name}{' (' + _code + ')' if _code and _code.lower() not in name.lower() else ''}: "
            + ", ".join(_bits) + (f", {c['price']}" if c.get("price") else "")
            + (f". Full specs and {_nhp} compatible heat pump{'s' if _nhp != 1 else ''}." if _nhp else ". Full specifications."))
    body = (crumbs(crumb_items) + photo_html + f"<h1>{esc(name)}</h1>"
            f'<p class="sub">{esc(c.get("cylinder_type") or "")}{(" &middot; " + vol) if vol else ""}</p>'
            f'<table class="spec">{rows}</table>{hp_html}'
            '<div class="disclaimer">Data is compiled from manufacturer and retailer sources and may contain errors or '
            'gaps. Always confirm specifications with the manufacturer before making decisions.</div>'
            f'<p style="margin-top:20px"><a class="cta" href="{BASE_URL}/cylinders/">All cylinders &amp; tanks &rarr;</a></p>'
            f'<p class="trademark-note">The {esc(mfr)} name is a trademark of its respective owner and is used here for identification purposes only.</p>')
    # Priced cylinders -> Product + AggregateOffer; unpriced -> ProductModel (avoids the
    # Search Console "Either offers, review, or aggregateRating" error on Product items).
    _nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", str(c.get("price") or ""))]
    ld = {"@context": "https://schema.org", "@type": "Product" if (_nums or ALWAYS_PRODUCT_SCHEMA) else "ProductModel", "name": name,
          "brand": {"@type": "Brand", "name": c.get("manufacturer_company") or mfr}, "category": "Hot water cylinder", "url": url}
    if photos:
        ld["image"] = photos
    if c.get("product_code"):
        ld["mpn"] = str(c["product_code"])
    if _nums:
        ld["offers"] = {"@type": "AggregateOffer", "priceCurrency": "GBP", "lowPrice": min(_nums), "highPrice": max(_nums), "url": url}
    # title: unique, within ~60 chars where possible
    tname = name if name not in CYL_DUP_NAMES else f"{name} ({c.get('product_code') or c['id']})"
    if len(tname) > 65:   # SEO audit Nov 2026: keep cylinder titles within 65 chars
        cands = [re.sub(r"\s*\([^)]*\)", "", tname).strip(), tname.split(",")[0].strip()]
        if _code:
            cands.append(f"{mfr} {_code}" + (f" {_vt.replace(' ', '')}" if _vt and _vt.replace(' ', '') not in _code else "")
                         + f" {(c.get('cylinder_type') or 'cylinder').split(' (')[0].lower()}")
        cands.append(tname[:66].rsplit(" ", 1)[0].rstrip(",/ -"))
        tname = next((x for x in cands if x and len(x) <= 65), cands[-1])
    title = f"{tname} Specifications" if len(f"{tname} Specifications") <= 60 else tname
    # meta description: 110-160 chars
    if len(desc) > 160:
        desc = desc[:157].rsplit(" ", 1)[0].rstrip(",:;") + "\u2026"
    elif len(desc) < 110:
        desc = desc + " Free, independent heat pump database."
        if len(desc) < 110:
            desc = desc.replace(" Free, independent heat pump database.", " Compare volumes and heat loss in the free, independent heat pump database.")
        desc = desc if len(desc) <= 160 else desc[:157].rsplit(" ", 1)[0] + "\u2026"
    return page(f"{title} | {SITE_NAME}", desc, url, body,
                [breadcrumb_jsonld(crumb_items, url), ld], og_type="product", og_image=(photos[0] if photos else get_og_image(mfr)))

def cylinders_browse_data(cyls, products):
    """Compact records for /cylinders-data.json (drives the Browse-style cylinder page)."""
    pid = {p.get("id"): p for p in products}
    mfr_names = {p.get("manufacturer") for p in products}
    n = lambda v: v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    out = []
    for c in sorted(cyls, key=lambda c: (c.get("manufacturer", "").lower(), c.get("model", "").lower())):
        nums = [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*(?:\.\d+)?", str(c.get("price") or ""))]
        hb = sorted({pid[i].get("manufacturer") for i in c.get("hp_ids") or [] if i in pid})
        r = {"i": c["_slug"], "m": c.get("manufacturer"), "n": c.get("model"), "c": c.get("product_code"),
             "t": c.get("cylinder_type"), "pp": c.get("pre_plumbed"), "v": n(c.get("volume_nominal_l")) or n(c.get("volume_actual_l")),
             "hl": n(c.get("heat_loss_kwh_24h")), "h": n(c.get("height_mm")), "w": n(c.get("width_mm")), "dp": n(c.get("depth_mm")),
             "wt": n(c.get("weight_empty_kg")), "ct": c.get("coil_type"), "cr": n(c.get("coil_rating_kw")), "erp": c.get("erp_class"),
             "p": c.get("price") or None, "pn": min(nums) if nums else None, "k": len(c.get("hp_ids") or []), "hb": hb,
             "lg": get_logo_url(c.get("manufacturer")) if c.get("manufacturer") in mfr_names else None}
        out.append({k: v for k, v in r.items() if v not in (None, "", [])})
    return out

CYL_SEG = [("", "All"), ("Unvented", "Unvented"), ("Buffer", "Buffer"), ("Combi (buffer + DHW)", "Combi"),
           ("Integrated (all-in-one)", "All-in-one"), ("Thermal store", "Thermal store"),
           ("Hydrobox / indoor unit (no storage)", "Indoor unit")]

def render_cylinders_index(cyls):
    """Browse-style listing (same look as the homepage): hero with search + type buttons,
    filter sidebar, toolbar, card grid / table. Data loads from /cylinders-data.json; a plain
    A-Z link list is kept in the HTML so every cylinder page stays crawlable."""
    url = f"{BASE_URL}/cylinders/"
    cyls = sorted(cyls, key=lambda c: (c.get("manufacturer", "").lower(), c.get("model", "").lower()))
    mfrs = sorted({c.get("manufacturer") for c in cyls if c.get("manufacturer")}, key=str.lower)
    cnt = Counter(c.get("cylinder_type") for c in cyls)
    seg = "".join(f'<button type="button" data-ct="{esc(v)}" aria-pressed="{"true" if not v else "false"}">{l}</button>'
                  for v, l in CYL_SEG if not v or cnt.get(v))
    def fcol(label, inner):
        return f'<div class="filter-col"><label class="filter-label">{label}</label>{inner}</div>'
    def slider(key, label):
        return f'<div class="filter-col"><label class="filter-label">{label} <span class="f-slider-val" id="sv-{key}">Any</span></label><div class="range-wrap" id="sl-{key}"></div></div>'
    sel = lambda i, first, extra="": f'<select class="filt" id="{i}"><option value="">{first}</option>{extra}</select>'
    az = "".join(f'<li><a href="{_cyl_url(c)}">{esc(c.get("manufacturer",""))} {esc(c.get("model",""))}</a></li>' for c in cyls)
    crumb_items = [("Home", f"{BASE_URL}/"), ("Cylinders & Tanks", None)]
    body = f"""<link rel="stylesheet" href="/browse-shared.css?v=2">
<style>
html body main>.wrap{{max-width:none;padding:0}}
html body main{{padding:0}}
.cyl-app{{overflow-x:hidden}}
.cyl-app .hp-seg{{flex-wrap:nowrap}}
@media(min-width:521px){{html body .cyl-app .hp-seg button{{padding:9px 10px;font-size:14px}}}}
@media(max-width:520px){{.cyl-app .hp-seg{{flex-wrap:wrap}}}}
.cyl-app .hp-seg button{{white-space:nowrap}}
.cyl-app .card-act{{white-space:nowrap}}
.cyl-app #hp-table td:nth-child(2){{min-width:200px}}
.cyl-app .hero h1 em{{font-style:normal}}
.cyl-app .hero-img{{opacity:.35}}
.cyl-app .browse-main .table-wrap table{{width:100%;border-collapse:collapse;font-size:13px}}
.cyl-app .browse-main thead th{{background:var(--surface2);padding:11px 14px;text-align:left;font-size:10px;text-transform:uppercase;letter-spacing:.8px;color:var(--text3);border-bottom:1px solid var(--border);white-space:nowrap;cursor:pointer;user-select:none}}
.cyl-app .browse-main tbody tr{{border-bottom:.5px solid var(--border);cursor:pointer}}
.cyl-app .browse-main tbody tr:hover{{background:var(--accent-light)}}
.cyl-app .browse-main td{{padding:11px 14px;vertical-align:middle}}
.cyl-app td.mv{{font-variant-numeric:tabular-nums;white-space:nowrap}} .cyl-app td.acc{{color:var(--accent);font-weight:500}}
.cyl-app .sort-arr{{margin-left:3px;opacity:.4;font-size:9px}} .cyl-app .sort-arr.on{{opacity:1;color:var(--accent)}}
.cyl-app .hp-card:hover{{text-decoration:none}}
.cyl-az{{max-width:1280px;margin:0 auto 40px;padding:0 2.5rem}} .cyl-az summary{{cursor:pointer;font-weight:600;color:var(--text2)}}
.cyl-az ul{{columns:3 260px;font-size:13px;margin-top:12px;padding-left:20px}} .cyl-az li{{margin:0 0 4px;break-inside:avoid}}
@media(max-width:768px){{.cyl-az{{padding:0 1.25rem}}}}
</style>
<div class="cyl-app">
  <div class="hero">
    <img class="hero-img" src="/images/hero-home.jpg" alt="" width="900" height="600">
    <div class="hero-inner">
      <div>
        <h1><em>Cylinders &amp; Tanks</em></h1>
        <p id="hero-subtitle">Hot water cylinders, buffer tanks and indoor units for heat pumps: volumes, standing heat loss, dimensions and the heat pumps each one works with.</p>
        <ul class="hero-free" aria-label="Free to use"><li>Free forever</li><li>No subscription</li></ul>
        <div class="hero-find" id="hero-find">
          <div class="search-wrap"><span class="search-icon">&#8981;</span><input type="text" placeholder="Search cylinder, manufacturer, product code&hellip;" id="search-input" aria-label="Search cylinders"></div>
          <div class="hero-row"><div class="hp-seg" role="group" aria-label="Cylinder type">{seg}</div><button type="button" class="maptog filt-mob">Filters</button></div>
        </div>
        <div class="hero-stats">
          <div><div class="stat-n">{len(cyls):,}</div><div class="stat-l">cylinders &amp; tanks</div></div>
          <div><div class="stat-n">{len(mfrs)}</div><div class="stat-l">manufacturers</div></div>
          <div><div class="stat-n">{cnt.get("Unvented", 0)}</div><div class="stat-l">unvented</div></div>
          <div><div class="stat-n">{cnt.get("Buffer", 0) + cnt.get("Combi (buffer + DHW)", 0)}</div><div class="stat-l">buffer &amp; combi</div></div>
        </div>
      </div>
    </div>
  </div>
  <div class="browse-layout">
    <div class="filter-panel" id="filter-panel">
      <div class="filter-panel-inner">
        <div class="filter-panel-header"><span class="filter-panel-title">Filter cylinders</span><button class="clear-btn" id="clear-filters-btn" style="display:none">&#10005; Clear all filters</button></div>
        <div class="filter-grid">
          {slider("vol", "Volume")}
          {slider("hl", "Max standing heat loss")}
          {slider("h", "Max height")}
          {slider("w", "Max width / diameter")}
          {slider("wt", "Max weight (empty)")}
          {fcol("Type", sel("filt-ctype", "All types"))}
          {fcol("Manufacturer", sel("filt-mfr", "All manufacturers"))}
          {fcol("Works with heat pump brand", sel("filt-hpb", "Any heat pump brand"))}
          {fcol("Pre-plumbed", sel("filt-pp", "Any", '<option value="Yes">Yes</option><option value="No">No</option>'))}
          {fcol("Coil type", sel("filt-coil", "Any coil type"))}
          {fcol("ErP class", sel("filt-erp", "Any ErP class"))}
          {fcol("Price", sel("filt-price", "Any", '<option value="priced">Has a price</option><option value="unpriced">No price data</option>'))}
        </div>
      </div>
      <button type="button" class="filter-close">Show results</button>
    </div>
    <div class="browse-main">
      <div class="toolbar"><div class="toolbar-inner"><div class="toolbar-row">
        <button class="filter-toggle" id="filter-toggle-btn"><svg width="16" height="16" viewBox="0 0 16 16" fill="none"><path d="M1 3h14M3 8h10M5.5 13h5" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg> Filters <span class="filter-badge" id="filter-badge" style="display:none">0</span></button>
        <span class="res-count" id="res-count">Loading&hellip;</span>
        <select class="filt" id="sort-select" style="min-width:140px" aria-label="Sort">
          <option value="mfr-az">Manufacturer A&ndash;Z</option><option value="vol-asc">Volume: Small &rarr; Large</option><option value="vol-desc">Volume: Large &rarr; Small</option>
          <option value="hl-asc">Heat loss: Low &rarr; High</option><option value="price-asc">Price: Low &rarr; High</option><option value="hp-desc">Most compatible heat pumps</option>
        </select>
        <div class="view-toggle"><button class="view-btn active" id="vbtn-grid" title="Grid">&#9638;</button><button class="view-btn" id="vbtn-table" title="Table">&#9776;</button></div>
      </div></div></div>
      <div class="container">
        <div id="hp-grid" class="hp-grid"></div>
        <div id="hp-table" class="table-wrap" style="display:none"><table><thead><tr>
          <th data-k="m">Manufacturer <span class="sort-arr">&#8597;</span></th><th data-k="n">Model <span class="sort-arr">&#8597;</span></th><th data-k="t">Type <span class="sort-arr">&#8597;</span></th>
          <th data-k="v">Volume <span class="sort-arr">&#8597;</span></th><th data-k="hl">Heat loss (kWh/24h) <span class="sort-arr">&#8597;</span></th><th>H &times; W &times; D (mm)</th>
          <th data-k="wt">Weight <span class="sort-arr">&#8597;</span></th><th data-k="cr">Coil <span class="sort-arr">&#8597;</span></th><th data-k="pn">Price <span class="sort-arr">&#8597;</span></th><th data-k="k">Heat pumps <span class="sort-arr">&#8597;</span></th>
        </tr></thead><tbody id="hp-tbody"></tbody></table></div>
        <div id="empty-browse" class="empty-state" style="display:none"><h2 class="empty-title">No results</h2><p>Try adjusting your search or filters.</p></div>
      </div>
    </div>
  </div>
  <details class="cyl-az"><summary>All {len(cyls):,} cylinders &amp; tanks A&ndash;Z</summary><ul>{az}</ul></details>
</div>
<script src="/cylinders-browse.js?v=2" defer></script>
"""
    return page(f"Heat Pump Hot Water Cylinders & Tanks | {SITE_NAME}",
                f"Compare {len(cyls)} heat pump hot water cylinders, buffer tanks and indoor units: volume, heat loss, dimensions, price and compatible heat pumps.",
                url, body, [breadcrumb_jsonld(crumb_items, url)], og_image=get_og_image(), active="cylinders")


# ─── /heat-pump-gallery/ - photo-led browse page with its own URL (Nov 2026) ───
# Replaces the hash-only /#gallery view for linking and search. Data loads from
# /gallery-data.json; the first tiles are rendered server-side so the page is
# crawlable without JavaScript. Tiles link to each product's own page.
GAL_CAP_BANDS = [("", "Any capacity"), ("0-6", "Up to 6 kW"), ("6-10", "6 - 10 kW"), ("10-16", "10 - 16 kW"),
                 ("16-25", "16 - 25 kW"), ("25-50", "25 - 50 kW"), ("50-100000", "Over 50 kW")]

def _gal_refs(r):
    return sorted({x.upper().replace(" ", "").replace("-", "") if x.upper().startswith("R") else x
                   for x in re.findall(r"R\s?-?\d+[A-Za-z]*|CO2", str(r or ""))})

def _gal_rel(u):
    return u.replace(BASE_URL, "") if u else u

def gallery_data(products):
    out = []
    for p in products:
        t = str(p.get("hp_type") or "")
        t = "ASHP" if t.startswith("ASHP") else ("GSHP" if t.startswith("GSHP") else ("WSHP" if t.startswith("WSHP") else t))
        mode = str(p.get("mode") or "").lower()
        r = {"s": p["_slug"], "m": p.get("manufacturer"), "n": p.get("model"), "c": p.get("product_code"), "t": t,
             "a": "Commercial" if p.get("type") == "Commercial" else "Residential",
             "r": _gal_refs(p.get("refrigerant")), "md": "both" if "cool" in mode else "heating",
             "k": p.get("cap_max") if isinstance(p.get("cap_max"), (int, float)) else None,
             "cop": p.get("cop") if isinstance(p.get("cop"), (int, float)) else None,
             "nz": p.get("noise") if isinstance(p.get("noise"), (int, float)) else None,
             "d": p.get("date_added"), "im": [_gal_rel(u) for u in get_product_images(p)]}
        out.append({k: v for k, v in r.items() if v not in (None, "", [])})
    return out

def render_gallery_page(products, data):
    url = f"{BASE_URL}/heat-pump-gallery/"
    crumb_items = [("Home", f"{BASE_URL}/"), ("Heat pump gallery", None)]
    n_photo = sum(1 for d in data if d.get("im"))
    n_mfr_photo = len({d["m"] for d in data if d.get("im")})
    shown = sorted([d for d in data if d.get("im")], key=lambda d: (str(d.get("m")).lower(), str(d.get("n")).lower(), d.get("k") or 0))
    seen, first = set(), []
    for d in shown:  # one static tile per manufacturer + model + photo
        key = (d["m"], d["n"], d["im"][0])
        if key in seen:
            continue
        seen.add(key); first.append(d)
    def tile(d):
        alt = esc(f'{d["m"]} {d["n"]}' + (f' {d["c"]}' if d.get("c") else ""))
        spec = " &middot; ".join(x for x in [f'{num(d["k"])} kW' if d.get("k") is not None else "", esc(" / ".join(d.get("r") or []))] if x)
        return (f'<a class="gal-tile" href="/products/{d["s"]}/"><span class="gal-ph"><img class="gal-img" src="{d["im"][0]}" alt="{alt}" loading="lazy" width="300" height="300"></span>'
                f'<span class="gal-meta"><span class="gal-mfr">{esc(d["m"])}</span><span class="gal-model">{esc(d["n"])}</span><span class="gal-spec">{spec}</span></span></a>')
    def sel(i, label, opts):
        return (f'<div class="gal-fg"><label for="{i}">{label}</label><select id="{i}">' +
                "".join(f'<option value="{esc(v)}">{esc(t)}</option>' for v, t in opts) + '</select></div>')
    mfrs = sorted({d["m"] for d in data if d.get("m")}, key=str.lower)
    refs = sorted({r for d in data for r in d.get("r", [])})
    filters = (sel("gal-cap", "Heating capacity", GAL_CAP_BANDS)
               + sel("gal-app", "Application", [("", "All applications"), ("Residential", "Residential"), ("Commercial", "Commercial")])
               + sel("gal-type", "Heat pump type", [("", "All types"), ("ASHP", "Air source"), ("GSHP", "Ground source"), ("WSHP", "Water source")])
               + sel("gal-ref", "Refrigerant", [("", "All refrigerants")] + [(r, r) for r in refs])
               + sel("gal-mfr", "Manufacturer", [("", "All manufacturers")] + [(m, m) for m in mfrs])
               + sel("gal-mode", "Mode", [("", "Heating and cooling capability"), ("heating", "Heating only"), ("both", "Heating & cooling")])
               + sel("gal-sort", "Sort by", [("photo-first", "Photographed first"), ("mfr-az", "Manufacturer A-Z"), ("cap-desc", "Capacity: large to small"),
                                             ("cap-asc", "Capacity: small to large"), ("cop-desc", "COP: high to low"), ("noise-asc", "Noise: quiet to loud"), ("date-desc", "Newest first")])
               + sel("gal-photo", "Photos", [("yes", "Photographed only"), ("", "Show all products")]))
    tiles = "".join(tile(d) for d in first[:120])
    body = (crumbs(crumb_items)
            + '<link rel="stylesheet" href="/gallery.css?v=1">'
            + '<h1>Heat pump gallery</h1>'
            + f'<p class="sub gal-intro">Browse heat pumps by what they look like. Many units read the same in a spec table but look very different on a wall or in a garden, so this view leads with the photo. {n_photo:,} products from {n_mfr_photo} manufacturers have a photo. Filter by the basics, then open any unit for its full specification.</p>'
            + f'<div class="gal-filters" id="gal-filters">{filters}</div>'
            + f'<p class="gal-count" id="gal-count">{len(first)} photographed models</p>'
            + f'<div class="gal-grid" id="gal-grid">{tiles}</div>'
            + '<p class="gal-more" id="gal-more"></p>'
            + '<p class="trademark-note">Product photos are courtesy of each manufacturer and remain their property. Brand names are trademarks of their respective owners.</p>'
            + '<script src="/gallery.js?v=2" defer></script>')
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Heat pump gallery", "url": url,
          "description": f"Photo gallery of {n_photo:,} heat pumps from {n_mfr_photo} manufacturers.",
          "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{BASE_URL}/"}}
    return page(f"Heat Pump Gallery: Photos of {n_photo:,} Models | {SITE_NAME}",
                f"Browse photos of {n_photo:,} heat pumps from {n_mfr_photo} manufacturers. Filter by capacity, type, refrigerant and brand, then open any model for full specs.",
                url, body, [breadcrumb_jsonld(crumb_items, url), ld], og_image=get_og_image(), active="gallery", wide=True)



# ─── Site information pages (Dec 2026): own URLs for About, Contact, Terms and Privacy ───
# These were previously hash-only views inside the homepage app (/#contact, /#terms).
SITE_EMAIL = "info@heatpumpdatabase.com"
SITE_INFO_UPDATED = "December 2026"

def _info_page(slug, title, h1, desc, body_html, crumb_label):
    url = f"{BASE_URL}/{slug}/"
    crumb_items = [("Home", f"{BASE_URL}/"), (crumb_label, None)]
    body = (crumbs(crumb_items) + f'<div class="article-body info-page"><h1>{h1}</h1>{body_html}</div>')
    ld = {"@context": "https://schema.org", "@type": "WebPage", "name": h1, "url": url, "description": desc,
          "isPartOf": {"@type": "WebSite", "name": SITE_NAME, "url": f"{BASE_URL}/"}}
    return url, page(f"{title} | {SITE_NAME}", desc, url, body, [breadcrumb_jsonld(crumb_items, url), ld])

def render_about_page():
    ads_line = ("The site carries display advertising, served by our ad partner, to help cover running costs. "
                if ADS_PROVIDER else
                "To help cover running costs the site may carry display advertising from a third-party ad partner. ")
    body = f'''
<p class="sub">An independent, free database of heat pumps, built so that every manufacturer is presented the same way.</p>
<h2>Who runs it</h2>
<p>Heat Pump Database is built and maintained by Euan Brownlie, a chartered engineer who works in the energy decarbonisation industry with a particular focus on the design of district heating and cooling systems.</p>
<p>The site is run in a personal capacity. It does not represent the views of, or have the endorsement of, his employer or any affiliated organisation.</p>
<h2>Why it exists</h2>
<p>Heating is one of the hardest parts of decarbonisation to get right, and the choices put in front of homeowners and specifiers are rarely presented fairly. Comparisons are often shaped by whoever is paying for the placement, and the figures that matter most are buried in a datasheet or left out altogether.</p>
<p>This site puts the same specifications, presented the same way, for every manufacturer. It is free to use and will stay that way.</p>
<h2>How the data is checked</h2>
<p>Specifications are taken from manufacturer datasheets and published technical documentation, and <strong>every data point is checked by a person</strong> before it goes live. Each listing records its source, and where a manufacturer quotes performance at non-standard test conditions, those conditions are stored with the figure so you can compare like with like.</p>
<p>Datasheets get revised and mistakes happen, so every product page has a &ldquo;Suggest a correction&rdquo; link. Corrections are welcome.</p>
<h2>Independence and advertising</h2>
<p>{ads_line}Advertising never affects which products are listed, how they are ranked, or what data is shown. Rankings on the <a href="{BASE_URL}/best/">best heat pumps</a> pages are calculated from published specifications only, and nobody can pay to be included or to move up. Some links to retailers may earn a small commission; they are marked as sponsored links and do not affect rankings either.</p>
<p>How we handle cookies and personal data is set out in our <a href="{BASE_URL}/privacy-policy/">privacy policy</a>.</p>
<h2>Get in touch</h2>
<p>For data submissions, corrections or anything else, see the <a href="{BASE_URL}/contact/">contact page</a> or email <a href="mailto:{SITE_EMAIL}">{SITE_EMAIL}</a>.</p>'''
    return _info_page("about", "About Us", "About Heat Pump Database",
                      "Who runs Heat Pump Database, why it exists, how every specification is checked, and how the site stays independent of manufacturers and advertisers.",
                      body, "About")

def render_contact_page():
    body = f'''
<p class="sub">We aim to reply within two working days.</p>
<p><a class="cta" href="mailto:{SITE_EMAIL}">Email {SITE_EMAIL} &rarr;</a></p>
<h2>Data submissions and manufacturer updates</h2>
<p>If you are a heat pump manufacturer or distributor and would like your products included, or would like to verify and update existing listings, please get in touch. We welcome official datasheets, technical specifications and product catalogues.</p>
<h2>Corrections</h2>
<p>Spotted an error, updated specifications or a discontinued model? Tell us the product, the field that needs correcting and your source, and we will review and update it promptly. Every product page also has a &ldquo;Suggest a correction&rdquo; link that pre-fills these details.</p>
<h2>General enquiries</h2>
<p>For questions about using the database, partnerships, data access or anything else, email the address above.</p>
<h2>Advertising and partnerships</h2>
<p>Advertising enquiries are welcome, but adverts are always kept separate from the data: nobody can pay to be listed, ranked or described differently. See <a href="{BASE_URL}/about/">About</a> for how the site stays independent.</p>
<p class="trademark-note">Heat Pump Database is operated in a personal capacity and does not represent the views of, or have the endorsement of, the operator&rsquo;s employer or any affiliated organisation.</p>'''
    return _info_page("contact", "Contact Us", "Contact us",
                      "Contact Heat Pump Database: submit manufacturer data, report a correction to a product listing, or ask a general question. We aim to reply within two working days.",
                      body, "Contact")

def render_terms_page():
    sec = [
        ("1. Overview", "This website provides a searchable database of heat pump products available in the UK market, alongside technical guidance and educational content. It is intended for informational and comparison purposes only."),
        ("2. Informational use only", "All content, including product specifications, performance data and technical articles, is provided for general information purposes only. While reasonable efforts are made to ensure accuracy by sourcing data from manufacturer datasheets and official documentation, no guarantee is given regarding completeness, reliability or suitability for any particular technical, commercial or operational use."),
        ("3. No professional advice", "The information on this website does not constitute engineering, installation, commercial, legal or regulatory advice. Product specifications should always be verified directly with the manufacturer before making purchasing or design decisions. Users should seek appropriate professional guidance, including MCS-certified installers and qualified engineers, before specifying, purchasing or installing heat pump equipment."),
        ("4. Data sources and accuracy", "Product data is compiled from publicly available manufacturer datasheets, product information sheets and official brochures. Specifications including COP, capacity, noise levels, dimensions and other performance metrics are reproduced as published by manufacturers at their stated test conditions. Actual installed performance will vary depending on site conditions, system design and operating parameters. No warranty is given as to data accuracy, completeness or currency; manufacturers may update specifications without notice."),
        ("5. Acceptable use", "Users of this website agree to the following conditions: no misuse or misrepresentation of data presented on this site; no scraping, harvesting or automated extraction of data for commercial redistribution; no interference with site functionality or security; and retention of attribution and disclaimers when sharing or referencing content from this site."),
        ("6. Intellectual property", "The design, layout, code and editorial content of this website are owned by the site operator unless otherwise stated. Product names, model numbers and manufacturer trademarks remain the property of their respective owners. Product specification data is sourced from manufacturer publications and remains subject to the original rights and licences of those manufacturers. Product photographs are used with permission or under the manufacturer&rsquo;s terms and remain their property."),
        ("7. Third-party links and advertising", "This website contains links to third-party websites and resources, and may display adverts served by third parties. These are provided for convenience or to fund the site and do not imply endorsement. Some retailer links may earn a commission and are marked as sponsored. We have no control over the content, availability or privacy practices of linked or advertised sites and accept no responsibility for them. Advertising never influences listings, rankings or data."),
        ("8. Limitation of liability", "The operators of this website accept no liability for any loss, damage or expense arising from the use of, or reliance upon, any information provided on this site. This includes but is not limited to errors or omissions in product data, decisions made based on comparison results, or any consequential losses arising from equipment selection or installation. Use of this website is entirely at your own risk."),
        ("9. Privacy and cookies", f'How we use cookies and handle personal data is explained in our <a href="{BASE_URL}/privacy-policy/">privacy policy</a>. Non-essential cookies are only set after you give consent, and you can change your choice at any time.'),
        ("10. Changes to these terms", "These terms may be updated from time to time. Continued use of this website following any changes constitutes acceptance of the revised terms. The date of the most recent update is shown below."),
        ("11. Contact", f'For queries about these terms, or to report inaccurate product data, contact <a href="mailto:{SITE_EMAIL}">{SITE_EMAIL}</a>.'),
    ]
    body = "".join(f"<h2>{h}</h2><p>{t}</p>" for h, t in sec) + f'<p class="trademark-note">Heat Pump Database &middot; Terms of use &middot; Last updated {SITE_INFO_UPDATED}</p>'
    return _info_page("terms", "Terms of Use", "Terms of use",
                      "Terms of use for Heat Pump Database: informational use only, data sources and accuracy, acceptable use, intellectual property, advertising, liability and privacy.",
                      body, "Terms of use")

def render_privacy_page():
    if ADS_PROVIDER:
        ads = (f'<p>We show adverts provided by {esc(ADS_PROVIDER)} and its advertising partners. With your consent, they use cookies and similar technologies to show adverts that may be relevant to you, measure how adverts perform and prevent fraud. If you do not consent, you may still see adverts, but they will not be personalised. Your choice is collected by Google&rsquo;s consent message, which appears when you first visit, and you can change it at any time with the <a href="#" onclick="cookieSettings();return false">cookie settings</a> link.</p>'
               f'<p>{esc(ADS_PROVIDER)} acts as an independent controller for the data it processes. '
               + (f'<a href="{ADS_PROVIDER_POLICY_URL}" rel="nofollow noopener" target="_blank">How Google uses data from sites that use its advertising services</a> explains this in more detail and how to opt out.</p>' if "Google" in ADS_PROVIDER else 'Its own privacy policy explains how it uses personal data and how to opt out.</p>'))
    else:
        ads = ('<p>We do not currently show adverts. If we start to show adverts from an ad partner, this policy will be updated before they go live to explain which partner is used, what cookies they set and how to opt out, and adverts that use cookies will only be personalised if you give consent.</p>')
    body = f'''
<p class="sub">This policy explains what personal data Heat Pump Database collects, why, and the choices you have. Last updated {SITE_INFO_UPDATED}.</p>
<h2>Who we are</h2>
<p>Heat Pump Database (heatpumpdatabase.com) is operated by Euan Brownlie in a personal capacity, based in the United Kingdom. For anything relating to your data, contact <a href="mailto:{SITE_EMAIL}">{SITE_EMAIL}</a>.</p>
<h2>The short version</h2>
<ul>
<li>There are no accounts, sign-ups or forms that collect your details on this site.</li>
<li>Analytics and advertising cookies are only set if you consent in the cookie message shown on your first visit.</li>
<li>Your comparisons, filters and unit choices are stored only in your own browser.</li>
<li>We never sell your personal data.</li>
</ul>
<h2>What we collect and why</h2>
<p><strong>Analytics (only with your consent).</strong> If you consent, we use Google Analytics 4 to understand how the site is used: which pages are visited, how people arrive, roughly where they are (country or city level), the type of device and browser, and which links are clicked, including links to manufacturers and retailers. This helps us improve the site. Google Analytics does not give us your name or contact details. If you do not consent, Google Analytics sets no cookies and receives only basic, cookieless signals (such as a page view) that cannot identify you. Lawful basis: your consent.</p>
<p><strong>Information stored in your browser.</strong> The site saves some settings in your browser&rsquo;s local storage so they work as you expect: your unit preference (metric or imperial), products you add to compare, and filter settings. This information stays on your device and is not sent to us. Lawful basis: it is strictly necessary to provide features you ask for.</p>
<p><strong>Hosting.</strong> The site is hosted on GitHub Pages. Like any web host, GitHub processes technical data such as your IP address to deliver pages and keep the service secure. Lawful basis: our legitimate interest in running a secure, working website.</p>
<p><strong>Emails.</strong> If you email us, we use your email address and message only to reply and, where relevant, to update listings. We keep correspondence only as long as needed for that purpose.</p>
<h2>Advertising</h2>
{ads}
<h2>Cookies we use</h2>
<table><thead><tr><th>Name</th><th>Provider</th><th>Purpose</th><th>Duration</th></tr></thead><tbody>
<tr><td>FCCDCF, FCNEC</td><td>Google (consent message)</td><td>Remember your cookie choice</td><td>Up to 13 months</td></tr>
<tr><td>Unit, compare and filter settings (local storage)</td><td>Heat Pump Database</td><td>Remember your preferences</td><td>Until you clear them</td></tr>
<tr><td>_ga, _ga_*</td><td>Google Analytics</td><td>Distinguish visitors and sessions (only after consent)</td><td>Up to 2 years</td></tr>
<tr><td>__gads, __gpi, __eoi, IDE and similar</td><td>Google AdSense</td><td>Show, measure and personalise adverts and prevent fraud (personalisation only after consent)</td><td>Up to 13 months</td></tr>
</tbody></table>
<h2>Sharing and international transfers</h2>
<p>We share data only with the service providers named in this policy. Google may process analytics data outside the UK, including in the United States, under safeguards recognised by UK data protection law. We do not sell personal data.</p>
<h2>How long data is kept</h2>
<p>Google Analytics data is kept for the retention period set in our account and is then deleted automatically. Information in your browser stays until you clear it.</p>
<h2>Your rights</h2>
<p>Under UK data protection law you have the right to access, correct or delete your personal data, to object to or restrict its use, and to withdraw consent at any time. To exercise these rights, email <a href="mailto:{SITE_EMAIL}">{SITE_EMAIL}</a>. If you are unhappy with how we handle your data, you can complain to the Information Commissioner&rsquo;s Office at <a href="https://ico.org.uk/make-a-complaint/" rel="nofollow noopener" target="_blank">ico.org.uk</a>.</p>
<h2>Changing your cookie choice</h2>
<p>You can change or withdraw your consent at any time: <a href="#" onclick="cookieSettings();return false">open cookie settings</a>. This reopens the consent message so you can update your choice.</p>
<h2>Children</h2>
<p>This site is intended for adults researching heating systems and is not directed at children.</p>
<h2>Changes to this policy</h2>
<p>We will update this page if our use of personal data changes, for example if we add advertising or new tools, and change the date at the top.</p>'''
    return _info_page("privacy-policy", "Privacy Policy", "Privacy policy",
                      "How Heat Pump Database uses cookies and personal data: consent-based analytics, settings stored in your browser, hosting, advertising and your rights under UK data protection law.",
                      body, "Privacy policy")

# ─── Advertising set-up (Dec 2026) ───
# Ads are switched on by setting ADS_PROVIDER and pasting the script from the ad
# partner's dashboard into ADS_HEAD_SNIPPET; the build then adds it to the <head>
# of every page except those whose path starts with an entry in ADS_EXCLUDE_PATHS.
# ADS_TXT_LINES is written to /ads.txt (one entry per line) when not empty.
# Switching ads off again: set ADS_PROVIDER = None and rebuild.
ADS_PROVIDER = "Google AdSense"  # set to None to switch ads off
ADS_HEAD_SNIPPET = '<script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3304219927558845" crossorigin="anonymous"></script>'
ADS_EXCLUDE_PATHS = ["*/data-sheet/"]  # path prefixes with no ads; "*text" = any path containing text (printable data sheets excluded)
ADS_TXT_LINES = ["google.com, pub-3304219927558845, DIRECT, f08c47fec0942fa0"]
ADS_PROVIDER_POLICY_URL = "https://policies.google.com/technologies/ads"  # partner's own ads privacy page
ADS_MARK_START, ADS_MARK_END = "<!-- ads:start -->", "<!-- ads:end -->"

# Fixed ad placements (Dec 2026, "Option A" on every page type). Slot numbers come from
# AdSense ad units; leave a slot "" to switch that placement off.
AD_CLIENT = "ca-pub-3304219927558845"
AD_SLOTS = {
    "product":  "8092217080",   # HPD product - below spec   (product pages, after the spec table)
    "home":     "7928565556",   # HPD home - results tile    (homepage results grid, position 7)
    "article":  "1913821545",   # HPD article - mid          (knowledge guides and news articles)
    "best":     "4312608384",   # HPD best - after winner    (best pages)
    "gallery":  "8307693713",   # HPD gallery - grid tile    (gallery, after two rows)
    "tools":    "4121036692",   # HPD tools - below results  (finder, size and noise calculators)
    "listings": "8858503848",   # HPD listings - after first block (manufacturer, cylinder, type pages)
}
AD_SLOT_MARK = ("<!-- adslot:start -->", "<!-- adslot:end -->")
AD_CSS = (".hpd-ad{margin:26px auto;max-width:970px;min-height:130px;text-align:center;clear:both}"
          ".hpd-ad-label{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:#7C8C87;margin:0 0 6px}"
          ".hpd-ad ins{display:block}"
          ".hpd-ad:has(ins[data-ad-status=unfilled]){display:none}"
          ".hpd-ad-tile{margin:0;max-width:none;min-height:0;border:1px solid #E3EDE8;border-radius:12px;background:#fff;padding:10px;display:flex;flex-direction:column;justify-content:center;align-items:center}.hpd-ad-tile ins{display:inline-block}"
          "@media(max-width:640px){.hpd-ad{min-height:280px}.hpd-ad-tile{min-height:0}}")
AD_JS = """window.HPD_AD_CLIENT=%(client)s;window.HPD_AD_SLOTS=%(slots)s;
window.hpdAdNode=function(key){var s=(window.HPD_AD_SLOTS||{})[key];if(!s)return null;window.__hpdAds=window.__hpdAds||{};
if(!window.__hpdAds[key]){var d=document.createElement('div');d.className='hpd-ad hpd-ad-tile';d.id='hpd-ad-'+key;
d.innerHTML='<div class="hpd-ad-label">Advertisement</div><ins class="adsbygoogle" style="display:inline-block" data-ad-client="'+window.HPD_AD_CLIENT+'" data-ad-slot="'+s+'"></ins>';window.__hpdAds[key]=d;}
return window.__hpdAds[key];};
/* Grid tiles use a fixed ad size (largest of 300x250 / 250x250 / 200x200 that fits the tile when it first
   shows), because AdSense sizes an ad once and never resizes it. If the window is later narrowed so the
   ad no longer fits its column, the tile spans two columns instead of the ad spilling out of it. */
window.hpdAdFit=function(node){if(!node||!node.__adw||!node.parentNode)return;node.style.gridColumn='';var g=node.parentNode,cols=getComputedStyle(g).gridTemplateColumns.split(' ').length;
var gap=parseFloat(getComputedStyle(g).columnGap)||0,col=(g.clientWidth-gap*(cols-1))/cols;node.style.gridColumn=(col-22<node.__adw&&cols>1)?'span 2':'';};
window.hpdAdPush=function(node){if(!node||node.__pushed||!node.offsetWidth)return;var ins=node.querySelector('ins.adsbygoogle'),w=node.clientWidth-22;
var sz=w>=300?[300,250]:w>=250?[250,250]:[200,200];ins.style.width=sz[0]+'px';ins.style.height=sz[1]+'px';node.__adw=sz[0];node.__pushed=true;
try{(window.adsbygoogle=window.adsbygoogle||[]).push({});}catch(e){}
if(!window.__hpdFitOn){window.__hpdFitOn=1;var t;window.addEventListener('resize',function(){clearTimeout(t);t=setTimeout(function(){for(var k in (window.__hpdAds||{}))window.hpdAdFit(window.__hpdAds[k]);},150);});}};"""

def ad_unit_html(key):
    slot = AD_SLOTS.get(key)
    if not slot:
        return ""
    return (f'{AD_SLOT_MARK[0]}<div class="hpd-ad"><div class="hpd-ad-label">Advertisement</div>'
            f'<ins class="adsbygoogle" style="display:block" data-ad-client="{AD_CLIENT}" data-ad-slot="{slot}" '
            f'data-ad-format="auto" data-full-width-responsive="true"></ins>'
            f'<script>(adsbygoogle=window.adsbygoogle||[]).push({{}});</script></div>{AD_SLOT_MARK[1]}')

def _insert_before(html, idx, block):
    return html[:idx] + block + html[idx:] if idx >= 0 and block else html

def place_ad_slots(path, html):
    """Insert the fixed ad unit for this page type (Option A placements). Returns html."""
    main_s = html.find("<main>"); main_e = html.find("</div></main>")
    if main_s < 0 or main_e < 0:
        return html
    def h2s(cls=None, exclude=("Related news",)):
        out = []
        for m in re.finditer(r'<h2\b[^>]*>', html[main_s:main_e]):
            tag = m.group(0); i = main_s + m.start()
            if cls and cls not in tag:
                continue
            txt = re.sub(r"<[^>]+>", "", html[i:i + 200])[:40]
            if any(txt.strip().startswith(x) for x in exclude):
                continue
            out.append(i)
        return out
    if re.fullmatch(r"/products/[^/]+/", path):
        sp = html.find('class="spec"', main_s, main_e)
        nxt = html.find('<h2 class="sec"', sp if sp > 0 else main_s, main_e)
        return _insert_before(html, nxt if nxt > 0 else main_e, ad_unit_html("product"))
    if path.startswith("/knowledge/") and path != "/knowledge/" or re.fullmatch(r"/news/[^/]+/", path):
        hs = h2s()
        if len(hs) >= 2:
            return _insert_before(html, hs[len(hs) // 2], ad_unit_html("article"))
        return _insert_before(html, main_e, ad_unit_html("article"))
    if path == "/best/":
        hs = h2s("sec")
        return _insert_before(html, hs[1] if len(hs) > 1 else main_e, ad_unit_html("best"))
    if re.fullmatch(r"/best/[^/]+/", path):
        hs = h2s("sec")
        return _insert_before(html, hs[0] if hs else main_e, ad_unit_html("best"))
    if path in ("/heat-pump-finder/", "/heat-pump-size-calculator/", "/heat-pump-noise-calculator/", "/heat-pump-comparison/"):
        return _insert_before(html, main_e, ad_unit_html("tools"))
    if path.startswith(("/manufacturers/", "/types/", "/cylinders/")):
        blk = ad_unit_html("listings")
        if re.fullmatch(r"/cylinders/[^/]+/", path):          # single cylinder: after the spec table
            sp = html.find('class="spec"', main_s, main_e)
            nxt = html.find('<h2 class="sec"', sp if sp > 0 else main_s, main_e)
            return _insert_before(html, nxt if nxt > 0 else main_e, blk)
        if path == "/cylinders/":                                # browse page: below the results
            az = html.find('<details class="cyl-az"', main_s, main_e)
            return _insert_before(html, az if az > 0 else main_e, blk)
        if path == "/manufacturers/":                            # after the manufacturer grid
            g = html.find('id="mfr-grid"', main_s, main_e)
            nxt = html.find('<h2 class="sec"', g if g > 0 else main_s, main_e)
            return _insert_before(html, nxt if nxt > 0 else main_e, blk)
        if re.fullmatch(r"/manufacturers/[^/]+/", path):       # after the model table
            t = html.find('<table class="list"', main_s, main_e)
            te = html.find('</table>', t, main_e) if t > 0 else -1
            return _insert_before(html, te + len('</table>') if te > 0 else main_e, blk)
        hs = h2s("sec")                                          # type pages: after the first manufacturer block
        return _insert_before(html, hs[1] if len(hs) > 1 else main_e, blk)
    return html

def apply_ads_to_html():
    """Add (or remove) the ad partner's script on every built HTML page, idempotently.
    Runs over the whole output, including the hand-maintained index.html."""
    on = bool(ADS_PROVIDER and ADS_HEAD_SNIPPET.strip())
    pat = re.compile(re.escape(ADS_MARK_START) + r".*?" + re.escape(ADS_MARK_END) + r"\n?", re.S)
    slot_pat = re.compile(re.escape(AD_SLOT_MARK[0]) + r".*?" + re.escape(AD_SLOT_MARK[1]), re.S)
    changed = 0
    for dirpath, dirnames, files in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in ("app-sections", "product-images", "news-images", "logos", "images")]
        for fn in files:
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(dirpath, fn)
            rel = "/" + os.path.relpath(fp, ROOT).replace(os.sep, "/")
            path = rel[: -len("index.html")] if rel.endswith("/index.html") else rel
            html = open(fp, encoding="utf-8").read()
            new = pat.sub("", html)
            new = slot_pat.sub("", new)
            if on and 'http-equiv="refresh"' not in new and not any((x[1:] in path) if x.startswith('*') else path.startswith(x) for x in ADS_EXCLUDE_PATHS) and "</head>" in new:
                extra = (f"\n<style>{AD_CSS}</style>\n<script>" + AD_JS % {"client": json.dumps(AD_CLIENT), "slots": json.dumps({k: v for k, v in AD_SLOTS.items() if v})} + "</script>")
                new = new.replace("</head>", f"{ADS_MARK_START}\n{ADS_HEAD_SNIPPET.strip()}{extra}\n{ADS_MARK_END}\n</head>", 1)
                new = place_ad_slots(path, new)
            if new != html:
                open(fp, "w", encoding="utf-8").write(new); changed += 1
    ads_txt = os.path.join(ROOT, "ads.txt")
    if ADS_TXT_LINES:
        write(ads_txt, "\n".join(ADS_TXT_LINES).strip() + "\n")
    print(f"Ads: {'ON (' + ADS_PROVIDER + ')' if on else 'off'}; {changed} HTML file(s) updated; ads.txt {'written' if ADS_TXT_LINES else 'not configured'}.")

def main():
    with open(DATA, encoding="utf-8") as f:
        products = json.load(f)
    apply_bus_pel(products)

    # clean previously generated output
    global TOTAL_PRODUCTS
    TOTAL_PRODUCTS = len(products)

    for d in GENERATED_DIRS:
        shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)

    # assign unique slugs
    seen = {}
    for p in products:
        base = slugify(f"{p.get('manufacturer','')} {p.get('model','')}")
        slug = base
        if slug in seen:
            slug = f"{base}-{p.get('id','')}"
            k = 2
            while slug in seen:
                slug = f"{base}-{p.get('id','')}-{k}"; k += 1
        seen[slug] = True
        p["_slug"] = slug
    compute_ranges(products)

    # Derived £/kW (peak heating capacity) figure, used by the residential
    # best-of "value" rankings below. Uses the midpoint of price_min/price_max
    # where both are known, otherwise whichever one is available. Only set
    # when both a price and a peak capacity (cap_max) exist.
    for p in products:
        pmin, pmax, cap = p.get("price_min"), p.get("price_max"), p.get("cap_max")
        price = None
        if pmin is not None and pmax is not None:
            price = (pmin + pmax) / 2
        elif pmin is not None:
            price = pmin
        elif pmax is not None:
            price = pmax
        if price is not None and cap:
            p["gbp_per_kw"] = round(price / cap)

    by_mfr, by_type = {}, {}
    for p in products:
        by_mfr.setdefault(p.get("manufacturer", ""), []).append(p)
        by_type.setdefault(p.get("hp_type"), []).append(p)
    compute_type_links(products)
    cylinders = load_cylinders(products)
    # news <-> product index (product pages "In the news", related-news scoring)
    for p in products:
        NEWS_PID_MFR[p.get("id")] = p.get("manufacturer")
    for a in sorted(load_news(), key=lambda a: str(a.get("date") or ""), reverse=True):
        for i in a.get("product_ids") or []:
            NEWS_BY_PID.setdefault(i, []).append(a)

    # --- Per-page content fingerprints, for sitemap.xml <lastmod> ---
    # See _lastmod_hash() above. product_hash_by_id lets every page that lists
    # or aggregates products (manufacturer/category/best-of pages) derive its
    # own fingerprint from exactly the product data it displays, so it only
    # gets a fresh lastmod when a product it actually shows has changed.
    product_hash_by_id = {
        p.get("id"): _lastmod_hash(_with_reviews(p, {k: v for k, v in p.items() if k != "_slug"})
                                   if not CYL_BY_HP.get(p.get("id")) else
                                   [_with_reviews(p, {k: v for k, v in p.items() if k != "_slug"}),
                                    sorted(c["_slug"] for c in CYL_BY_HP[p.get("id")])])
        for p in products
    }
    lastmod_path = os.path.join(ROOT, "lastmod.json")
    try:
        with open(lastmod_path, encoding="utf-8") as f:
            prev_lastmod = json.load(f)   # read-only snapshot from the last build
    except FileNotFoundError:
        prev_lastmod = {}
    lastmod_cache = {}   # freshly rebuilt this run, written out at the end

    def _lastmod_for(url, page_hash):
        """Return this URL's lastmod date: today's date if its content hash is
        new or changed since the *last build* (never against updates made
        earlier in this same run), otherwise the date already on record - so
        the sitemap only claims a page changed when it really did."""
        prev = prev_lastmod.get(url)
        date = TODAY if (not prev or prev.get("hash") != page_hash) else prev["date"]
        lastmod_cache[url] = {"hash": page_hash, "date": date}
        return date

    refresh_home_page(products, by_mfr)
    urls = [f"{BASE_URL}/"]
    with open(os.path.join(ROOT, "index.html"), "rb") as f:
        _lastmod_for(f"{BASE_URL}/", hashlib.sha256(f.read()).hexdigest()[:16])

    # product pages
    for p in products:
        write(os.path.join(ROOT, "products", p["_slug"], "index.html"),
              render_product(p, by_mfr, by_type))
        write(os.path.join(ROOT, "products", p["_slug"], "data-sheet", "index.html"),
              render_datasheet(p))
        url = f"{BASE_URL}/products/{p['_slug']}/"
        urls.append(url)
        _lastmod_for(url, product_hash_by_id[p.get("id")])

    # --- Slug history & redirect stubs ---
    # A product's URL slug is derived from its manufacturer+model text, so any time
    # that text is corrected (e.g. fixing a generic name that collided with sibling
    # products - see the MasterTherm/CTC/Grant cases), the URL changes. This site has
    # no server-side redirect support (static GitHub Pages hosting), so without this,
    # every corrected product silently orphans its previously-indexed URL: Google
    # keeps it in the index pointing at a 404 forever. slug_history.json persists
    # every slug a product has ever had; any historical slug no longer claimed by a
    # live product gets a lightweight redirect stub (meta-refresh + canonical) so
    # search engines consolidate to the current URL instead of hard-404ing.
    history_path = os.path.join(ROOT, "slug_history.json")
    try:
        with open(history_path, encoding="utf-8") as f:
            slug_history = json.load(f)
    except FileNotFoundError:
        slug_history = {}

    for p in products:
        pid = str(p.get("id", ""))
        hist = slug_history.setdefault(pid, [])
        if p["_slug"] not in hist:
            hist.append(p["_slug"])

    with open(history_path, "w", encoding="utf-8") as f:
        json.dump(slug_history, f, indent=2, ensure_ascii=False)

    current_slugs = {p["_slug"] for p in products}
    current_url_by_id = {str(p.get("id", "")): f"{BASE_URL}/products/{p['_slug']}/" for p in products}
    redirect_count = 0
    for pid, hist in slug_history.items():
        target = current_url_by_id.get(pid)
        if not target:
            continue  # product no longer exists at all; nothing to redirect to
        for old_slug in hist:
            if old_slug in current_slugs:
                continue  # still a live slug (current, or reused/claimed by another product)
            stub = (f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
                    f"<title>Redirecting\u2026 | {SITE_NAME}</title>"
                    f"<link rel=\"canonical\" href=\"{target}\">"
                    f"<meta http-equiv=\"refresh\" content=\"0; url={target}\">"
                f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{target}\")</script>"
                    f"</head><body><p>This page has moved. "
                    f"<a href=\"{target}\">Continue to the updated page</a>.</p></body></html>")
            write(os.path.join(ROOT, "products", old_slug, "index.html"), stub)
            redirect_count += 1

    # legacy (pre-slug-history) product URLs from Search Console - see LEGACY_PRODUCT_REDIRECTS
    _url_by_int_id = {p.get("id"): f"{BASE_URL}/products/{p['_slug']}/" for p in products}
    _mfr_names = {p.get("manufacturer") for p in products}
    legacy_product_redirects = 0
    for old_slug, (kind, val) in LEGACY_PRODUCT_REDIRECTS.items():
        if old_slug in current_slugs:
            continue
        if kind == "id":
            target = _url_by_int_id.get(val)
        else:
            target = f"{BASE_URL}/manufacturers/{slugify(val)}/" if val in _mfr_names else f"{BASE_URL}/manufacturers/"
        if not target:
            target = f"{BASE_URL}/manufacturers/"
        stub = (f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
                f"<title>Redirecting\u2026 | {SITE_NAME}</title>"
                f"<link rel=\"canonical\" href=\"{target}\">"
                f"<meta http-equiv=\"refresh\" content=\"0; url={target}\">"
                f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{target}\")</script>"
                f"</head><body><p>This page has moved. "
                f"<a href=\"{target}\">Continue to the updated page</a>.</p></body></html>")
        write(os.path.join(ROOT, "products", old_slug, "index.html"), stub)
        legacy_product_redirects += 1

    # 404.html - GitHub Pages serves this for any missing URL (with a 404 status).
    _nf_body = (f'<h1>Page not found</h1>'
                f'<p class="sub">The page you were looking for has moved or no longer exists.</p>'
                f'<p>Product pages are sometimes renamed when we correct a model name. Try one of these:</p>'
                f'<div class="best-toc">'
                f'<a href="{BASE_URL}/">Search all heat pumps</a>'
                f'<a href="{BASE_URL}/manufacturers/">Browse by manufacturer</a>'
                f'<a href="{BASE_URL}/best/">Best heat pump rankings</a>'
                f'<a href="{BASE_URL}/heat-pump-size-calculator/">Size calculator</a>'
                f'<a href="{BASE_URL}/knowledge/what-is-a-heat-pump/">What is a heat pump?</a>'
                f'</div>')
    _nf = page(f"Page not found | {SITE_NAME}", "This page could not be found.", f"{BASE_URL}/", _nf_body, [])
    _nf = _nf.replace('<head>', '<head>\n<meta name="robots" content="noindex">', 1)
    write(os.path.join(ROOT, "404.html"), _nf)

    # cylinder pages + index (cylinders.json)
    _pid = {p.get("id"): p for p in products}
    for c in cylinders:
        write(os.path.join(ROOT, "cylinders", c["_slug"], "index.html"), render_cylinder(c, _pid))
        url = f"{BASE_URL}/cylinders/{c['_slug']}/"
        urls.append(url)
        _lastmod_for(url, _lastmod_hash(c))
    # cylinder slug history: redirect old cylinder URLs (e.g. after a manufacturer rename) to the current page
    _cyl_hist_path = os.path.join(ROOT, "cyl_slug_history.json")
    try:
        _cyl_hist = json.load(open(_cyl_hist_path, encoding="utf-8"))
    except FileNotFoundError:
        _cyl_hist = {}
    for c in cylinders:
        _h = _cyl_hist.setdefault(str(c["id"]), [])
        if c["_slug"] not in _h:
            _h.append(c["_slug"])
    json.dump(_cyl_hist, open(_cyl_hist_path, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    _cyl_now = {c["_slug"] for c in cylinders}
    _cyl_url = {str(c["id"]): f"{BASE_URL}/cylinders/{c['_slug']}/" for c in cylinders}
    _cyl_redirects = 0
    for _cid, _h in _cyl_hist.items():
        _t = _cyl_url.get(_cid)
        if not _t:
            continue
        for _old in _h:
            if _old in _cyl_now:
                continue
            write(os.path.join(ROOT, "cylinders", _old, "index.html"),
                  f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\"><title>Redirecting\u2026 | {SITE_NAME}</title>"
                  f"<link rel=\"canonical\" href=\"{_t}\"><meta http-equiv=\"refresh\" content=\"0; url={_t}\">"
                  f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{_t}\")</script></head>"
                  f"<body><p>This page has moved. <a href=\"{_t}\">Continue to the updated page</a>.</p></body></html>")
            _cyl_redirects += 1
    print(f"Wrote {_cyl_redirects} redirect stub(s) for renamed cylinder pages.")
    if cylinders:
        # compact hp-id -> cylinders map for the homepage product modal (and ?hpid= on /cylinders/)
        _cl = sorted(cylinders, key=lambda c: (c.get("cylinder_type") or "", c.get("volume_nominal_l") if isinstance(c.get("volume_nominal_l"), (int, float)) else 9e9, c.get("model") or ""))
        _ix = {c["_slug"]: k for k, c in enumerate(_cl)}
        write(os.path.join(ROOT, "cylinders-by-hp.json"), json.dumps({
            "c": [[c["_slug"], c.get("manufacturer"), c.get("model"), c.get("cylinder_type"),
                   c.get("volume_nominal_l") if isinstance(c.get("volume_nominal_l"), (int, float)) else None] for c in _cl],
            "h": {str(hid): [_ix[c["_slug"]] for c in sorted(cs, key=lambda c: _ix[c["_slug"]])] for hid, cs in CYL_BY_HP.items()},
        }, ensure_ascii=False, separators=(",", ":")))
        write(os.path.join(ROOT, "cylinders-data.json"),
              json.dumps(cylinders_browse_data(cylinders, products), ensure_ascii=False, separators=(",", ":")))
        write(os.path.join(ROOT, "cylinders", "index.html"), render_cylinders_index(cylinders))
        url = f"{BASE_URL}/cylinders/"
        urls.append(url)
        _lastmod_for(url, _lastmod_hash(sorted(c["_slug"] for c in cylinders)))

    # site information pages
    for _r in (render_about_page, render_contact_page, render_terms_page, render_privacy_page):
        _u, _html = _r()
        write(os.path.join(ROOT, _u.replace(BASE_URL, "").strip("/"), "index.html"), _html)
        urls.append(_u)
        _lastmod_for(_u, _lastmod_hash(_html))

    # /heat-pump-gallery/ (own URL for the photo gallery)
    _gal = gallery_data(products)
    _pre = "/" + PRODUCT_IMAGE_OUT_DIR + "/"
    _gjs = {"pre": _pre, "lg": {m: _gal_rel(get_logo_url(m)) for m in sorted({d["m"] for d in _gal if d.get("m")})},
            "p": [dict(d, im=[u[len(_pre):] if u.startswith(_pre) else u for u in d["im"]]) if d.get("im") else d for d in _gal]}
    write(os.path.join(ROOT, "gallery-data.json"), json.dumps(_gjs, ensure_ascii=False, separators=(",", ":")))
    write(os.path.join(ROOT, "heat-pump-gallery", "index.html"), render_gallery_page(products, _gal))
    _gurl = f"{BASE_URL}/heat-pump-gallery/"
    urls.append(_gurl)
    _lastmod_for(_gurl, _lastmod_hash([(d["s"], d.get("im")) for d in _gal]))

    # manufacturer pages + index
    for m, ps in by_mfr.items():
        write(os.path.join(ROOT, "manufacturers", slugify(m), "index.html"),
              render_manufacturer(m, ps))
        url = f"{BASE_URL}/manufacturers/{slugify(m)}/"
        urls.append(url)
        _lastmod_for(url, _lastmod_hash(sorted(product_hash_by_id[p.get("id")] for p in ps)))
    # redirect stubs for merged manufacturer names (LEGACY_MFR_REDIRECTS)
    for old_m, new_m in LEGACY_MFR_REDIRECTS.items():
        if new_m not in by_mfr or old_m in by_mfr or slugify(old_m) == slugify(new_m):
            continue
        target_url = f"{BASE_URL}/manufacturers/{slugify(new_m)}/"
        write(os.path.join(ROOT, "manufacturers", slugify(old_m), "index.html"),
              f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
              f"<title>Redirecting\u2026 | {SITE_NAME}</title><link rel=\"canonical\" href=\"{target_url}\">"
              f"<meta http-equiv=\"refresh\" content=\"0; url={target_url}\">"
              f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{target_url}\")</script>"
              f"</head><body><p>This page has moved. <a href=\"{target_url}\">Continue to the updated page</a>.</p></body></html>")
    write(os.path.join(ROOT, "manufacturers", "index.html"),
          render_manufacturers_index(by_mfr))
    url = f"{BASE_URL}/manufacturers/"
    urls.append(url)
    _lastmod_for(url, _lastmod_hash(sorted(by_mfr.keys())))

    # model range pages (/ranges/<slug>/) + index
    for r in RANGES:
        write(os.path.join(ROOT, "ranges", r["slug"], "index.html"), render_range(r))
        url = range_url(r)
        urls.append(url)
        _lastmod_for(url, _lastmod_hash(["range-v1"] + [product_hash_by_id[p.get("id")] for p in r["products"]]))
    # range slug history: old range URLs (e.g. after a manufacturer rename) redirect to the range
    # that now holds most of the same products
    _rh_path = os.path.join(ROOT, "range_slug_history.json")
    try:
        _rh = json.load(open(_rh_path, encoding="utf-8"))
    except FileNotFoundError:
        _rh = {}
    for r in RANGES:
        _rh[r["slug"]] = sorted({*(_rh.get(r["slug"]) or []), *[p.get("id") for p in r["products"]]})
    json.dump(_rh, open(_rh_path, "w", encoding="utf-8"), indent=0)
    _live = {r["slug"]: r for r in RANGES}
    _range_redirects = 0
    for _old, _ids in _rh.items():
        if _old in _live:
            continue
        _best = max(RANGES, key=lambda r: len(set(_ids) & {p.get("id") for p in r["products"]}), default=None)
        if not _best or not set(_ids) & {p.get("id") for p in _best["products"]}:
            continue
        _t = range_url(_best)
        write(os.path.join(ROOT, "ranges", _old, "index.html"),
              f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\"><title>Redirecting\u2026 | {SITE_NAME}</title>"
              f"<link rel=\"canonical\" href=\"{_t}\"><meta http-equiv=\"refresh\" content=\"0; url={_t}\">"
              f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{_t}\")</script></head>"
              f"<body><p>This page has moved. <a href=\"{_t}\">Continue to the updated page</a>.</p></body></html>")
        _range_redirects += 1
    print(f"Wrote {_range_redirects} redirect stub(s) for renamed range pages.")
    write(os.path.join(ROOT, "ranges", "index.html"), render_ranges_index())
    url = f"{BASE_URL}/ranges/"
    urls.append(url)
    _lastmod_for(url, _lastmod_hash([r["slug"] for r in RANGES]))
    print(f"Built {len(RANGES)} model range pages.")

    # category pages: source type
    type_pages = []
    for code, label in TYPE_LABEL.items():
        ps = by_type.get(code, [])
        if ps:
            type_pages.append((slugify(label.split(" (")[0] + " heat pumps"),
                               label.split(" (")[0] + " Heat Pumps",
                               f"Compare {len(ps):,} {label.split(' (')[0].lower()} heat pumps for free: "
                               f"full specifications, COP and SCOP data in the {SITE_NAME}.", ps))
    # refrigerant pages
    # Grouped by a normalised key, not the raw string. The data holds the same
    # refrigerant spelled several ways ("R410A" / "R-410A", "R134a" / "R134A",
    # "R454C" / "R-454C"). Grouping on the raw string gave each spelling its own
    # page - two indexed URLs for one refrigerant - and where two spellings
    # slugified to the SAME slug (R134a / R134A), the slug de-dup below kept the
    # first group and silently dropped the other's products from the page.
    # The label shown is the unhyphenated spelling if one exists (the site's
    # convention: R32, R290, R410A), otherwise the most common spelling.
    def ref_key(r):
        return re.sub(r"[^a-z0-9]", "", str(r).lower())
    by_ref, spellings = {}, {}
    for p in products:
        if p.get("refrigerant"):
            k = ref_key(p["refrigerant"])
            by_ref.setdefault(k, []).append(p)
            spellings.setdefault(k, Counter())[p["refrigerant"]] += 1
    for k, ps in list(by_ref.items()):
        sp = spellings[k]
        plain = [s for s in sp if "-" not in s]
        label = max(plain or sp, key=lambda s: (sp[s], s))
        by_ref[label] = by_ref.pop(k)
    for ref, ps in by_ref.items():
        if len(ps) >= 5:
            type_pages.append((slugify(f"{ref} heat pumps"), f"{ref} Heat Pumps",
                               f"Compare {len(ps):,} heat pumps that use {ref} refrigerant: capacity, COP, SCOP, "
                               f"flow temperature and noise for every model. Free, independent specs.", ps))
    # application pages
    by_app = {}
    for p in products:
        if p.get("type"):
            by_app.setdefault(p["type"], []).append(p)
    for app, ps in by_app.items():
        type_pages.append((slugify(f"{app} heat pumps"), f"{app} Heat Pumps",
                           f"Compare {len(ps):,} {app.lower()} heat pumps by capacity, COP, SCOP, refrigerant, "
                           f"flow temperature and noise. Free, independent specifications.", ps))

    seen_type_slugs = set()
    for slug, heading, desc, ps in type_pages:
        if slug in seen_type_slugs:
            continue   # same slug already produced by an earlier grouping pass
        seen_type_slugs.add(slug)
        write(os.path.join(ROOT, "types", slug, "index.html"),
              render_type(slug, heading, desc, ps))
        url = f"{BASE_URL}/types/{slug}/"
        urls.append(url)
        _lastmod_for(url, _lastmod_hash(sorted(product_hash_by_id[p.get("id")] for p in ps)))

    # redirect stubs for legacy category-page slugs (see LEGACY_TYPE_REDIRECTS)
    # - not added to `urls`/sitemap, same as product slug redirects: these
    # exist only so an old indexed/bookmarked URL doesn't hard-404.
    legacy_type_redirects_written = 0
    for old_slug, target_slug in LEGACY_TYPE_REDIRECTS.items():
        if target_slug not in seen_type_slugs or old_slug in seen_type_slugs:
            continue  # target no longer exists, or old_slug is itself a live page now
        target_url = f"{BASE_URL}/types/{target_slug}/"
        stub = (f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
                f"<title>Redirecting\u2026 | {SITE_NAME}</title>"
                f"<link rel=\"canonical\" href=\"{target_url}\">"
                f"<meta http-equiv=\"refresh\" content=\"0; url={target_url}\">"
                f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{target_url}\")</script>"
                f"</head><body><p>This page has moved. "
                f"<a href=\"{target_url}\">Continue to the updated page</a>.</p></body></html>")
        write(os.path.join(ROOT, "types", old_slug, "index.html"), stub)
        legacy_type_redirects_written += 1

    # knowledge guides (static SEO pages generated from the app content)
    kg_count = 0
    for cfg in KNOWLEDGE_PAGES:
        html_ = render_knowledge_page(cfg)
        if html_:
            write(os.path.join(ROOT, "knowledge", cfg["dir"], "index.html"), html_)
            url = f'{BASE_URL}/knowledge/{cfg["dir"]}/'
            urls.append(url)
            _lastmod_for(url, hashlib.sha256(html_.encode("utf-8")).hexdigest()[:16])
            kg_count += 1

    # news (product press releases, site updates, insights)
    news_articles = load_news()
    NEWS_PRODUCTS.update({p["id"]: p for p in products if p.get("_slug")})
    for article in news_articles:
        html_ = render_news_article(article, news_articles)
        write(os.path.join(ROOT, "news", article["slug"], "index.html"), html_)
        url = f'{BASE_URL}/news/{article["slug"]}/'
        urls.append(url)
        _lastmod_for(url, hashlib.sha256(html_.encode("utf-8")).hexdigest()[:16])
    news_index_html = render_news_index(news_articles)
    write(os.path.join(ROOT, "news", "index.html"), news_index_html)
    news_index_url = f"{BASE_URL}/news/"
    urls.append(news_index_url)
    _lastmod_for(news_index_url, hashlib.sha256(news_index_html.encode("utf-8")).hexdigest()[:16])

    # redirect stub: /knowledge/boiler-upgrade-scheme/ was the URL for this guide
    # before it was renamed and expanded into the broader "funding" hub page.
    # It was live (indexed) briefly, so redirect rather than 404 it. Not added
    # to the sitemap, same as the legacy product/type redirects above.
    _bus_redirect_target = f"{BASE_URL}/knowledge/funding/"
    _bus_redirect_stub = (f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
            f"<title>Redirecting\u2026 | {SITE_NAME}</title>"
            f"<link rel=\"canonical\" href=\"{_bus_redirect_target}\">"
            f"<meta http-equiv=\"refresh\" content=\"0; url={_bus_redirect_target}\">"
                f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{_bus_redirect_target}\")</script>"
            f"</head><body><p>This page has moved. "
            f"<a href=\"{_bus_redirect_target}\">Continue to the updated page</a>.</p></body></html>")
    write(os.path.join(ROOT, "knowledge", "boiler-upgrade-scheme", "index.html"), _bus_redirect_stub)

    # The site's ranking destination is now the single consolidated /best/
    # page ("Best Heat Pumps"): the blended composite score at the top,
    # followed by every single-metric BEST_PAGES category as its own
    # stacked section. This replaced the earlier /top-10/ multi-page
    # section (a separate hub plus 9 individual per-metric pages) - the two
    # were showing overlapping rankings on separate URLs, so /top-10/ has
    # been retired in favour of this one page. Old /best/<slug>/ and
    # /top-10/(...)/ URLs get redirect stubs below in case any were
    # indexed or bookmarked.
    best_sections = []
    for cfg in BEST_PAGES:
        pool = [p for p in products if cfg["filter"](p)]
        ranked = sorted(pool, key=cfg["sort"])
        ranked = _dedupe_variants(ranked, cfg["metric"])[:cfg.get("top_n", BEST_TOP_N)]
        if len(ranked) < 5:
            continue
        best_sections.append((cfg, ranked, len(pool)))

    composite_ranked, composite_pool = _composite_ashp_ranking(products)
    write(os.path.join(ROOT, "best", "index.html"),
          render_best_single_page((composite_ranked, composite_pool), best_sections))
    url = f"{BASE_URL}/best/"
    urls.append(url)
    _lastmod_for(url, _lastmod_hash(
        [("__composite_ashp__", [p.get("id") for p in composite_ranked])] +
        [(cfg["slug"], [p.get("id") for p in ranked]) for cfg, ranked, _ in best_sections]))

    # standalone page per ranking: /best/<slug>/
    for cfg, ranked, pool_size in best_sections:
        write(os.path.join(ROOT, "best", cfg["slug"], "index.html"),
              render_best_category_page(cfg, ranked, pool_size, best_sections))
        _burl = f"{BASE_URL}/best/{cfg['slug']}/"
        urls.append(_burl)
        _lastmod_for(_burl, _lastmod_hash([(cfg["slug"], [p.get("id") for p in ranked])]))

    # /heat-pump-comparison/ - the crawlable landing page for comparison
    # intent. The interactive tool at /#compare is a hash route and cannot be
    # indexed separately, so this page carries the comparison content and
    # links into it.
    write(os.path.join(ROOT, "heat-pump-comparison", "index.html"),
          render_comparison_page(products))
    _cmp_url = f"{BASE_URL}/heat-pump-comparison/"
    urls.append(_cmp_url)
    _lastmod_for(_cmp_url, _lastmod_hash(
        [(p.get("id"), p.get("hp_type"), p.get("cap_max"), p.get("scop"),
          p.get("noise"), p.get("refrigerant"), p.get("flow_temp_max"), p.get("mcs_listed"))
         for p in products]))

    # best_winners: product id -> list of {title, url} for every ranking on
    # /best/ where that product is the #1 result. Consumed by the interactive
    # app (index.html) to show a small trophy badge on the product's card and
    # in its detail modal, so a #1 result is visible without leaving the app.
    best_winners = {}
    if composite_ranked:
        _pid = composite_ranked[0].get("id")
        best_winners.setdefault(_pid, []).append(
            {"title": "Best Overall Air Source Heat Pumps", "url": f"{BASE_URL}/best/#best-overall-ashp"})
    for cfg, ranked, _pool in best_sections:
        if ranked:
            _pid = ranked[0].get("id")
            best_winners.setdefault(_pid, []).append(
                {"title": cfg["title"], "url": f"{BASE_URL}/best/{cfg['slug']}/"})

    # redirect stubs: general Best Of categories used to each have their own
    # /best/<slug>/ page; they're now sections on the single /best/ page.
    for _old_slug in ("best-air-source-heat-pumps-by-scop", "quietest-air-source-heat-pumps",
                       "best-r290-heat-pumps", "best-small-heat-pumps-3-6kw",
                       "best-medium-heat-pumps-7-12kw", "best-large-heat-pumps-13-25kw",
                       "best-high-temperature-heat-pumps"):
        if any(c["slug"] == _old_slug for c, _r, _p in best_sections):
            continue  # this ranking has its own page again
        _target = f"{BASE_URL}/best/#{_old_slug}"
        _stub = (f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
                 f"<title>Redirecting\u2026 | {SITE_NAME}</title>"
                 f"<link rel=\"canonical\" href=\"{BASE_URL}/best/\">"
                 f"<meta http-equiv=\"refresh\" content=\"0; url={_target}\">"
                f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{_target}\")</script>"
                 f"</head><body><p>This ranking now lives on the combined Best Of page. "
                 f"<a href=\"{_target}\">Continue to the updated page</a>.</p></body></html>")
        write(os.path.join(ROOT, "best", _old_slug, "index.html"), _stub)

    # redirect stubs: /top-10/ (hub + all individual per-metric pages) has
    # been retired in favour of the single /best/ page above.
    for _old_slug in (None, "ashp-scop", "ashp-price-per-kw", "ashp-quietest", "ashp-seer",
                       "wshp-scop", "wshp-quietest", "wshp-seer", "gshp-scop",
                       "gshp-price-per-kw", "gshp-quietest"):
        _target = f"{BASE_URL}/best/"
        _stub = (f"<!DOCTYPE html><html lang=\"en-GB\"><head><meta charset=\"utf-8\">"
                 f"<title>Redirecting\u2026 | {SITE_NAME}</title>"
                 f"<link rel=\"canonical\" href=\"{_target}\">"
                 f"<meta http-equiv=\"refresh\" content=\"0; url={_target}\">"
                f"<meta name=\"robots\" content=\"noindex\"><script>location.replace(\"{_target}\")</script>"
                 f"</head><body><p>Top 10 rankings are now part of the combined Best Heat Pumps page. "
                 f"<a href=\"{_target}\">Continue to the updated page</a>.</p></body></html>")
        _out_path = (os.path.join(ROOT, "top-10", "index.html") if _old_slug is None
                     else os.path.join(ROOT, "top-10", _old_slug, "index.html"))
        write(_out_path, _stub)

    # heat pump size calculator: standalone interactive page (not extracted
    # from the app, unlike the knowledge guides) so it gets its own indexable
    # URL, title and meta description instead of living only inside the SPA.
    calc_html = render_size_calculator_page()
    write(os.path.join(ROOT, "heat-pump-size-calculator", "index.html"), calc_html)
    url = f"{BASE_URL}/heat-pump-size-calculator/"
    urls.append(url)
    _lastmod_for(url, hashlib.sha256(calc_html.encode("utf-8")).hexdigest()[:16])

    # calc-products.json: trimmed residential-only dataset (id, capacity,
    # efficiency, price, product URL) that the calculator page's demand-calc.js
    # fetches client-side for its "heat pumps that could cover this"
    # recommendations. Kept separate and far smaller than the full data.js so
    # the calculator page doesn't need to load the whole app's dataset.
    calc_products = [
        {
            "id": p.get("id"),
            "manufacturer": p.get("manufacturer"),
            "model": p.get("model"),
            "hp_type": p.get("hp_type"),
            "type": p.get("type"),
            "cap_min": p.get("cap_min"),
            "cap_max": p.get("cap_max"),
            "refrigerant": p.get("refrigerant"),
            "cop": p.get("cop"),
            "scop": p.get("scop"),
            "price_min": p.get("price_min"),
            "price_max": p.get("price_max"),
            "url": f"{BASE_URL}/products/{p['_slug']}/",
        }
        for p in products
        if p.get("type") == "Residential" and p.get("cap_max") is not None
    ]
    write(os.path.join(ROOT, "calc-products.json"), json.dumps(calc_products, ensure_ascii=False))

    # noise calculator: ASHPs with a published A-weighted SOUND POWER level only
    # (sound-pressure-at-distance figures are excluded - MCS 020 a) needs LW).
    def _is_lw(p):
        ref = (p.get("noise_ref") or "").lower()
        return p.get("noise") is not None and not re.search(r"lpa|pressure|@\s?\d|at \d|distance", ref)
    noise_products = [
        {"i": p.get("id"), "m": p.get("manufacturer"), "n": p.get("model"), "c": p.get("product_code"),
         "k": p.get("cap_max"), "lw": p.get("noise"), "u": f"{BASE_URL}/products/{p['_slug']}/"}
        for p in products if p.get("hp_type") == "ASHP" and _is_lw(p)
    ]
    noise_products.sort(key=lambda x: (str(x["m"]), str(x["n"]), x["k"] or 0))
    write(os.path.join(ROOT, "noise-products.json"), json.dumps(noise_products, ensure_ascii=False, separators=(",", ":")))
    finder_rows = finder_products(products)
    write(os.path.join(ROOT, "finder-products.json"),
          json.dumps([{k: v for k, v in r.items() if v is not None} for r in finder_rows], ensure_ascii=False, separators=(",", ":")))
    finder_html = render_finder_page(len(finder_rows))
    write(os.path.join(ROOT, "heat-pump-finder", "index.html"), finder_html)
    url = f"{BASE_URL}/heat-pump-finder/"
    urls.append(url)
    _lastmod_for(url, hashlib.sha256(finder_html.encode("utf-8")).hexdigest()[:16])
    st_html = render_smart_tariffs_page()
    write(os.path.join(ROOT, "knowledge", "smart-tariffs", "index.html"), st_html)
    url = f"{BASE_URL}/knowledge/smart-tariffs/"
    urls.append(url)
    _lastmod_for(url, hashlib.sha256(st_html.encode("utf-8")).hexdigest()[:16])
    kg_count += 1
    noise_html = render_noise_calculator_page(len(noise_products))
    write(os.path.join(ROOT, "heat-pump-noise-calculator", "index.html"), noise_html)
    url = f"{BASE_URL}/heat-pump-noise-calculator/"
    urls.append(url)
    _lastmod_for(url, hashlib.sha256(noise_html.encode("utf-8")).hexdigest()[:16])

    # sitemap.xml - lastmod comes from lastmod_cache (see _lastmod_for above),
    # which only advances a URL's date when its content actually changed.
    with open(lastmod_path, "w", encoding="utf-8") as f:
        json.dump(lastmod_cache, f, indent=2, ensure_ascii=False, sort_keys=True)

    sm = ['<?xml version="1.0" encoding="UTF-8"?>',
          '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        date = lastmod_cache.get(u, {}).get("date", TODAY)
        sm.append(f"  <url><loc>{u}</loc><lastmod>{date}</lastmod></url>")
    sm.append("</urlset>")
    write(os.path.join(ROOT, "sitemap.xml"), "\n".join(sm))

    # logos.js: manufacturer -> logo URL map, consumed by the interactive app
    # (index.html) so its product cards can show the same logo/badge used on
    # the static pages, without the client needing to guess file extensions.
    logo_map = {m: get_logo_url(m) for m in by_mfr}
    write(os.path.join(ROOT, "logos.js"),
          "const MFR_LOGOS = " + json.dumps(logo_map, ensure_ascii=False) + ";\n")

    # product-images.js: lookup key -> real photo URL map, same idea as
    # logos.js but for per-SKU product photography (see PRODUCT_IMAGE_BY_CODE
    # / PRODUCT_IMAGE_BY_ID). Keyed by product_code where available, falling
    # back to the numeric row id for products with no product_code (Octopus
    # Energy etc) - the client checks product_code first, then id. Consumed
    # by the interactive app so its product detail modal can show the same
    # photo used on the static pages.
    # Values are a single URL string for products with one photo, or a list
    # of URLs (first = primary/hero) for products with a gallery - the
    # client's PRODUCT_IMAGES consumers handle both shapes.
    photo_map = {}
    for p in products:
        code = p.get("product_code")
        pid = p.get("id")
        key = code if (code and code in PRODUCT_IMAGE_BY_CODE) else (pid if pid in PRODUCT_IMAGE_BY_ID else None)
        if key is not None:
            urls = get_product_images(p)
            if urls:
                photo_map[key] = urls[0] if len(urls) == 1 else urls
    write(os.path.join(ROOT, "product-images.js"),
          "const PRODUCT_IMAGES = " + json.dumps(photo_map, ensure_ascii=False) + ";\n")

    # slugs.js: product id -> static page slug. The app needs this because a
    # slug cannot be derived from manufacturer + model in the browser: about
    # 60% of products share a naive slug with a sibling and so carry an -id
    # suffix (acond-grandis-n, acond-grandis-n-2288, acond-grandis-n-3651 are
    # three different products). Emitted here so the map can never drift from
    # the pages actually written. Consumed by the product modal's share button.
    write(os.path.join(ROOT, "slugs.js"),
          "const PRODUCT_SLUGS = " +
          json.dumps({p["id"]: p["_slug"] for p in products if p.get("id")},
                     ensure_ascii=False, separators=(",", ":")) + ";\n")

    # best-winners.js: product id -> [{title,url}] for #1 results on /best/,
    # computed above during the best-of build. Same delivery pattern as
    # logos.js/product-images.js.
    write(os.path.join(ROOT, "best-winners.js"),
          "const BEST_WINNERS = " + json.dumps(best_winners, ensure_ascii=False) + ";\n")

    # robots.txt
    write(os.path.join(ROOT, "robots.txt"),
          f"User-agent: *\nAllow: /\n# App fragments fetched by the homepage (duplicates of /knowledge/ pages)\nDisallow: /app-sections/\n\nSitemap: {BASE_URL}/sitemap.xml\n")

    print(f"Built {len(products)} product pages, {len(by_mfr)} manufacturer pages, "
          f"{len(type_pages)} category pages, {kg_count} knowledge pages, "
          f"{len(best_sections)} best-of ranking sections (1 page), "
          f"{len(news_articles)} news articles.")
    write(os.path.join(ROOT, f"{INDEXNOW_KEY}.txt"), INDEXNOW_KEY)
    apply_ads_to_html()
    # .nojekyll: serve the files exactly as built (no Jekyll step on GitHub Pages - faster,
    # and avoids Jekyll build failures/timeouts on a 12,000-file static site).
    write(os.path.join(ROOT, ".nojekyll"), "")
    print(f"sitemap.xml lists {len(urls)} URLs.")
    print(f"Wrote {redirect_count} redirect stub(s) for retired product slugs.")
    print(f"Wrote {legacy_product_redirects} legacy product redirect stub(s) and 404.html.")

if __name__ == "__main__":
    main()
