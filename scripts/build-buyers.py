#!/usr/bin/env python3
"""
누가 왜 돈을 낼까 — 앱 · 아이디어마다 돈을 낼 사람, 지갑을 여는 순간, 내는 이유, 안 낼 이유를 예상한 페이지.

  docs/buyers.html   공개 (GitHub Pages)

· 내용: scripts/buyers.json (앱마다 odds = high | mid | low, reason, who, need, when, why, doubt, fix — fix 는 낼 가능성이 낮은 앱에만) — 손으로 쓴 예상.
· 아이디어: 제품 여정 1단계(Pre-MVP) 앱. 그 위는 앱.
· 순서: 낼 가능성 높은 순, 같으면 제품 여정 단계가 높은 앱부터.
· 지금 값: scripts/paywall-plans.json 의 currentPublic(없으면 current).
· 폐기 앱은 넣지 않는다. 예상이 없는 앱은 빌드 때 알려 준다.
"""
import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("hub", os.path.join(HERE, "build-portfolio-hub.py"))
hub = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hub)

OUT = os.path.join(hub.DOCS, "buyers.html")
SRC = os.path.join(HERE, "buyers.json")
PLANS = os.path.join(HERE, "paywall-plans.json")
esc = hub.esc

ODDS = [("high", "높음"), ("mid", "중간"), ("low", "낮음")]
ODDS_KR = dict(ODDS)
ODDS_RANK = {k: i for i, (k, _) in enumerate(ODDS)}

CSS = """
  .note{font-size:1rem;color:var(--muted);max-width:720px;margin-bottom:26px;word-break:keep-all}
  .note b{color:var(--text)}
  h2{font-size:1.25rem;letter-spacing:-.01em;margin:0 0 12px}
  .why{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:10px;margin-bottom:34px}
  .why button{font:inherit;text-align:left;cursor:pointer;color:var(--text);background:var(--card);
    border:1px solid var(--border);border-radius:14px;padding:13px 15px;display:flex;flex-direction:column;gap:8px}
  .why button.on{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent)}
  .why b{font-size:1rem;word-break:keep-all}
  .why .cnt{font-size:1rem;color:var(--muted)}
  .meter{display:flex;height:8px;border-radius:999px;overflow:hidden;background:var(--bg-soft)}
  .meter i{display:block}
  .meter .high{background:var(--ok)} .meter .mid{background:var(--warn)} .meter .low{background:var(--border)}
  .filters{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;align-items:center}
  .filters .lb{font-size:1rem;font-weight:700;color:var(--muted);margin-right:4px}
  .filters button{font:inherit;font-size:1rem;font-weight:700;cursor:pointer;color:var(--text);
    background:var(--card);border:1px solid var(--border);padding:6px 15px;border-radius:999px}
  .filters button.on{background:linear-gradient(120deg,var(--accent),var(--accent-2));color:#fff;border-color:transparent}
  .filters .n{opacity:.75;margin-left:5px;font-weight:600}
  .shown{font-size:1rem;color:var(--muted);margin:14px 0 14px}
  .grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(310px,1fr));gap:14px}
  .bc{display:flex;flex-direction:column;gap:12px;background:var(--card);border:1px solid var(--border);
    border-radius:16px;padding:18px;min-width:0}
  .bc .top{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  .bc .ic{width:40px;height:40px;border-radius:10px;flex:none;object-fit:cover;
    background:var(--bg-soft);border:1px solid var(--border)}
  .bc .ic.fb{display:inline-grid;place-items:center;font-size:1rem;font-weight:800;color:var(--muted)}
  .bc .app{font-size:1.05rem;font-weight:700;color:var(--text);text-decoration:none}
  .bc .app:hover{color:var(--accent)}
  .bc .idea{font-size:1rem;font-weight:700;color:var(--accent-2);border:1px dashed var(--accent-2);
    padding:0 9px;border-radius:999px}
  .bc .odds{margin-left:auto;font-size:1rem;font-weight:800;padding:1px 11px;border-radius:999px;
    white-space:nowrap;border:1px solid var(--oc);color:var(--oc)}
  .bc[data-odds=high]{--oc:var(--ok)} .bc[data-odds=mid]{--oc:var(--warn)} .bc[data-odds=low]{--oc:var(--muted)}
  .bc[data-odds=high] .odds{background:var(--ok);color:#06140d}
  .bc h3{font-size:1.12rem;line-height:1.45;letter-spacing:-.01em;word-break:keep-all}
  .bc dl{display:grid;gap:9px}
  .bc dt{font-size:1rem;font-weight:800;color:var(--muted)}
  .bc dd{font-size:1rem;word-break:keep-all}
  .bc .doubt dd{color:var(--muted)}
  .bc .need{background:var(--bg-soft);border-radius:10px;padding:10px 12px}
  .bc .need dt{color:var(--accent)}
  .bc .fix{border:1px solid var(--ok);border-radius:10px;padding:10px 12px}
  .bc .fix dt{color:var(--ok)}
  .bc .need dd{font-weight:600}
  .bc .foot{margin-top:auto;padding-top:11px;border-top:1px solid var(--border);display:grid;gap:5px;
    font-size:1rem;color:var(--muted);word-break:keep-all}
  .bc .foot b{color:var(--text);font-weight:700}
  .empty{font-size:1rem;color:var(--muted);padding:26px 0}
  @media(max-width:560px){.grid{grid-template-columns:1fr}.bc .odds{margin-left:0}}
"""

JS = """
<script>
(function(){
  var state = {odds: 'all', reason: 'all', kind: 'all'};
  var cards = document.querySelectorAll('.bc'), shown = document.getElementById('shown'),
      empty = document.getElementById('empty');
  function apply(){
    var n = 0;
    cards.forEach(function(c){
      var ok = ['odds', 'reason', 'kind'].every(function(k){
        return state[k] === 'all' || c.getAttribute('data-' + k) === state[k]; });
      c.hidden = !ok; if (ok) n++;
    });
    shown.textContent = n + '개 보는 중';
    empty.hidden = n > 0;
  }
  document.querySelectorAll('[data-f]').forEach(function(b){
    b.addEventListener('click', function(){
      var f = b.getAttribute('data-f'), v = b.getAttribute('data-v');
      state[f] = (state[f] === v && f === 'reason') ? 'all' : v;
      document.querySelectorAll('[data-f="' + f + '"]').forEach(function(x){
        x.classList.toggle('on', x.getAttribute('data-v') === state[f]); });
      apply();
    });
  });
  apply();
})();
</script>
"""


def now_price(plan):
    return (plan.get("currentPublic") or plan.get("current") or "").strip()


def render(apps, data, plans):
    buyers, reasons = data.get("apps", {}), data.get("reasons", {})
    ls = hub.live(apps)
    stage = lambda a: (a.get("lifecycle") or {}).get("stage") or 0
    rows, missing = [], []
    for a in ls:
        b = buyers.get(a["_slug"])
        if not b:
            missing.append(a["_slug"])
            continue
        rows.append((a, b))
    rows.sort(key=lambda r: (ODDS_RANK[r[1]["odds"]], -stage(r[0]), r[0].get("name") or r[0]["_slug"]))

    n_odds = {k: 0 for k, _ in ODDS}
    n_kind = {"app": 0, "idea": 0}
    by_reason = {k: {o: 0 for o, _ in ODDS} for k in reasons}
    cards = []
    for a, b in rows:
        kind = "idea" if stage(a) == 1 else "app"
        n_odds[b["odds"]] += 1
        n_kind[kind] += 1
        by_reason[b["reason"]][b["odds"]] += 1
        price = now_price(plans.get(a["_slug"]) or {})
        cards.append(
            '<article class="bc" data-odds="%(o)s" data-reason="%(r)s" data-kind="%(k)s"><div class="top">%(icon)s'
            '<a class="app" href="%(href)s">%(name)s</a>%(idea)s<span class="odds">낼 가능성 %(ok)s</span></div>'
            '<h3>%(who)s</h3><dl>'
            '<div class="need"><dt>니즈</dt><dd>%(need)s</dd></div>'
            '<div><dt>지갑을 여는 순간</dt><dd>%(when)s</dd></div>'
            '<div><dt>왜 내나</dt><dd>%(why)s</dd></div>'
            '<div class="doubt"><dt>안 낼 이유</dt><dd>%(doubt)s</dd></div>%(fix)s</dl>'
            '<div class="foot"><span><b>%(rk)s</b></span>%(price)s</div></article>'
            % {"o": b["odds"], "r": b["reason"], "k": kind, "icon": hub.icon_img(a),
               "href": hub.intro_link(a), "name": esc(a.get("name") or a["_slug"]),
               "idea": '<span class="idea">아이디어</span>' if kind == "idea" else "",
               "ok": ODDS_KR[b["odds"]], "who": esc(b["who"]), "need": esc(b["need"]), "when": esc(b["when"]),
               "why": esc(b["why"]), "doubt": esc(b["doubt"]),
               "fix": ("<div class=\"fix\"><dt>내게 하려면</dt><dd>%s</dd></div>" % esc(b["fix"])) if b.get("fix") else "",
               "rk": esc(reasons[b["reason"]]),
               "price": ('<span>지금 값 · %s</span>' % esc(price)) if price else ""})

    total = len(cards)
    why = ""
    for k, label in sorted(reasons.items(), key=lambda kv: (-(by_reason[kv[0]]["high"] * 100 + by_reason[kv[0]]["mid"]),
                                                             -sum(by_reason[kv[0]].values()))):
        c = by_reason[k]
        n = sum(c.values())
        if not n:
            continue
        meter = "".join('<i class="%s" style="width:%.1f%%"></i>' % (o, 100.0 * c[o] / n) for o, _ in ODDS if c[o])
        why += ('<button data-f="reason" data-v="%s"><b>%s</b><div class="meter">%s</div>'
                '<span class="cnt">%d개 · 높음 %d · 중간 %d · 낮음 %d</span></button>'
                % (k, esc(label), meter, n, c["high"], c["mid"], c["low"]))

    def row(label, f, items):
        return ('<div class="filters"><span class="lb">%s</span>%s</div>' % (label, "".join(
            '<button%s data-f="%s" data-v="%s">%s<span class="n">%d</span></button>'
            % (' class="on"' if v == "all" else "", f, v, t, n) for v, t, n in items)))

    head = ('<div class="eyebrow">Who Pays, and Why</div><h1>누가 왜 돈을 낼까</h1>'
            '<p>앱 %d개와 아이디어 %d개마다 돈을 낼 사람과 그 사람의 니즈, 지갑을 여는 순간, 내는 이유, 안 낼 이유를 적은 예상입니다.</p>'
            % (n_kind["app"], n_kind["idea"]))
    main = (
        '<p class="note"><b>예상이지 측정이 아닙니다.</b> 앱 소개 · 페이월 설계안 · 지금 가격을 읽고 쓴 판단이고, '
        '매출 자료로 잰 값이 아닙니다. 낼 가능성은 그 앱을 쓰게 된 사람이 결제까지 갈지를 본 것이라, '
        '앱이 얼마나 알려졌는지는 들어 있지 않습니다. 낼 가능성이 낮은 앱에는 무엇을 바꾸면 낼지도 적었습니다.</p>'
        '<h2>사람들이 돈을 내는 이유</h2>'
        '<div class="why">%s</div>'
        '<h2>앱 · 아이디어별 예상</h2>%s%s'
        '<p class="shown" id="shown"></p><div class="grid">%s</div>'
        '<p class="empty" id="empty" hidden>이 조건에 맞는 앱이 없습니다.</p>'
        % (why,
           row("낼 가능성", "odds", [("all", "전체", total)] + [(k, t, n_odds[k]) for k, t in ODDS]),
           row("종류", "kind", [("all", "전체", total), ("app", "앱", n_kind["app"]), ("idea", "아이디어", n_kind["idea"])]),
           "".join(cards)))
    html = hub.page("누가 왜 돈을 낼까 — 리이오의 앱 포트폴리오",
                    "앱 %d개와 아이디어 %d개마다 누가, 언제, 왜 돈을 낼지 예상한 페이지" % (n_kind["app"], n_kind["idea"]),
                    {"head": head, "main": main}, "buyers", CSS, JS)
    return html, missing, total


def main():
    apps = hub.load_apps()
    data = json.load(open(SRC, encoding="utf-8"))
    plans = json.load(open(PLANS, encoding="utf-8")).get("apps", {})
    html, missing, total = render(apps, data, plans)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("  [공개] %s — %d개" % (os.path.relpath(OUT, hub.ROOT), total))
    if missing:
        print("  ⚠️ 예상이 없는 앱 %d개: %s — scripts/buyers.json 에 추가" % (len(missing), ", ".join(missing)))


if __name__ == "__main__":
    main()
