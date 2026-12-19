#!/usr/bin/env python3
"""
포트폴리오 공개 쇼케이스 사이트 빌더.

- projects/PortfolioCEO/PortfolioCEO/Data/apps/*.json 에서 앱 메타데이터를 읽고
- 앱스토어(iTunes Lookup API)에서 아이콘 / 평점 / 장르 / 가격 / 설명을 자동 수집(+캐시)
- docs/index.html 에 반응형 쇼케이스를 생성한다.

사용:
    python3 scripts/build-portfolio-site.py
    python3 scripts/build-portfolio-site.py --no-fetch   # 캐시만 사용 (오프라인)
"""

import json
import re
import sys
import urllib.request
import urllib.error
from datetime import datetime, timezone, timedelta
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS_DIR = ROOT / "projects/PortfolioCEO/PortfolioCEO/Data/apps"
OUT_DIR = ROOT / "docs"
OUT_FILE = OUT_DIR / "index.html"
POSTS_FILE = ROOT / "scripts" / "from-posts.json"
CACHE_FILE = ROOT / "scripts" / ".appstore-cache.json"
CONTENT_FILE = ROOT / "scripts" / "showcase-content.json"
CONTENT_EN_FILE = ROOT / "scripts" / "showcase-content.en.json"
PROBLEM_MAP_FILE = ROOT / "scripts" / "problem-map.json"
SHOTS_DIR = OUT_DIR / "screenshots"

KST = timezone(timedelta(hours=9))
APPSTORE_ID_RE = re.compile(r"/id(\d+)")


def load_apps():
    apps = []
    for f in sorted(APPS_DIR.glob("*.json")):
        with open(f, encoding="utf-8") as fp:
            data = json.load(fp)
        data["_slug"] = f.stem
        apps.append(data)
    return apps


def retired(app):
    """폐기(lifecycle.stage 0) 또는 은퇴(status abandoned) 앱 — 스토어에 남아 있어도 노출하지 않는다."""
    return app.get("status") == "abandoned" or (app.get("lifecycle") or {}).get("stage") == 0


def is_live(app):
    """지금 앱스토어에서 팔고 있는 앱."""
    return bool((app.get("_store") or {}).get("url")) and not retired(app)


def extract_appstore_id(app):
    if app.get("appStoreId"):
        return str(app["appStoreId"])
    url = app.get("appStoreUrl") or ""
    m = APPSTORE_ID_RE.search(url)
    return m.group(1) if m else None


def local_shots(slug):
    """docs/screenshots/<slug>.png (+ <slug>-2.png …) 이 있으면 상대경로로 반환."""
    if not SHOTS_DIR.exists():
        return []
    files = sorted(SHOTS_DIR.glob(f"{slug}.png")) + sorted(SHOTS_DIR.glob(f"{slug}-*.png"))
    return [f"screenshots/{f.name}" for f in files]


def load_content():
    """카테고리 그룹 + 앱별 누가/언제/어떻게 큐레이션 카피."""
    if CONTENT_FILE.exists():
        with open(CONTENT_FILE, encoding="utf-8") as fp:
            return json.load(fp)
    return {"groups": [], "apps": {}}


def load_content_en():
    """showcase-content.json 의 영어 번역본 (groups 는 배열 인덱스, apps 는 slug 로 매칭)."""
    if CONTENT_EN_FILE.exists():
        with open(CONTENT_EN_FILE, encoding="utf-8") as fp:
            return json.load(fp)
    return {"groups": [], "apps": {}}


def load_problem_map():
    """리이오의 문제 해결지도 (industry-explorer 에서 이식한 테마별 문제 데이터)."""
    if PROBLEM_MAP_FILE.exists():
        with open(PROBLEM_MAP_FILE, encoding="utf-8") as fp:
            return json.load(fp)
    return None


def load_cache():
    if CACHE_FILE.exists():
        with open(CACHE_FILE, encoding="utf-8") as fp:
            return json.load(fp)
    return {}


def save_cache(cache):
    with open(CACHE_FILE, "w", encoding="utf-8") as fp:
        json.dump(cache, fp, ensure_ascii=False, indent=2)


COUNTRIES = ("kr", "us", "jp")


def lookup_country(app_id, country):
    url = f"https://itunes.apple.com/lookup?id={app_id}&country={country}"
    req = urllib.request.Request(url, headers={"User-Agent": "portfolio-site-builder"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.load(resp)
    return data["results"][0] if data.get("resultCount") else None


def fetch_appstore(app_id):
    """여러 국가 스토어를 순차 조회 (KR → US → JP). US 스토어에서 영어 카피도 함께 수집."""
    r = None
    found = None
    for country in COUNTRIES:
        r = lookup_country(app_id, country)
        if r:
            found = country
            break
    if r is None:
        return None
    # 영어(EN) 표시용: US 스토어 설명·장르·가격 (미출시면 None → 렌더 시 폴백)
    r_en = r if found == "us" else None
    if r_en is None:
        try:
            r_en = lookup_country(app_id, "us")
        except (urllib.error.URLError, TimeoutError):
            r_en = None
    return {
        "trackName": r.get("trackName"),
        "icon": r.get("artworkUrl512") or r.get("artworkUrl100"),
        "rating": r.get("averageUserRating"),
        "ratingCount": r.get("userRatingCount"),
        "genre": r.get("primaryGenreName"),
        "price": r.get("formattedPrice"),
        "description": r.get("description"),
        "seller": r.get("sellerName"),
        "version": r.get("trackViewUrl") and r.get("version"),
        "url": r.get("trackViewUrl"),
        "screenshots": (r.get("screenshotUrls") or [])[:3],
        "trackName_en": r_en.get("trackName") if r_en else None,
        "description_en": r_en.get("description") if r_en else None,
        "genre_en": r_en.get("primaryGenreName") if r_en else None,
        "price_en": r_en.get("formattedPrice") if r_en else None,
    }


def enrich(apps, fetch=True):
    cache = load_cache()
    for app in apps:
        app_id = extract_appstore_id(app)
        app["_appStoreId"] = app_id
        store = cache.get(app_id) if app_id else None
        if app_id and fetch:
            try:
                fresh = fetch_appstore(app_id)
                if fresh:
                    store = fresh
                    cache[app_id] = fresh
                    print(f"  ✓ {app.get('name')} ({app_id})")
                else:
                    store = None
                    cache.pop(app_id, None)
                    print(f"  · {app.get('name')} ({app_id}) — 앱스토어 미발견 (목록에서 뺌)")
            except (urllib.error.URLError, TimeoutError) as e:
                print(f"  ! {app.get('name')} ({app_id}) — fetch 실패: {e} (캐시 사용)")
        app["_store"] = store
    save_cache(cache)
    return apps


# ---------------------------------------------------------------- 렌더링

# KR 스토어 장르명 → 영어 (US 스토어 미출시 앱 폴백용)
GENRE_EN = {
    "생산성": "Productivity",
    "유틸리티": "Utilities",
    "라이프스타일": "Lifestyle",
    "음악": "Music",
    "교육": "Education",
    "건강 및 피트니스": "Health & Fitness",
    "엔터테인먼트": "Entertainment",
    "그래픽 및 디자인": "Graphics & Design",
    "여행": "Travel",
    "음식 및 음료": "Food & Drink",
    "금융": "Finance",
    "내비게이션": "Navigation",
    "소셜 네트워킹": "Social Networking",
    "사진 및 비디오": "Photo & Video",
    "개발자 도구": "Developer Tools",
    "비즈니스": "Business",
    "의학": "Medical",
    "날씨": "Weather",
    "게임": "Games",
    "도서": "Books",
    "뉴스": "News",
    "스포츠": "Sports",
    "쇼핑": "Shopping",
    "참고": "Reference",
}

PRICE_EN = {"무료": "Free"}


def bi(ko, en=None):
    """한/영 병기 span 쌍. html[data-lang=en] 일 때 .le 만 보인다. en 이 없으면 ko 를 그대로 사용."""
    ko = ko or ""
    en = en or ko
    return f'<span class="lk">{escape(ko)}</span><span class="le">{escape(en)}</span>'


def first_sentence(text, limit=110):
    if not text:
        return ""
    text = text.strip().split("\n")[0]
    if len(text) > limit:
        text = text[:limit].rstrip() + "…"
    return text


def stars(rating):
    if not rating:
        return ""
    full = int(round(rating))
    return "★" * full + "☆" * (5 - full)


def render_card(app, copy=None, copy_en=None):
    copy = copy or {}
    copy_en = copy_en or {}
    store = app.get("_store") or {}
    name = app.get("name") or store.get("trackName") or app["_slug"]
    name_en = app.get("nameEn") or store.get("trackName_en") or ""
    icon = store.get("icon")
    genre = store.get("genre") or (app.get("categories") or [""])[0]
    genre_en = store.get("genre_en") or GENRE_EN.get(genre, genre)
    price = store.get("price")
    if price is None:
        p = app.get("price") or {}
        price = "무료" if p.get("isFree") else (f"₩{p['krw']:,}" if p.get("krw") else "")
    price_en = store.get("price_en") or PRICE_EN.get(price, price)
    desc = first_sentence(store.get("description") or app.get("description") or app.get("notes"))
    desc_en = first_sentence(store.get("description_en")) or desc
    rating = store.get("rating")
    rating_count = store.get("ratingCount") or 0
    appstore_url = store.get("url") or app.get("appStoreUrl")
    support = app.get("supportUrl")

    released = bool(appstore_url)
    tagline = copy.get("tagline") or ""

    head_icon_html = (
        f'<img class="ex-head-icon" src="{escape(icon)}" alt="{escape(name)}" loading="lazy">'
        if icon
        else f'<div class="ex-head-icon icon-fallback">{escape(name[:1])}</div>'
    )

    # 비주얼 패널: 로컬(시뮬레이터) 스크린샷 우선 → 스토어 스크린샷 → 아이콘 포스터
    local = local_shots(app["_slug"])
    shots = local[:3] if local else [s for s in (store.get("screenshots") or []) if s][:3]
    if shots:
        shots_html = "".join(
            f'<img class="shot" src="{escape(s)}" alt="{escape(name)} 스크린샷" loading="lazy">'
            for s in shots
        )
        visual_html = f'<div class="ex-visual ex-shots shots-{len(shots)}">{shots_html}</div>'
    else:
        big_icon = (
            f'<img class="ex-icon" src="{escape(icon)}" alt="{escape(name)}" loading="lazy">'
            if icon
            else f'<div class="ex-icon icon-fallback">{escape(name[:1])}</div>'
        )
        hook = copy.get("hook")
        poster_tag = (
            f'<p class="poster-tagline">{bi(hook, copy_en.get("hook"))}</p>' if hook else ""
        )
        price_badge = (
            f'<span class="poster-price">{bi(price, price_en)}</span>' if price else ""
        )
        hue = 0
        for ch in app["_slug"]:
            hue = (hue * 31 + ord(ch)) % 360
        visual_html = f"""<div class="ex-visual ex-poster" style="--booth-h:{hue}">
        <div class="poster-icon-wrap">{big_icon}</div>
        <p class="poster-name">{bi(name, name_en or name)}</p>
        {poster_tag}
        {price_badge}
      </div>"""

    meta = []
    if genre:
        meta.append(f'<span class="chip">{bi(genre, genre_en)}</span>')
    if price:
        meta.append(f'<span class="chip chip-price">{bi(price, price_en)}</span>')
    if not released:
        meta.append(f'<span class="chip chip-soon">{bi("준비 중", "Coming soon")}</span>')
    meta_html = f'<div class="meta">{"".join(meta)}</div>' if meta else ""

    tagline_html = (
        f'<p class="tagline">{bi(tagline, copy_en.get("tagline"))}</p>' if tagline else ""
    )

    highlight = copy.get("highlight")
    highlight_html = (
        f'<p class="highlight"><span class="highlight-star">✦</span>{bi(highlight, copy_en.get("highlight"))}</p>'
        if highlight
        else ""
    )

    # 스토리: 문제 → 의도 → 풀이
    story_parts = [
        f'<div class="story-item story-{key}"><span class="story-tag">{bi(ko, en)}</span>'
        f'<p>{bi(copy[key], copy_en.get(key))}</p></div>'
        for key, ko, en in (
            ("problem", "문제", "Problem"),
            ("intent", "의도", "Intent"),
            ("solution", "풀이", "How it solves it"),
        )
        if copy.get(key)
    ]
    story_html = f'<div class="story">{"".join(story_parts)}</div>' if story_parts else ""

    # 대상 · 맥락 스트립
    who_rows = []
    for label, label_en, key in (
        ("페르소나", "Persona", "persona"),
        ("상황", "Context", "context"),
        ("스테이크홀더", "Stakeholders", "stakeholders"),
    ):
        val = copy.get(key)
        if val:
            who_rows.append(
                f'<div class="who-item"><dt>{bi(label, label_en)}</dt>'
                f'<dd>{bi(val, copy_en.get(key))}</dd></div>'
            )
    who_html = f'<div class="who">{"".join(who_rows)}</div>' if who_rows else ""

    rating_html = ""
    if rating:
        rating_html = (
            f'<div class="rating"><span class="stars">{stars(rating)}</span>'
            f'<span class="rating-num">{rating:.1f}</span>'
            f'<span class="rating-count">({rating_count:,})</span></div>'
        )

    links = []
    if appstore_url:
        links.append(
            f'<a class="btn btn-store" href="{escape(appstore_url)}" target="_blank" rel="noopener">{bi("App Store에서 보기", "View on the App Store")}</a>'
        )
    if support:
        links.append(
            f'<a class="btn btn-ghost" href="{escape(support)}" target="_blank" rel="noopener">{bi("자세한 설명 보기", "Learn more")}</a>'
        )
    links_html = f'<div class="links">{"".join(links)}</div>' if links else ""

    # 부제: 한국어 모드에서는 영어 이름, 영어 모드에서는 한국어 이름
    name_en_html = (
        f'<p class="name-en">{bi(name_en, name)}</p>' if name_en and name_en != name else ""
    )
    desc_html = f'<p class="desc">{bi(desc, desc_en)}</p>' if desc else ""

    return f"""
    <article class="exhibit" id="app-{app['_slug']}">
      {visual_html}
      <div class="ex-content">
        <div class="ex-head">
          {head_icon_html}
          <div class="ex-title">
            <h3>{bi(name, name_en or name)}</h3>
            {name_en_html}
            {rating_html}
          </div>
        </div>
        {meta_html}
        {tagline_html}
        {highlight_html}
        {desc_html}
        {story_html}
        {who_html}
        {links_html}
      </div>
    </article>"""


def render_problem_hub(pm, by_slug, copy_map, copy_map_en, released):
    """상단 '문제 해결 지도' 허브: 네트워크 그래프 + 도메인별 문제 목차(TOC 통합).

    반환: (섹션 HTML, 그래프 데이터 JSON)
    """
    if not pm:
        return "", "null"
    toc_groups = []
    graph_domains = []
    mapped = set()
    for dom in pm.get("domains", []):
        items = []
        gapps = []
        for entry in dom.get("apps", []):
            app = by_slug.get(entry.get("slug"))
            if not app:
                continue
            mapped.add(entry["slug"])
            store = app.get("_store") or {}
            name = app.get("name") or store.get("trackName") or entry["slug"]
            name_en = app.get("nameEn") or store.get("trackName_en") or name
            # 목차에는 앱당 대표 문제 1개만 노출 (2줄 이상이면 복잡해 보임)
            probs = entry.get("problems", [])
            first = probs[0] if probs else {}
            if first:
                items.append(
                    f'<a class="toc-item" href="#app-{entry["slug"]}">'
                    f'<span class="toc-hook">{bi(first.get("pain", ""), first.get("painEn"))}</span>'
                    f'<span class="toc-app">{bi(name, name_en)} →</span></a>'
                )
            gapps.append(
                {
                    "slug": entry["slug"],
                    "name": name,
                    "nameEn": name_en,
                    "icon": store.get("icon"),
                    "pain": first.get("pain", ""),
                    "painEn": first.get("painEn", ""),
                }
            )
        if not items:
            continue
        color = dom.get("color", "#5b8def")
        graph_domains.append(
            {
                "id": dom.get("id"),
                "icon": dom.get("icon", ""),
                "title": dom.get("title", ""),
                "titleEn": dom.get("titleEn", ""),
                "color": color,
                "apps": gapps,
            }
        )
        toc_groups.append(
            f'<div class="toc-group" id="pd-{escape(dom.get("id", ""))}">'
            f'<h3><span class="toc-dot" style="background:{escape(color)}"></span>'
            f'{escape(dom.get("icon", ""))} {bi(dom.get("title", ""), dom.get("titleEn"))}</h3>'
            f'<div class="toc-list">{"".join(items)}</div></div>'
        )

    # 지도에 없는 출시작은 쇼케이스 훅으로 '그 외' 그룹에 노출 (누락 방지)
    lo_items = []
    for app in released:
        if app["_slug"] in mapped:
            continue
        copy = copy_map.get(app["_slug"]) or {}
        copy_en = copy_map_en.get(app["_slug"]) or {}
        store = app.get("_store") or {}
        name = app.get("name") or store.get("trackName") or app["_slug"]
        name_en = app.get("nameEn") or store.get("trackName_en") or name
        hook = copy.get("hook") or copy.get("problem") or name
        hook_en = copy_en.get("hook") or copy_en.get("problem") or name_en
        lo_items.append(
            f'<a class="toc-item" href="#app-{app["_slug"]}">'
            f'<span class="toc-hook">{bi(hook, hook_en)}</span>'
            f'<span class="toc-app">{bi(name, name_en)} →</span></a>'
        )
    if lo_items:
        toc_groups.append(
            f'<div class="toc-group"><h3><span class="toc-dot" style="background:#8b90a0"></span>'
            f'✨ {bi("그 외", "More")}</h3>'
            f'<div class="toc-list">{"".join(lo_items)}</div></div>'
        )

    if not toc_groups:
        return "", "null"

    section = f"""
    <section class="toc" id="problem-map">
      <div class="toc-head">
        <h2>{bi(pm.get("title", ""), pm.get("titleEn"))}</h2>
        <p>{bi("이런 고민, 없으세요? 공감 가는 문제를 누르면 그 문제를 푸는 앱으로 바로 이동합니다.", "Sound familiar? Tap a problem you relate to and jump straight to the app that solves it.")}</p>
      </div>
      <div class="pmap-graph" id="pmapGraph">
        <canvas></canvas>
        <div class="pg-tip"></div>
        <div class="pg-hint">{bi("노드를 드래그·클릭해 보세요", "Drag or click the nodes")}</div>
      </div>
      <div class="toc-groups">{"".join(toc_groups)}</div>
      <p class="pmap-more"><a href="https://m1zz.github.io/industry-explorer/" target="_blank" rel="noopener">{bi("산업 전체의 문제 ↔ 솔루션 지도 탐색하기", "Explore the full industry problem ↔ solution map")} →</a></p>
    </section>"""
    graph_json = json.dumps({"domains": graph_domains}, ensure_ascii=False)
    return section, graph_json


# 네트워크 그래프(중심 → 도메인 → 앱) — 템플릿에 그대로 삽입되는 순수 JS
GRAPH_JS = r"""
(function () {
  var data = window.PMAP_GRAPH;
  var wrap = document.getElementById('pmapGraph');
  if (!data || !wrap) return;
  var canvas = wrap.querySelector('canvas');
  var tip = wrap.querySelector('.pg-tip');
  var ctx = canvas.getContext('2d');
  var DPR = Math.min(window.devicePixelRatio || 1, 2);
  var W = 0, H = 0;
  var nodes = [], links = [];
  var center = { type: 'c', r: 25, x: 0, y: 0, vx: 0, vy: 0, fixed: true };
  nodes.push(center);
  data.domains.forEach(function (d) {
    var dn = { type: 'd', d: d, r: 21, x: 0, y: 0, vx: 0, vy: 0 };
    nodes.push(dn);
    links.push({ s: center, t: dn, len: 150 });
    d.apps.forEach(function (a) {
      var an = { type: 'a', a: a, d: d, r: 12, x: 0, y: 0, vx: 0, vy: 0 };
      if (a.icon) {
        var im = new Image();
        im.onload = function () { an.img = im; };
        im.src = a.icon;
      }
      nodes.push(an);
      links.push({ s: dn, t: an, len: 56 });
    });
  });

  function col(hex, a) {
    var r = parseInt(hex.slice(1, 3), 16), g = parseInt(hex.slice(3, 5), 16), b = parseInt(hex.slice(5, 7), 16);
    return 'rgba(' + r + ',' + g + ',' + b + ',' + a + ')';
  }
  function esc(s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  }
  function biSpan(ko, en) {
    return '<span class="lk">' + esc(ko) + '</span><span class="le">' + esc(en || ko) + '</span>';
  }
  function lang() { return document.documentElement.getAttribute('data-lang') === 'en' ? 'en' : 'ko'; }
  function label(n) {
    var en = lang() === 'en';
    if (n.type === 'd') return en ? (n.d.titleEn || n.d.title) : n.d.title;
    if (n.type === 'a') return en ? (n.a.nameEn || n.a.name) : n.a.name;
    return en ? 'Leeo' : '리이오';
  }
  function trunc(s, m) { return s.length > m ? s.slice(0, m - 1) + '…' : s; }

  function layout() {
    var R = Math.min(W, H) * 0.30;
    var ds = nodes.filter(function (n) { return n.type === 'd'; });
    ds.forEach(function (dn, i) {
      var ang = (i / ds.length) * Math.PI * 2 - Math.PI / 2;
      dn.x = center.x + Math.cos(ang) * R;
      dn.y = center.y + Math.sin(ang) * R;
      var as = nodes.filter(function (n) { return n.type === 'a' && n.d === dn.d; });
      as.forEach(function (an, j) {
        var a2 = ang + (j - (as.length - 1) / 2) * 0.42;
        an.x = center.x + Math.cos(a2) * (R + 64);
        an.y = center.y + Math.sin(a2) * (R + 64);
      });
    });
  }
  function resize() {
    W = wrap.clientWidth;
    H = W < 700 ? 400 : 480;
    canvas.width = W * DPR;
    canvas.height = H * DPR;
    canvas.style.height = H + 'px';
    center.x = W / 2;
    center.y = H / 2;
    layout();
    draw();
  }

  var dragging = null, moved = 0, hover = null;
  function tick() {
    var i, j, a, b, dx, dy, d2, d, f;
    for (i = 0; i < nodes.length; i++) {
      for (j = i + 1; j < nodes.length; j++) {
        a = nodes[i]; b = nodes[j];
        dx = b.x - a.x; dy = b.y - a.y;
        d2 = dx * dx + dy * dy || 1;
        if (d2 > 25600) continue;
        d = Math.sqrt(d2);
        f = 640 / d2;
        dx /= d; dy /= d;
        if (!a.fixed && a !== dragging) { a.vx -= dx * f; a.vy -= dy * f; }
        if (!b.fixed && b !== dragging) { b.vx += dx * f; b.vy += dy * f; }
      }
    }
    links.forEach(function (l) {
      var dx = l.t.x - l.s.x, dy = l.t.y - l.s.y;
      var d = Math.sqrt(dx * dx + dy * dy) || 1;
      var f = (d - l.len) * 0.02;
      dx /= d; dy /= d;
      if (!l.s.fixed && l.s !== dragging) { l.s.vx += dx * f; l.s.vy += dy * f; }
      if (!l.t.fixed && l.t !== dragging) { l.t.vx -= dx * f; l.t.vy -= dy * f; }
    });
    nodes.forEach(function (n) {
      if (n.fixed || n === dragging) return;
      n.vx *= 0.82; n.vy *= 0.82;
      n.x += n.vx; n.y += n.vy;
      var m = n.r + 16;
      if (n.x < m) n.x = m;
      if (n.x > W - m) n.x = W - m;
      if (n.y < m) n.y = m;
      if (n.y > H - m) n.y = H - m;
    });
  }

  function draw() {
    var lightMode = document.documentElement.getAttribute('data-theme') === 'light';
    var TXT = lightMode ? '#1c2030' : '#e8eaf0';
    var MUT = lightMode ? 'rgba(93,100,116,0.95)' : 'rgba(139,144,160,0.95)';
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    ctx.clearRect(0, 0, W, H);
    links.forEach(function (l) {
      var c = l.t.type === 'd' ? 'rgba(139,144,160,0.22)' : col(l.t.d.color, 0.3);
      ctx.strokeStyle = c;
      ctx.lineWidth = 1;
      ctx.beginPath();
      ctx.moveTo(l.s.x, l.s.y);
      ctx.lineTo(l.t.x, l.t.y);
      ctx.stroke();
    });
    ctx.textAlign = 'center';
    nodes.forEach(function (n) {
      if (n.type === 'a') {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fillStyle = col(n.d.color, 0.25);
        ctx.fill();
        if (n.img) {
          ctx.save();
          ctx.clip();
          ctx.drawImage(n.img, n.x - n.r, n.y - n.r, n.r * 2, n.r * 2);
          ctx.restore();
        }
        ctx.strokeStyle = n === hover ? '#5b8def' : col(n.d.color, 0.55);
        ctx.lineWidth = n === hover ? 2 : 1;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.stroke();
        ctx.fillStyle = n === hover ? TXT : MUT;
        ctx.font = '9.5px -apple-system, sans-serif';
        ctx.fillText(trunc(label(n), 12), n.x, n.y + n.r + 11);
      } else if (n.type === 'd') {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fillStyle = col(n.d.color, 0.2);
        ctx.fill();
        ctx.strokeStyle = col(n.d.color, n === hover ? 1 : 0.6);
        ctx.lineWidth = n === hover ? 2 : 1.4;
        ctx.stroke();
        ctx.font = '15px -apple-system, sans-serif';
        ctx.fillStyle = TXT;
        ctx.fillText(n.d.icon, n.x, n.y + 5);
        ctx.font = '700 10.5px -apple-system, sans-serif';
        ctx.fillStyle = n === hover ? TXT : col(n.d.color, lightMode ? 0.8 : 0.95);
        ctx.fillText(trunc(label(n), 16), n.x, n.y + n.r + 13);
      } else {
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(91,141,239,0.16)';
        ctx.fill();
        ctx.strokeStyle = 'rgba(91,141,239,0.7)';
        ctx.lineWidth = 1.5;
        ctx.stroke();
        ctx.font = '17px -apple-system, sans-serif';
        ctx.fillText('🍎', n.x, n.y + 6);
        ctx.font = '800 10px -apple-system, sans-serif';
        ctx.fillStyle = MUT;
        ctx.fillText(label(n), n.x, n.y + n.r + 12);
      }
    });
  }

  function pos(e) {
    var r = canvas.getBoundingClientRect();
    return { x: e.clientX - r.left, y: e.clientY - r.top };
  }
  function hit(p) {
    for (var i = nodes.length - 1; i >= 0; i--) {
      var n = nodes[i];
      var dx = p.x - n.x, dy = p.y - n.y;
      if (dx * dx + dy * dy <= (n.r + 4) * (n.r + 4)) return n;
    }
    return null;
  }
  function showTip(n) {
    var html = '';
    if (n.type === 'a') {
      html = '<b>' + biSpan(n.a.name, n.a.nameEn) + '</b>';
      if (n.a.pain) html += '<span class="pg-pain">' + biSpan(n.a.pain, n.a.painEn) + '</span>';
    } else if (n.type === 'd') {
      html = '<b>' + esc(n.d.icon) + ' ' + biSpan(n.d.title, n.d.titleEn) + '</b>' +
        '<span class="pg-pain">' + biSpan('앱 ' + n.d.apps.length + '개 · 클릭하면 목차로', n.d.apps.length + ' apps · click to jump to the list') + '</span>';
    } else {
      tip.style.opacity = 0;
      return;
    }
    tip.innerHTML = html;
    var tx = Math.min(Math.max(n.x + 16, 8), W - 240);
    var ty = Math.max(n.y - 14, 8);
    tip.style.left = tx + 'px';
    tip.style.top = ty + 'px';
    tip.style.opacity = 1;
  }
  canvas.addEventListener('pointerdown', function (e) {
    var n = hit(pos(e));
    if (n && !n.fixed) {
      dragging = n;
      moved = 0;
      canvas.setPointerCapture(e.pointerId);
    }
  });
  canvas.addEventListener('pointermove', function (e) {
    var p = pos(e);
    if (dragging) {
      moved += Math.abs(p.x - dragging.x) + Math.abs(p.y - dragging.y);
      dragging.x = p.x;
      dragging.y = p.y;
      dragging.vx = 0;
      dragging.vy = 0;
      return;
    }
    hover = hit(p);
    canvas.style.cursor = hover ? 'pointer' : 'grab';
    if (hover) showTip(hover);
    else tip.style.opacity = 0;
  });
  canvas.addEventListener('pointerup', function (e) {
    var n = dragging;
    dragging = null;
    if (n && moved < 6) {
      var el = null;
      if (n.type === 'a') el = document.getElementById('app-' + n.a.slug);
      else if (n.type === 'd') el = document.getElementById('pd-' + n.d.id);
      if (el) el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  });
  canvas.addEventListener('pointerleave', function () {
    hover = null;
    tip.style.opacity = 0;
  });

  var running = false, raf = null;
  function frame() {
    tick();
    tick();
    draw();
    raf = requestAnimationFrame(frame);
  }
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (en.isIntersecting && !running) { running = true; frame(); }
        else if (!en.isIntersecting && running) { running = false; cancelAnimationFrame(raf); }
      });
    }).observe(wrap);
  } else {
    running = true;
    frame();
  }
  window.addEventListener('resize', resize);
  resize();
})();
"""


def render_from_posts(by_slug, copy_map, copy_map_en):
    """프로필 링크로 온 사람이 글에서 본 앱을 맨 위에서 바로 찾게 한다. 순서는 scripts/from-posts.json (새 글이 앞)."""
    if not POSTS_FILE.exists():
        return ""
    items = []
    for slug in json.loads(POSTS_FILE.read_text(encoding="utf-8")):
        app = by_slug.get(slug)
        if not app:
            print(f"   ⚠️ from-posts.json 의 {slug} 을(를) 찾지 못함")
            continue
        store = app.get("_store") or {}
        name = app.get("name") or slug
        items.append(
            f'<a class="fp" href="#app-{slug}"><img src="{escape(store.get("icon") or "")}" alt="" width="52" height="52">'
            f'<span><b>{bi(name, app.get("nameEn") or name)}</b>'
            f'<small>{bi((copy_map.get(slug) or {}).get("tagline", ""), (copy_map_en.get(slug) or {}).get("tagline"))}</small></span></a>'
        )
    return f"""
    <section class="from-posts" id="posts">
      <h2>{bi("글에서 보신 앱", "From my posts")}</h2>
      <div class="fp-list">{"".join(items)}</div>
    </section>"""


def render(apps, content=None, content_en=None, problem_map=None):
    content = content or {"groups": [], "apps": {}}
    content_en = content_en or {"groups": [], "apps": {}}
    copy_map = content.get("apps", {})
    copy_map_en = content_en.get("apps", {})
    groups_en = content_en.get("groups", [])
    by_slug = {a["_slug"]: a for a in apps}

    released = [a for a in apps if is_live(a)]

    def showable(app):
        if retired(app):
            return False
        # 스토어에 있거나, 큐레이션 카피가 있는 앱(예: 준비 중인 개발자 도구)만 노출
        return bool((app.get("_store") or {}).get("url")) or bool(
            copy_map.get(app["_slug"])
        )

    # 카테고리 그룹 순서대로 섹션 구성 (+ 문제 목차 수집)
    section_blocks = []
    grouped_slugs = set()
    for gi, group in enumerate(content.get("groups", [])):
        group_en = groups_en[gi] if gi < len(groups_en) else {}
        cards = []
        for slug in group.get("slugs", []):
            app = by_slug.get(slug)
            if not app or not showable(app):
                continue
            grouped_slugs.add(slug)
            copy = copy_map.get(slug) or {}
            copy_en = copy_map_en.get(slug) or {}
            cards.append(render_card(app, copy, copy_en))
        if not cards:
            continue
        intro = group.get("intro", "")
        intro_html = (
            f'<p class="cat-intro">{bi(intro, group_en.get("intro"))}</p>' if intro else ""
        )
        title_html = bi(group.get("title", ""), group_en.get("title"))
        section_blocks.append(
            f"""
    <section class="category">
      <div class="cat-head">
        <h2>{title_html}</h2>
        {intro_html}
        <span class="cat-count">{len(cards)}</span>
      </div>
      <div class="exhibits">{"".join(cards)}</div>
    </section>"""
        )

    # 상단 허브: 네트워크 그래프 + 도메인별 문제 목차 (문제 해결 지도 통합)
    toc_html, pmap_graph_json = render_problem_hub(
        problem_map, {k: a for k, a in by_slug.items() if showable(a)}, copy_map, copy_map_en, released
    )

    # 그룹에 빠진 출시작이 있으면 '그 외' 섹션으로 보강 (누락 방지)
    leftovers = [
        a
        for a in released
        if a["_slug"] not in grouped_slugs
    ]
    leftovers.sort(key=lambda a: a.get("name") or "")
    if leftovers:
        cards = "".join(
            render_card(a, copy_map.get(a["_slug"]), copy_map_en.get(a["_slug"]))
            for a in leftovers
        )
        section_blocks.append(
            f"""
    <section class="category">
      <div class="cat-head">
        <h2>{bi("✨ 그 외", "✨ More")}</h2>
        <span class="cat-count">{len(leftovers)}</span>
      </div>
      <div class="exhibits">{cards}</div>
    </section>"""
        )

    sections_html = "\n".join(section_blocks)

    released_n = len(released)
    updated = datetime.now(KST).strftime("%Y-%m-%d")

    return f"""<!DOCTYPE html>
<html lang="ko" data-lang="ko" data-theme="dark">
<head>
<meta charset="UTF-8">
<script>
try {{
  var _t = localStorage.getItem('portfolio-theme')
    || (window.matchMedia && matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark');
  document.documentElement.setAttribute('data-theme', _t);
}} catch (e) {{}}
</script>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>리이오의 쇼케이스 — Leeo's Showcase</title>
<meta name="description" content="일상의 문제를 앱으로 푸는 1인 개발자 리이오(Leeo)의 iOS / macOS 앱 쇼케이스">
<meta property="og:title" content="리이오의 쇼케이스 — Leeo's Showcase">
<meta property="og:description" content="일상의 문제를 앱으로 풉니다 — 출시 앱 {released_n}종">
<meta property="og:type" content="website">
<style>
  :root {{
    --bg: #0b0d12;
    --bg-soft: #151821;
    --card: #1a1e29;
    --border: #262b38;
    --text: #e8eaf0;
    --muted: #8b90a0;
    --accent: #5b8def;
    --accent-2: #a78bfa;
    color-scheme: dark;
  }}
  html[data-theme="light"] {{
    --bg: #f6f7fb;
    --bg-soft: #edeff6;
    --card: #ffffff;
    --border: #e2e5ee;
    --text: #1c2030;
    --muted: #5d6474;
    color-scheme: light;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  html {{ -webkit-text-size-adjust: 100%; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Apple SD Gothic Neo", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.6;
    -webkit-font-smoothing: antialiased;
    overflow-x: hidden;
  }}
  img {{ max-width: 100%; }}
  a {{ color: inherit; text-decoration: none; }}
  .wrap {{ max-width: 1100px; margin: 0 auto; padding: 0 20px; }}

  /* 언어 전환: 기본 한국어(.lk), data-lang=en 이면 영어(.le) */
  .le {{ display: none; }}
  html[data-lang="en"] .lk {{ display: none; }}
  html[data-lang="en"] .le {{ display: inline; }}

  .lang-toggle {{
    position: fixed; top: 14px; right: 14px; z-index: 60;
    display: flex; gap: 2px; padding: 3px; border-radius: 999px;
    background: rgba(21,24,33,.88); border: 1px solid var(--border);
    backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px);
    box-shadow: 0 6px 20px rgba(0,0,0,.35);
  }}
  html[data-theme="light"] .lang-toggle {{ background: rgba(255,255,255,.92); box-shadow: 0 6px 20px rgba(28,32,48,.12); }}
  .theme-btn {{ font-size: .85rem; padding: 5px 9px; }}
  .ti-light {{ display: none; }}
  html[data-theme="light"] .ti-dark {{ display: none; }}
  html[data-theme="light"] .ti-light {{ display: inline; }}
  /* 라이트 모드 보정: 어두운 배경 전제의 그림자·틴트 완화 */
  html[data-theme="light"] header.hero {{
    background:
      radial-gradient(800px 400px at 50% -10%, rgba(91,141,239,.12), transparent),
      radial-gradient(600px 300px at 80% 0%, rgba(167,139,250,.09), transparent);
  }}
  html[data-theme="light"] .exhibit:hover {{ box-shadow: 0 18px 50px rgba(28,32,48,.12); }}
  html[data-theme="light"] .ex-shots .shot {{ box-shadow: 0 14px 36px rgba(28,32,48,.18); }}
  html[data-theme="light"] .ex-poster .ex-icon {{ box-shadow: 0 18px 44px rgba(28,32,48,.25); }}
  html[data-theme="light"] .ex-head-icon {{ box-shadow: 0 4px 14px rgba(28,32,48,.15); }}
  html[data-theme="light"] .poster-price {{ background: rgba(0,0,0,.05); }}
  html[data-theme="light"] .rating {{ background: rgba(176,125,0,.10); border-color: rgba(176,125,0,.3); color: #8a6a00; }}
  html[data-theme="light"] .stars {{ color: #c99700; }}
  html[data-theme="light"] .rating-num {{ color: #8a6a00; }}
  html[data-theme="light"] .rating-count {{ color: rgba(138,106,0,.75); }}
  html[data-theme="light"] .pg-tip {{ background: rgba(255,255,255,.97); box-shadow: 0 8px 24px rgba(28,32,48,.14); }}
  html[data-theme="light"] .story-problem .story-tag {{ color: #c2483c; }}
  html[data-theme="light"] .story-intent .story-tag {{ color: #3b63c4; }}
  html[data-theme="light"] .story-solution .story-tag {{ color: #1e8e6a; }}
  html[data-theme="light"] .highlight {{ color: #7c5fd3; }}
  .lang-btn {{
    font-family: inherit; font-size: .78rem; font-weight: 700; color: var(--muted);
    background: transparent; border: 0; padding: 5px 13px; border-radius: 999px; cursor: pointer;
    transition: color .15s;
  }}
  .lang-btn:hover {{ color: var(--text); }}
  html[data-lang="ko"] .lang-btn[data-set-lang="ko"],
  html[data-lang="en"] .lang-btn[data-set-lang="en"] {{
    background: linear-gradient(120deg, var(--accent), var(--accent-2)); color: #fff;
  }}

  header.hero {{
    text-align: center;
    padding: 52px 20px 10px;
    background:
      radial-gradient(800px 400px at 50% -10%, rgba(91,141,239,.25), transparent),
      radial-gradient(600px 300px at 80% 0%, rgba(167,139,250,.18), transparent);
  }}
  .hero h1 {{
    font-size: clamp(2rem, 4.5vw, 3rem);
    font-weight: 800;
    letter-spacing: -.02em;
    background: linear-gradient(120deg, var(--accent), var(--accent-2));
    -webkit-background-clip: text; background-clip: text;
    -webkit-text-fill-color: transparent;
  }}
  .hero p {{ color: var(--muted); margin-top: 10px; font-size: 1.02rem; }}

  main {{ padding: 18px 0 90px; }}

  /* 글에서 보신 앱 */
  .from-posts {{ margin: 8px 0 28px; }}
  .from-posts h2 {{ font-size: 1.25rem; font-weight: 800; margin-bottom: 12px; }}
  .fp-list {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 10px; }}
  .fp {{ display: flex; align-items: center; gap: 14px; padding: 12px 14px; background: var(--card); border: 1px solid var(--border); border-radius: 18px; }}
  .fp:hover {{ border-color: var(--accent); }}
  .fp img {{ border-radius: 12px; flex-shrink: 0; }}
  .fp span {{ min-width: 0; }}
  .fp b, .fp small {{ display: block; line-height: 1.35; }}
  .fp small {{ color: var(--muted); font-size: .84rem; margin-top: 2px; }}
  @media (max-width: 640px) {{  /* 폰: 아이콘과 이름만 세 칸으로 — 글에서 본 앱을 한눈에 찾게 */
    .fp-list {{ grid-template-columns: repeat(3, 1fr); gap: 8px; }}
    .fp {{ flex-direction: column; gap: 8px; padding: 12px 6px; text-align: center; }}
    .fp small {{ display: none; }}
    .fp b {{ font-size: .84rem; }}
  }}

  /* 문제 목차 */
  .toc {{
    background: linear-gradient(160deg, var(--card), var(--bg-soft));
    border: 1px solid var(--border); border-radius: 24px;
    padding: 34px 30px; margin-top: 8px;
  }}
  .toc-head h2 {{ font-size: 1.5rem; font-weight: 800; letter-spacing: -.01em; }}
  .toc-head p {{ color: var(--muted); font-size: .95rem; margin-top: 6px; }}
  .toc-groups {{ margin-top: 24px; display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 24px 30px; }}
  .toc-group h3 {{ font-size: 1rem; font-weight: 800; color: var(--text); padding-bottom: 8px; margin-bottom: 8px; border-bottom: 1px solid var(--border); }}
  .toc-list {{ display: flex; flex-direction: column; }}
  .toc-item {{
    display: flex; justify-content: space-between; align-items: flex-start; gap: 10px;
    padding: 8px 8px; border-radius: 9px; transition: background .12s;
  }}
  .toc-item:hover {{ background: rgba(91,141,239,.10); }}
  .toc-hook {{ font-size: .9rem; color: var(--text); line-height: 1.4; }}
  .toc-item:hover .toc-hook {{ color: var(--accent); }}
  .toc-app {{ flex-shrink: 0; font-size: .74rem; font-weight: 700; color: var(--muted); white-space: nowrap; }}

  .exhibit {{ scroll-margin-top: 20px; }}

  .sitenav {{ margin-bottom: 10px; }}
  .sitenav a {{ font-weight: 700; color: var(--accent); text-decoration: none; }}
  .sitenav a:hover {{ text-decoration: underline; }}
  .category {{ margin-top: 72px; }}
  .category:first-child {{ margin-top: 16px; }}
  .cat-head {{ display: flex; align-items: baseline; gap: 12px; flex-wrap: wrap; margin-bottom: 26px; padding-bottom: 14px; border-bottom: 1px solid var(--border); }}
  .cat-head h2 {{ font-size: 1.6rem; font-weight: 800; letter-spacing: -.01em; }}
  .cat-intro {{ color: var(--muted); font-size: .95rem; }}
  .cat-count {{ margin-left: auto; font-size: .8rem; font-weight: 700; color: var(--muted); background: var(--bg-soft); border: 1px solid var(--border); padding: 2px 11px; border-radius: 999px; }}

  .exhibits {{ display: flex; flex-direction: column; gap: 34px; }}

  .exhibit {{
    display: grid;
    grid-template-columns: 0.9fr 1.1fr;
    gap: 34px;
    align-items: center;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 24px;
    padding: 30px;
    transition: border-color .2s ease, transform .2s ease, box-shadow .2s ease;
  }}
  .exhibit:hover {{ border-color: var(--accent); transform: translateY(-2px); box-shadow: 0 18px 50px rgba(0,0,0,.35); }}
  .exhibit:nth-child(even) .ex-visual {{ order: 2; }}

  /* 비주얼 */
  .ex-visual {{ align-self: stretch; border-radius: 18px; overflow: hidden; display: flex; min-height: 300px; }}
  .ex-shots {{
    gap: 12px; padding: 22px; justify-content: center; align-items: center; flex-wrap: nowrap;
    background: radial-gradient(120% 120% at 50% 0%, rgba(91,141,239,.14), transparent), var(--bg-soft);
  }}
  .ex-shots .shot {{ min-width: 0; max-height: 360px; max-width: 100%; border-radius: 16px; box-shadow: 0 14px 36px rgba(0,0,0,.5); border: 1px solid var(--border); object-fit: contain; }}
  .shots-1 .shot {{ max-height: 400px; }}

  .ex-poster {{
    flex-direction: column; align-items: center; justify-content: center; text-align: center;
    gap: 16px; padding: 46px 28px;
    background:
      radial-gradient(130% 110% at 50% 0%, hsl(var(--booth-h, 220) 72% 58% / .30), transparent),
      radial-gradient(90% 90% at 80% 100%, hsl(calc(var(--booth-h, 220) + 40) 70% 55% / .16), transparent),
      linear-gradient(160deg, var(--bg-soft), var(--card));
  }}
  .poster-icon-wrap {{ position: relative; padding: 6px; border-radius: 32px; }}
  .poster-icon-wrap::before {{ content: ""; position: absolute; inset: -18px; border-radius: 50%;
    background: radial-gradient(circle, hsl(var(--booth-h, 220) 80% 65% / .35), transparent 70%); z-index: 0; }}
  .ex-poster .ex-icon {{ position: relative; z-index: 1; width: 116px; height: 116px; border-radius: 27px; object-fit: cover; box-shadow: 0 18px 44px rgba(0,0,0,.6); }}
  .poster-name {{ font-size: 1.5rem; font-weight: 800; letter-spacing: -.01em; }}
  .poster-tagline {{ color: var(--muted); font-size: .95rem; max-width: 320px; }}
  .poster-price {{ margin-top: 4px; font-size: .74rem; font-weight: 700; color: var(--text);
    background: rgba(255,255,255,.08); border: 1px solid var(--border); padding: 3px 12px; border-radius: 999px; }}

  .icon-fallback {{
    display: flex; align-items: center; justify-content: center;
    font-size: 2.4rem; font-weight: 800; color: #fff;
    background: linear-gradient(135deg, var(--accent), var(--accent-2));
  }}

  /* 콘텐츠 */
  .ex-content {{ min-width: 0; }}
  .ex-head {{ display: flex; gap: 14px; align-items: center; }}
  .ex-head-icon {{ width: 56px; height: 56px; border-radius: 14px; flex-shrink: 0; object-fit: cover; box-shadow: 0 4px 14px rgba(0,0,0,.4); font-size: 1.6rem; }}
  .ex-title h3 {{ font-size: 1.5rem; font-weight: 800; letter-spacing: -.01em; }}
  .name-en {{ color: var(--muted); font-size: .84rem; }}
  .rating {{ margin-top: 7px; font-size: .8rem; display: inline-flex; align-items: center; gap: 6px;
    background: rgba(245,179,1,.12); border: 1px solid rgba(245,179,1,.3); color: #f5b301;
    padding: 3px 10px; border-radius: 999px; }}
  .stars {{ color: #f5b301; letter-spacing: 1px; }}
  .rating-num {{ font-weight: 800; color: #f5c542; }}
  .rating-count {{ color: rgba(245,179,1,.7); }}

  .meta {{ display: flex; flex-wrap: wrap; gap: 6px; margin-top: 16px; }}
  .chip {{
    font-size: .73rem; color: var(--muted);
    background: var(--bg-soft); border: 1px solid var(--border);
    padding: 3px 10px; border-radius: 999px;
  }}
  .chip-price {{ color: var(--text); }}
  .chip-soon {{ color: var(--accent-2); border-color: rgba(167,139,250,.4); }}

  .tagline {{ margin-top: 16px; font-size: 1.32rem; font-weight: 800; color: var(--text); letter-spacing: -.015em; line-height: 1.32; }}
  .highlight {{ margin-top: 10px; display: inline-flex; align-items: baseline; gap: 7px;
    font-size: .92rem; font-weight: 700; line-height: 1.4;
    color: var(--accent-2);
    background: linear-gradient(90deg, rgba(167,139,250,.14), rgba(91,141,239,.06));
    border: 1px solid rgba(167,139,250,.28); border-radius: 10px; padding: 8px 13px; }}
  .highlight-star {{ color: var(--accent-2); font-size: .85rem; }}
  .desc {{ color: var(--muted); font-size: .88rem; margin-top: 12px; }}

  /* 스토리: 문제 → 의도 → 풀이 */
  .story {{ margin-top: 20px; display: flex; flex-direction: column; gap: 10px; }}
  .story-item {{ padding: 13px 16px; border-radius: 13px; }}
  .story-item p {{ font-size: .93rem; line-height: 1.55; color: var(--text); margin-top: 5px; }}
  .story-tag {{ display: inline-block; font-size: .68rem; font-weight: 800; letter-spacing: .06em; padding: 2px 9px; border-radius: 6px; }}
  .story-problem {{ background: rgba(240,119,106,.08); border: 1px solid rgba(240,119,106,.22); }}
  .story-problem .story-tag {{ background: rgba(240,119,106,.16); color: #f0776a; }}
  .story-intent {{ background: rgba(122,162,247,.08); border: 1px solid rgba(122,162,247,.24); }}
  .story-intent .story-tag {{ background: rgba(122,162,247,.16); color: #7aa2f7; }}
  .story-solution {{ background: rgba(79,209,165,.08); border: 1px solid rgba(79,209,165,.22); }}
  .story-solution .story-tag {{ background: rgba(79,209,165,.16); color: #4fd1a5; }}

  /* 대상 · 맥락 스트립 */
  .who {{ margin-top: 18px; display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 14px; padding-top: 18px; border-top: 1px solid var(--border); }}
  .who-item dt {{ font-size: .7rem; font-weight: 700; color: var(--accent-2); letter-spacing: .03em; margin-bottom: 4px; }}
  .who-item dd {{ margin: 0; font-size: .82rem; color: var(--text); line-height: 1.45; }}

  .links {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 22px; }}
  .btn {{
    text-align: center; font-size: .86rem; font-weight: 700;
    padding: 11px 22px; border-radius: 11px; transition: opacity .15s, transform .15s;
  }}
  .btn:hover {{ opacity: .9; transform: translateY(-1px); }}
  .btn-store {{ background: linear-gradient(120deg, var(--accent), var(--accent-2)); color: #fff; }}
  .btn-ghost {{ background: var(--bg-soft); border: 1px solid var(--border); color: var(--text); }}

  @media (max-width: 780px) {{
    header.hero {{ padding: 42px 18px 6px; }}
    .hero p {{ font-size: .95rem; }}

    .toc {{ padding: 24px 18px; }}
    .toc-head h2 {{ font-size: 1.3rem; }}
    .toc-head p {{ font-size: .9rem; }}
    .toc-groups {{ gap: 20px 24px; margin-top: 20px; }}

    .category {{ margin-top: 48px; }}
    .cat-head {{ margin-bottom: 20px; }}
    .cat-head h2 {{ font-size: 1.35rem; }}
    .exhibits {{ gap: 24px; }}

    .exhibit {{ grid-template-columns: 1fr; gap: 18px; padding: 18px; border-radius: 20px; }}
    .exhibit:nth-child(even) .ex-visual {{ order: 0; }}
    .ex-visual {{ min-height: 0; }}
    .ex-poster {{ padding: 36px 20px; }}
    .ex-poster .ex-icon {{ width: 92px; height: 92px; }}
    /* 스크린샷 여러 장은 가로 스와이프 */
    .ex-shots {{ padding: 16px; gap: 10px; justify-content: flex-start; overflow-x: auto; -webkit-overflow-scrolling: touch; }}
    .ex-shots .shot {{ max-height: 340px; flex: 0 0 auto; }}
    .shots-1 {{ justify-content: center; }}
    .shots-1 .shot {{ max-height: 380px; }}

    .tagline {{ font-size: 1.12rem; }}
    .ex-title h3 {{ font-size: 1.28rem; }}
    .who {{ grid-template-columns: 1fr 1fr; gap: 10px 16px; }}
    .links .btn {{ flex: 1 1 auto; }}

    .pmap-graph {{ margin-top: 18px; border-radius: 14px; }}
    .pg-hint {{ display: none; }}
  }}

  @media (max-width: 440px) {{
    .wrap {{ padding: 0 14px; }}
    header.hero {{ padding: 34px 14px 4px; }}
    .hero h1 {{ font-size: 1.8rem; }}
    .toc {{ padding: 20px 15px; border-radius: 18px; }}
    .toc-groups {{ grid-template-columns: 1fr; }}
    .toc-app {{ font-size: .7rem; }}
    .exhibit {{ padding: 15px; }}
    .who {{ grid-template-columns: 1fr; }}
    .btn {{ padding: 11px 14px; font-size: .82rem; }}
  }}

  /* 문제 해결 지도: 네트워크 그래프 + 도메인 목차 */
  .toc-dot {{ display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 2px; vertical-align: baseline; }}
  .toc-group {{ scroll-margin-top: 20px; }}
  .pmap-graph {{
    position: relative; margin-top: 24px; border: 1px solid var(--border); border-radius: 18px;
    overflow: hidden; touch-action: pan-y;
    background: radial-gradient(120% 130% at 50% 0%, rgba(91,141,239,.10), transparent), var(--bg);
  }}
  .pmap-graph canvas {{ display: block; width: 100%; cursor: grab; }}
  .pg-tip {{
    position: absolute; pointer-events: none; z-index: 5; max-width: 250px;
    background: rgba(11,13,18,.94); border: 1px solid var(--border); border-radius: 10px;
    padding: 8px 12px; font-size: .8rem; line-height: 1.45; opacity: 0; transition: opacity .12s;
  }}
  .pg-tip b {{ display: block; font-size: .84rem; margin-bottom: 2px; }}
  .pg-tip .pg-pain {{ color: var(--muted); }}
  .pg-hint {{ position: absolute; bottom: 10px; right: 14px; font-size: .7rem; color: var(--muted); opacity: .85; pointer-events: none; }}
  .pmap-more {{ margin-top: 22px; text-align: center; font-size: .88rem; font-weight: 700; }}
  .pmap-more a {{ color: var(--accent); }}
  .pmap-more a:hover {{ text-decoration: underline; }}

  .soon {{ margin-top: 56px; text-align: center; }}
  .soon h2 {{ font-size: 1.2rem; color: var(--muted); font-weight: 600; margin-bottom: 16px; }}
  .soon-list {{ display: flex; flex-wrap: wrap; gap: 8px; justify-content: center; }}
  .soon-chip {{
    font-size: .85rem; color: var(--muted);
    background: var(--bg-soft); border: 1px dashed var(--border);
    padding: 6px 14px; border-radius: 999px;
  }}

  footer {{ text-align: center; color: var(--muted); font-size: .82rem; padding: 40px 20px 60px; border-top: 1px solid var(--border); }}
  footer a {{ color: var(--accent); }}
</style>
</head>
<body>
  <div class="lang-toggle" role="group" aria-label="언어 · 테마 / Language · Theme">
    <button type="button" class="lang-btn" data-set-lang="ko">한국어</button>
    <button type="button" class="lang-btn" data-set-lang="en">EN</button>
    <button type="button" class="lang-btn theme-btn" id="themeBtn" aria-label="테마 전환 / Toggle theme"><span class="ti-dark">☀️</span><span class="ti-light">🌙</span></button>
  </div>
  <header class="hero">
    <div class="wrap">
      <h1>{bi("리이오의 쇼케이스", "Leeo's Showcase")}</h1>
      <p>{bi(f"일상의 문제를 앱으로 푸는 1인 개발자 리이오 — 출시 앱 {released_n}종", f"Leeo, an indie developer solving everyday problems with apps — {released_n} on the App Store")}</p>
    </div>
  </header>

  <main>
    <div class="wrap">
      {render_from_posts(by_slug, copy_map, copy_map_en)}
      {toc_html}
      {sections_html}
    </div>
  </main>

  <footer>
    <p class="sitenav"><a href="lifecycle.html">{bi("제품 여정", "Product Journey")}</a> · <a href="maturity.html">{bi("서비스 숙성도", "Service Maturity")}</a> · <a href="service-check.html">{bi("서비스 점검", "Service Check")}</a> · <a href="business.html">{bi("비즈니스 모델", "Business Model")}</a> · <a href="paywalls.html">{bi("페이월", "Paywalls")}</a> · <a href="category.html">{bi("범주 · 언어", "Positioning")}</a> · <a href="reddit-launch.html">{bi("레딧 출격", "Reddit Launch")}</a> · <a href="shop.html">{bi("생활도구점", "Everyday Tools")}</a> · <a href="personas.html">{bi("앱이 사람이라면", "If Apps Were People")}</a> · <a href="buyers.html">{bi("누가 왜 돈을 낼까", "Who Pays, and Why")}</a> · <a href="feedback.html">{bi("피드백 화면", "Feedback Screens")}</a> · <a href="hub.html">{bi("페이지 모음", "All Pages")}</a></p>
    <p>{bi(f"마지막 업데이트 {updated}", f"Last updated {updated}")} · <a href="https://github.com/M1zz/app-portfolio" target="_blank" rel="noopener">GitHub</a></p>
  </footer>

  <script>window.PMAP_GRAPH = {pmap_graph_json};</script>
  <script>{GRAPH_JS}</script>
  <script>
  (function () {{
    var root = document.documentElement;
    function apply(lang) {{
      root.setAttribute('data-lang', lang);
      root.setAttribute('lang', lang === 'en' ? 'en' : 'ko');
    }}
    var saved = null;
    try {{ saved = localStorage.getItem('portfolio-lang'); }} catch (e) {{}}
    var lang = (saved === 'ko' || saved === 'en')
      ? saved
      : ((navigator.language || '').toLowerCase().indexOf('ko') === 0 ? 'ko' : 'en');
    apply(lang);
    var btns = document.querySelectorAll('.lang-btn[data-set-lang]');
    for (var i = 0; i < btns.length; i++) {{
      btns[i].addEventListener('click', function () {{
        var l = this.getAttribute('data-set-lang');
        apply(l);
        try {{ localStorage.setItem('portfolio-lang', l); }} catch (e) {{}}
      }});
    }}
    var tb = document.getElementById('themeBtn');
    if (tb) tb.addEventListener('click', function () {{
      var next = root.getAttribute('data-theme') === 'light' ? 'dark' : 'light';
      root.setAttribute('data-theme', next);
      try {{ localStorage.setItem('portfolio-theme', next); }} catch (e) {{}}
    }});
  }})();
  </script>
  <script>
  // 앱스토어 링크에 캠페인 꼬리표 — 이 페이지로 온 사람이 어느 길로 왔는지 App Store 분석에 남긴다.
  // ?src=ig 처럼 들어오면 ct=ig-profile, 없으면 온 곳(인스타 · 스레드 · X)으로 짐작하고, 그것도 없으면 portfolio.
  (function () {{
    var src = (new URLSearchParams(location.search).get('src') || '').toLowerCase().replace(/[^a-z0-9]/g, '').slice(0, 12);
    if (!src) {{
      var r = document.referrer || '';
      src = /instagram\.com/.test(r) ? 'ig' : /threads\.(net|com)/.test(r) ? 'threads' : /(^|\.)(x|twitter|t)\.com?/.test(r.replace(/^https?:\/\//, '').split('/')[0]) ? 'x' : '';
    }}
    var ct = src ? src + '-profile' : 'portfolio';
    var links = document.querySelectorAll('a[href*="apps.apple.com"]');
    for (var i = 0; i < links.length; i++) {{
      try {{
        var u = new URL(links[i].href);
        u.pathname = '/app/' + u.pathname.split('/').pop();   // 나라를 빼면 보는 사람의 스토어로 열린다
        u.searchParams.set('pt', '121139664');
        u.searchParams.set('ct', ct);
        links[i].href = u.toString();
      }} catch (e) {{}}
    }}
  }})();
  </script>
</body>
</html>
"""


README_FILE = ROOT / "README.md"
APPS_START = "<!-- APPS:START -->"
APPS_END = "<!-- APPS:END -->"


def render_readme_section(apps):
    released = [a for a in apps if is_live(a)]
    released.sort(
        key=lambda a: (
            -(((a.get("_store") or {}).get("ratingCount")) or 0),
            a.get("name") or "",
        )
    )
    upcoming = [a for a in apps if a not in released]

    lines = [
        APPS_START,
        "<!-- 이 섹션은 `python3 scripts/build-portfolio-site.py` 실행 시 자동 생성됩니다. -->",
        "",
        "| | 앱 | 분류 | 평점 | 가격 |",
        "|:--:|---|---|---|---|",
    ]
    for a in released:
        s = a["_store"]
        icon = s.get("icon")
        icon_md = (
            f'<img src="{icon}" width="44" height="44" style="border-radius:10px">'
            if icon
            else ""
        )
        name = a.get("name") or s.get("trackName") or a["_slug"]
        name_en = a.get("nameEn")
        name_cell = f"**[{name}]({s['url']})**"
        if name_en and name_en != name:
            name_cell += f"<br><sub>{name_en}</sub>"
        genre = s.get("genre") or "-"
        rating = s.get("rating")
        rating_cell = (
            f"⭐ {rating:.1f} ({s.get('ratingCount') or 0:,})" if rating else "–"
        )
        price = s.get("price") or "-"
        lines.append(f"| {icon_md} | {name_cell} | {genre} | {rating_cell} | {price} |")

    lines += [
        "",
        f"> 🌐 전체 쇼케이스 보기 → **https://M1zz.github.io/app-portfolio/**",
        APPS_END,
    ]
    return "\n".join(lines)


def update_readme(apps):
    if not README_FILE.exists():
        return
    text = README_FILE.read_text(encoding="utf-8")
    if APPS_START not in text or APPS_END not in text:
        print("   ⚠️ README 마커 없음 — 건너뜀")
        return
    pre = text.split(APPS_START)[0]
    post = text.split(APPS_END)[1]
    new_text = pre + render_readme_section(apps) + post
    if new_text != text:
        README_FILE.write_text(new_text, encoding="utf-8")
        print("   ✓ README.md 앱 목록 갱신")


def main():
    fetch = "--no-fetch" not in sys.argv
    print("📦 앱 데이터 로드 중...")
    apps = load_apps()
    print(f"   {len(apps)}개 앱 발견")
    print("🌐 앱스토어 정보 수집 중..." if fetch else "💾 캐시 사용 (--no-fetch)")
    apps = enrich(apps, fetch=fetch)
    content = load_content()
    content_en = load_content_en()
    problem_map = load_problem_map()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    html = render(apps, content, content_en, problem_map)
    OUT_FILE.write_text(html, encoding="utf-8")
    update_readme(apps)
    released = sum(1 for a in apps if is_live(a))
    print(f"✅ 생성 완료: {OUT_FILE.relative_to(ROOT)} (출시 {released} / 전체 {len(apps)})")


if __name__ == "__main__":
    main()
