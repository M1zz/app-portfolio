#!/usr/bin/env python3
"""
피드백 화면 설계 — 사람들에게 '이런 앱이 있다'를 보여 주고 의견을 받는 화면의 위계와 앱별 설계도.

  docs/feedback.html   공개 (GitHub Pages)

· 위계: 피드백 모음(모든 앱) → 앱 소개 다섯 장 → 고마워요. 모든 앱이 같은 틀을 쓴다.
· 앱 소개 다섯 장: ① 이런 앱이 있어요 ② 이런 순간 ③ 이렇게 풀어요 ④ 1분만 써 보기 ⑤ 알려 주세요.
· 손으로 쓰는 것: scripts/feedback-screens.json (장면 3 · 1분 과제 · 질문 3).
· 가져오는 것: scripts/showcase-content.json (한 줄 · 쓰는 사람 · 상황 · 문제 · 해결),
  App Store 캐시 (아이콘 · 스크린샷 · 가격), 앱 JSON (지원 페이지 · 제품 여정 단계).
· 앱마다 두 갈래: 서비스 피드백(위 다섯 장, '이 앱이 쓸모 있나') · 앱 화면 피드백('이 화면이 쓰기 편한가').
  앱 화면 피드백은 scripts/app-screens.json — 소스를 읽어 만든 실제 화면의 위계, 화면마다 그림 · 가는 길 · 질문.
  그림은 지금 빌드를 시뮬레이터로 찍어 docs/screens/<앱>/<이름>.jpg 에 둔다.
· 폐기 앱은 넣지 않는다. 설계 내용이 없는 앱은 빌드 때 알려 준다.
"""
import ast
import importlib.util
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("hub", os.path.join(HERE, "build-portfolio-hub.py"))
hub = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hub)

OUT = os.path.join(hub.DOCS, "feedback.html")
SRC = os.path.join(HERE, "feedback-screens.json")
UI = os.path.join(HERE, "app-screens.json")
SHOW = os.path.join(HERE, "showcase-content.json")
CACHE = os.path.join(HERE, ".appstore-cache.json")
esc = hub.esc

# 앱 소개 다섯 장 — 위계도와 설계도가 같은 목록을 쓴다.
# (번호, 화면 이름, 이 화면이 하는 일, 들어가는 것, 원본)
SCREENS = [
    ("①", "이런 앱이 있어요", "3초 안에 무슨 앱인지 안다",
     "아이콘 · 이름 · 한 줄 소개 · 이런 분께", "쇼케이스 tagline · hook"),
    ("②", "이런 순간", "'내 얘기네' 하고 고개를 끄덕인다",
     "쓰는 사람 · 그 사람이 겪는 순간 · 지금의 불편", "쇼케이스 persona · context · problem"),
    ("③", "이렇게 풀어요", "앱이 무엇을 바꾸는지 그림으로 본다",
     "해결 한 줄 · 스크린샷 · 장면 3개", "쇼케이스 solution · 스토어 스크린샷 · 장면"),
    ("④", "1분만 써 보기", "설명이 아니라 손으로 겪는다",
     "받기 버튼 · 가격 · 해 볼 일 하나", "1분 과제 · 스토어 가격"),
    ("⑤", "알려 주세요", "겪은 것을 한 줄씩 돌려준다",
     "그 앱에서 가장 알고 싶은 질문 3개 · 자유 의견 · 보내기", "질문 3 · 지원 페이지"),
]

RULES = [
    ("한 화면에 말 하나", "화면마다 하는 일이 하나다. 두 가지를 말하고 싶으면 화면을 나눈다."),
    ("질문까지 30초", "다섯 장을 넘겨 ⑤에 닿기까지 30초를 넘기지 않는다. 글은 한 화면에 세 줄 안팎."),
    ("써 본 뒤에 묻는다", "④에서 손으로 겪고 나서 ⑤로 간다. 안 써 본 사람의 의견은 첫인상으로 따로 받는다."),
    ("질문은 셋, 한 줄 답", "그 앱에서 가장 모르는 것 셋만 묻는다. 별점보다 '무엇이 걸렸나'를 묻는다."),
]

CSS = """
  .note{font-size:1rem;color:var(--muted);max-width:720px;margin-bottom:22px;word-break:keep-all}
  .note b{color:var(--text)}
  h2{font-size:1.25rem;letter-spacing:-.01em;margin:0 0 6px}
  .sub{font-size:1rem;color:var(--muted);margin-bottom:18px;max-width:720px;word-break:keep-all}

  /* 위계도 */
  .tree{display:grid;gap:10px;margin-bottom:22px}
  .lv{display:grid;grid-template-columns:72px 1fr;gap:12px;align-items:stretch}
  .lv>.tag{display:flex;flex-direction:column;justify-content:center;align-items:center;gap:2px;
    border-radius:14px;background:var(--bg-soft);border:1px solid var(--border);font-weight:800}
  .lv>.tag small{font-size:.8rem;font-weight:700;color:var(--muted)}
  .node{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:14px 16px}
  .node b{font-size:1.05rem}
  .node p{font-size:.95rem;color:var(--muted);word-break:keep-all}
  .flow{display:grid;grid-template-columns:repeat(5,1fr);gap:8px;counter-reset:s}
  .flow .node{position:relative;display:flex;flex-direction:column;gap:6px;padding:13px 13px 12px}
  .flow .node .n{font-size:1.25rem;font-weight:800;color:var(--accent);line-height:1}
  .flow .node .does{font-size:.95rem;font-weight:700;color:var(--text);word-break:keep-all}
  .flow .node dl{display:grid;gap:4px;margin-top:auto;padding-top:8px;border-top:1px dashed var(--border)}
  .flow .node dt{font-size:.78rem;font-weight:800;color:var(--muted)}
  .flow .node dd{font-size:.86rem;word-break:keep-all}
  .flow .node:not(:last-child)::after{content:"→";position:absolute;right:-9px;top:14px;
    font-weight:800;color:var(--accent);background:var(--bg);line-height:1;padding:0 1px}
  .down{text-align:center;color:var(--accent);font-weight:800;line-height:1;margin-left:84px}
  .rules{display:grid;grid-template-columns:repeat(2,1fr);gap:10px;margin-bottom:44px}
  .rules div{border-left:3px solid var(--accent);background:var(--card);border-radius:4px 12px 12px 4px;padding:11px 14px}
  .rules b{font-size:1rem}
  .rules p{font-size:.95rem;color:var(--muted);word-break:keep-all}
  @media(max-width:860px){.flow{grid-template-columns:1fr 1fr}.flow .node::after{display:none}}
  @media(max-width:560px){.lv{grid-template-columns:1fr}.lv>.tag{flex-direction:row;justify-content:flex-start;
    padding:6px 12px;gap:8px}.down{margin-left:0}.flow{grid-template-columns:1fr}.rules{grid-template-columns:1fr}}

  /* 앱 고르기 */
  .pick{display:grid;gap:12px;margin-bottom:22px}
  .pick .g{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
  .pick .gl{font-size:.85rem;font-weight:800;color:var(--muted);width:100%}
  .pick button{font:inherit;font-size:.9rem;font-weight:700;cursor:pointer;color:var(--text);
    display:inline-flex;align-items:center;gap:6px;background:var(--card);border:1px solid var(--border);
    padding:3px 11px 3px 3px;border-radius:999px}
  .pick button:hover{border-color:var(--accent)}
  .pick button.on{border-color:transparent;background:linear-gradient(120deg,var(--accent),var(--accent-2));color:#fff}
  .pick .ic{width:24px;height:24px;border-radius:6px;object-fit:cover;flex:none;background:var(--bg-soft)}
  .pick .ic.fb{display:inline-grid;place-items:center;font-size:.7rem;font-weight:800;color:var(--muted)}

  /* 설계도 */
  .bp{border:1px solid var(--border);border-radius:18px;background:var(--bg-soft);padding:18px}
  .bp-h{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin-bottom:16px}
  .bp-h .ic{width:48px;height:48px;border-radius:12px;object-fit:cover;flex:none;border:1px solid var(--border);background:var(--card)}
  .bp-h .ic.fb{display:inline-grid;place-items:center;font-weight:800;color:var(--muted)}
  .bp-h h3{font-size:1.2rem}
  .bp-h .meta{font-size:.9rem;color:var(--muted)}
  .bp-h .links{margin-left:auto;display:flex;gap:6px;flex-wrap:wrap}
  .bp-h .links a{font-size:.85rem;font-weight:700;text-decoration:none;color:var(--text);
    border:1px solid var(--border);background:var(--card);padding:4px 11px;border-radius:999px}
  .bp-h .links a:hover{border-color:var(--accent);color:var(--accent)}
  .phones{display:flex;gap:16px;overflow-x:auto;padding:4px 2px 12px;scroll-snap-type:x mandatory}
  .ph{flex:none;width:248px;scroll-snap-align:start;display:flex;flex-direction:column;gap:8px}
  .ph .cap{font-size:.9rem;font-weight:800}
  .ph .cap span{color:var(--accent);margin-right:4px}
  .scr{flex:1;min-height:500px;border-radius:30px;border:6px solid var(--border);background:var(--card);
    padding:22px 16px 16px;display:flex;flex-direction:column;gap:10px;position:relative}
  .scr::before{content:"";position:absolute;top:7px;left:50%;transform:translateX(-50%);
    width:64px;height:6px;border-radius:9px;background:var(--border)}
  .scr .ey{font-size:.75rem;font-weight:800;letter-spacing:.06em;color:var(--muted)}
  .scr h4{font-size:1.08rem;line-height:1.4;word-break:keep-all;letter-spacing:-.01em}
  .scr p{font-size:.86rem;line-height:1.55;color:var(--muted);word-break:keep-all}
  .scr .big{width:76px;height:76px;border-radius:18px;object-fit:cover;border:1px solid var(--border);background:var(--bg-soft)}
  .scr .big.fb{display:grid;place-items:center;font-size:1.6rem;font-weight:800;color:var(--muted)}
  .scr .cover{flex:1;display:flex;flex-direction:column;justify-content:center;align-items:center;
    text-align:center;gap:10px}
  .scr .nm{font-size:.95rem;font-weight:800}
  .scr .who{font-size:.8rem;font-weight:700;color:var(--accent);background:var(--bg-soft);
    border-radius:10px;padding:8px 10px;word-break:keep-all;line-height:1.5}
  .scr .quote{font-size:.88rem;line-height:1.6;border-left:3px solid var(--accent-2);padding-left:10px;word-break:keep-all}
  .scr .pain{margin-top:auto;font-size:.84rem;background:var(--bg-soft);border-radius:10px;padding:9px 10px;
    color:var(--text);word-break:keep-all;line-height:1.55}
  .scr .pain b{display:block;font-size:.74rem;color:var(--muted);margin-bottom:2px}
  .scr .shots{display:flex;gap:6px;justify-content:center}
  .scr .shots img,.scr .shots i{width:62px;height:124px;border-radius:9px;object-fit:cover;
    border:1px solid var(--border);background:var(--bg-soft);display:block}
  .scr .shots i{display:grid;place-items:center;font-style:normal;font-size:.7rem;color:var(--muted)}
  .scr ol{list-style:none;display:grid;gap:7px;counter-reset:k}
  .scr ol li{counter-increment:k;font-size:.82rem;line-height:1.45;word-break:keep-all;
    padding-left:22px;position:relative;color:var(--muted)}
  .scr ol li::before{content:counter(k);position:absolute;left:0;top:1px;width:16px;height:16px;
    border-radius:5px;background:var(--accent);color:#fff;font-size:.68rem;font-weight:800;
    display:grid;place-items:center}
  .scr ol li b{color:var(--text);display:block}
  .scr .btn{margin-top:auto;text-align:center;font-size:.88rem;font-weight:800;color:#fff;border-radius:12px;
    padding:10px;background:linear-gradient(120deg,var(--accent),var(--accent-2))}
  .scr .btn.ghost{background:none;color:var(--accent);border:1px solid var(--accent)}
  .scr .task{border:1.5px dashed var(--accent);border-radius:12px;padding:11px;font-size:.88rem;
    line-height:1.55;word-break:keep-all}
  .scr .task b{display:block;font-size:.74rem;color:var(--accent);margin-bottom:3px}
  .scr .q{display:grid;gap:4px}
  .scr .q span{font-size:.8rem;font-weight:700;line-height:1.45;word-break:keep-all}
  .scr .q i{display:block;height:24px;border-radius:7px;border:1px solid var(--border);background:var(--bg-soft)}
  .scr .q i.tall{height:38px}
  .ph .src{font-size:.78rem;color:var(--muted);word-break:keep-all}
  .end{margin-top:14px;font-size:.95rem;color:var(--muted);word-break:keep-all}
  .end b{color:var(--text)}

  /* 두 갈래 */
  .kinds{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-bottom:34px}
  .kinds div{background:var(--card);border:1px solid var(--border);border-radius:14px;padding:14px 16px}
  .kinds b{font-size:1.05rem}
  .kinds em{font-style:normal;display:block;font-size:.95rem;font-weight:700;color:var(--accent);margin:2px 0 4px}
  .kinds p{font-size:.95rem;color:var(--muted);word-break:keep-all}
  @media(max-width:560px){.kinds{grid-template-columns:1fr}}
  .pick button em{font-style:normal;font-size:.72rem;font-weight:800;color:var(--ok);margin-left:2px}
  .pick button.on em{color:#fff}
  .seg{display:inline-flex;gap:4px;padding:4px;border-radius:999px;background:var(--card);
    border:1px solid var(--border);margin-bottom:16px;flex-wrap:wrap}
  .seg button{font:inherit;font-size:.92rem;font-weight:700;cursor:pointer;color:var(--muted);
    background:none;border:0;padding:6px 14px;border-radius:999px}
  .seg button.on{background:linear-gradient(120deg,var(--accent),var(--accent-2));color:#fff}
  .seg button small{font-weight:600;opacity:.8;margin-left:4px}
  .ui-note{font-size:.95rem;color:var(--muted);margin-bottom:14px;word-break:keep-all;max-width:760px}
  .ui-note b{color:var(--text)}
  .ug{margin-bottom:20px}
  .ug h4{font-size:1rem;margin-bottom:8px;display:flex;align-items:center;gap:8px}
  .ug h4 span{font-size:.8rem;font-weight:700;color:var(--muted)}
  .row{display:flex;gap:12px;overflow-x:auto;padding:2px 2px 10px;scroll-snap-type:x mandatory}
  .sc{flex:none;width:228px;scroll-snap-align:start;background:var(--card);border:1px solid var(--border);
    border-radius:16px;padding:12px;display:flex;flex-direction:column;gap:8px}
  .sc .img{width:100%;aspect-ratio:600/1304;border-radius:14px;overflow:hidden;background:var(--bg-soft);
    border:1px solid var(--border)}
  .sc .img img{width:100%;height:100%;object-fit:cover;object-position:top;display:block}
  .sc .img.none{display:grid;place-items:center;text-align:center;padding:14px;font-size:.82rem;color:var(--muted);
    border-style:dashed;word-break:keep-all}
  .sc b{font-size:1rem}
  .sc .wh{font-size:.8rem;color:var(--accent);font-weight:700;word-break:keep-all;line-height:1.45}
  .sc p{font-size:.85rem;color:var(--muted);word-break:keep-all;line-height:1.5}
  .sc .q{display:grid;gap:4px}
  .sc .q span{font-size:.8rem;font-weight:700;line-height:1.45;word-break:keep-all}
  .sc .q i{display:block;height:22px;border-radius:7px;border:1px solid var(--border);background:var(--bg-soft)}
  .ui-none{border:1px dashed var(--border);border-radius:14px;padding:22px;color:var(--muted);font-size:.95rem;word-break:keep-all}
  .ui-none b{color:var(--text)}
"""

JS = """
<script>
(function(){
  var btns = document.querySelectorAll('.pick button'), bps = document.querySelectorAll('.bp');
  function show(slug, scroll){
    var hit = false;
    bps.forEach(function(b){ var on = b.id === 'bp-' + slug; b.hidden = !on; if (on) hit = true; });
    if (!hit) return false;
    btns.forEach(function(x){ x.classList.toggle('on', x.getAttribute('data-s') === slug); });
    if (scroll) document.getElementById('bp-' + slug).scrollIntoView({behavior: 'smooth', block: 'start'});
    return true;
  }
  var kind = 'svc';
  function setKind(k){
    kind = k;
    document.querySelectorAll('.seg button').forEach(function(x){ x.classList.toggle('on', x.getAttribute('data-k') === k); });
    document.querySelectorAll('.pane').forEach(function(x){ x.hidden = x.getAttribute('data-k') !== k; });
  }
  document.querySelectorAll('.seg button').forEach(function(b){
    b.addEventListener('click', function(){ setKind(b.getAttribute('data-k')); });
  });
  setKind(kind);
  btns.forEach(function(b){
    b.addEventListener('click', function(){
      var s = b.getAttribute('data-s');
      show(s, true);
      try { history.replaceState(null, '', '#' + s); } catch (e) {}
    });
  });
  var h = (location.hash || '').slice(1);
  if (!h || !show(h, true)) show(btns[0].getAttribute('data-s'), false);
})();
</script>
"""


def load_cache():
    cache = json.load(open(CACHE, encoding="utf-8")) if os.path.exists(CACHE) else {}
    return {k: v for k, v in cache.items() if isinstance(v, dict)}


def shots_of(store):
    s = store.get("screenshots") or []
    if isinstance(s, str):
        try:
            s = ast.literal_eval(s)
        except (ValueError, SyntaxError):
            s = []
    return [u for u in s if isinstance(u, str)][:3]


def big_icon(app):
    if app.get("_icon"):
        return '<img class="big" src="%s" alt="" loading="lazy">' % esc(app["_icon"])
    return '<span class="big fb">%s</span>' % esc((app.get("name") or "?")[:1])


def phone(i, body):
    n, title, does, _has, src = SCREENS[i]
    return ('<div class="ph"><div class="cap"><span>%s</span>%s</div><div class="scr">%s</div>'
            '<div class="src">%s · 원본: %s</div></div>' % (n, esc(title), body, esc(does), esc(src)))


def ui_pane(slug, ui):
    """앱 화면 피드백 — 실제 화면을 사는 곳별로 늘어놓고, 화면마다 그림 · 가는 길 · 하는 일 · 질문."""
    if not ui:
        return ('<div class="ui-none"><b>아직 화면 지도가 없습니다.</b> 소스를 읽어 화면의 위계를 정리하고, '
                '지금 빌드를 시뮬레이터로 화면마다 찍어 붙입니다. 클립키보드에서 먼저 만들었습니다.</div>')
    n = sum(len(g["screens"]) for g in ui["groups"])
    shot_n = sum(1 for g in ui["groups"] for x in g["screens"] if x.get("shot"))
    groups = ""
    for g in ui["groups"]:
        cards = ""
        for x in g["screens"]:
            img = ('<div class="img"><img src="screens/%s/%s.jpg" alt="%s 화면" loading="lazy"></div>'
                   % (esc(slug), esc(x["shot"]), esc(x["t"])) if x.get("shot")
                   else '<div class="img none">아직 그림이 없습니다. 이 화면은 손으로 열어 찍어야 합니다.</div>')
            cards += ('<div class="sc">%s<b>%s</b><div class="wh">%s</div><p>%s</p>%s</div>'
                      % (img, esc(x["t"]), esc(x["where"]), esc(x["does"]),
                         "".join('<div class="q"><span>%s</span><i></i></div>' % esc(q) for q in x["ask"])))
        groups += ('<div class="ug"><h4>%s<span>%d화면</span></h4><div class="row">%s</div></div>'
                   % (esc(g["t"]), len(g["screens"]), cards))
    return ('<p class="ui-note"><b>화면 %d개 · 그림 %d장.</b> %s 화면마다 그 화면을 써 본 사람에게 묻는 질문 둘을 붙였습니다. '
            '원본: %s.</p>%s' % (n, shot_n, esc(ui.get("note", "")), esc(ui.get("source", "")), groups))


def blueprint(app, sc, fb, store, ui=None):
    name = app.get("name") or app["_slug"]
    stage = (app.get("lifecycle") or {}).get("stage")
    price = (store.get("price") or "").strip()
    price_label = "무료" if price in ("", "0", "무료", "Free") else price
    shots = shots_of(store)
    shot_html = "".join('<img src="%s" alt="" loading="lazy">' % esc(u) for u in shots)
    shot_html += '<i>그림 없음</i>' * (3 - len(shots))

    s1 = ('<div class="cover">%s<div class="nm">%s</div><h4>%s</h4><p>%s</p></div>'
          '<div class="btn">어떤 앱인지 보기</div>'
          % (big_icon(app), esc(name), esc(sc.get("tagline")), esc(sc.get("hook") or "")))
    s2 = ('<div class="ey">이런 순간</div><div class="who">%s</div><div class="quote">%s</div>'
          '<div class="pain"><b>지금은</b>%s</div>'
          % (esc(sc.get("persona")), esc(sc.get("context")), esc(sc.get("problem"))))
    s3 = ('<div class="ey">이렇게 풀어요</div><h4>%s</h4><div class="shots">%s</div><ol>%s</ol>'
          % (esc(sc.get("tagline")), shot_html,
             "".join('<li><b>%s</b>%s</li>' % (esc(x["t"]), esc(x["d"])) for x in fb["scenes"])))
    s4 = ('<div class="ey">1분만 써 보기</div><h4>설명보다 한 번 만져 보는 게 빨라요</h4>'
          '<div class="task"><b>이것 하나만 해 보세요</b>%s</div>'
          '<p>써 보고 이 화면으로 돌아오면, 마지막 장에서 몇 가지만 여쭤볼게요.</p>'
          '<div class="btn">App Store에서 받기 · %s</div>'
          % (esc(fb["try"]), esc(price_label)))
    s5 = ('<div class="ey">알려 주세요</div><h4>써 보니 어땠나요?</h4>%s'
          '<div class="q"><span>그 밖에 하고 싶은 말</span><i class="tall"></i></div>'
          '<div class="btn">보내기</div>'
          % "".join('<div class="q"><span>%s</span><i></i></div>' % esc(q) for q in fb["ask"]))

    links = ['<a href="%s">쇼케이스</a>' % hub.intro_link(app)]
    if app.get("appStoreUrl"):
        links.append('<a href="%s" target="_blank" rel="noopener">App Store</a>' % esc(app["appStoreUrl"]))
    if app.get("supportUrl"):
        links.append('<a href="%s" target="_blank" rel="noopener">지원 페이지</a>' % esc(app["supportUrl"]))
    return ('<article class="bp" id="bp-%s" hidden><div class="bp-h">%s<div><h3>%s</h3>'
            '<div class="meta">%s · %s · 스크린샷 %d장</div></div><div class="links">%s</div></div>'
            '<div class="seg"><button data-k="svc">서비스 피드백<small>쓸모 있나</small></button>'
            '<button data-k="ui">앱 화면 피드백<small>%s</small></button></div>'
            '<div class="pane" data-k="svc"><div class="phones">%s</div>'
            '<p class="end"><b>보낸 뒤</b> 고마워요 화면에서 다른 앱 둘러보기로 피드백 모음에 돌아갑니다. '
            '의견은 지원 페이지로 모입니다.</p></div>'
            '<div class="pane" data-k="ui" hidden>%s</div></article>'
            % (esc(app["_slug"]), hub.icon_img(app), esc(name),
               esc(hub.STAGE_SHORT.get(stage, "")), esc(price_label), len(shots), "".join(links),
               ("화면 %d개" % sum(len(g["screens"]) for g in ui["groups"])) if ui else "아직 없음",
               "".join(phone(i, b) for i, b in enumerate([s1, s2, s3, s4, s5])),
               ui_pane(app["_slug"], ui)))


def hierarchy(n):
    flow = "".join(
        '<div class="node"><span class="n">%s</span><b>%s</b><span class="does">%s</span>'
        '<dl><div><dt>들어가는 것</dt><dd>%s</dd></div><div><dt>원본</dt><dd>%s</dd></div></dl></div>'
        % (num, esc(t), esc(does), esc(has), esc(src)) for num, t, does, has, src in SCREENS)
    rules = "".join('<div><b>%s</b><p>%s</p></div>' % (esc(t), esc(d)) for t, d in RULES)
    return (
        '<h2>두 가지 피드백</h2>'
        '<div class="kinds">'
        '<div><b>서비스 피드백</b><em>이 앱이 쓸모 있나</em>'
        '<p>앱을 처음 보는 사람에게 이런 앱이 있다고 소개하고, 써 본 뒤 쓸모를 묻습니다. '
        '모든 앱이 같은 다섯 장을 씁니다. 아래 화면 위계가 이 틀입니다.</p></div>'
        '<div><b>앱 화면 피드백</b><em>이 화면이 쓰기 편한가</em>'
        '<p>앱의 실제 화면을 처음 실행 · 탭 · 시트 · 확장처럼 사는 곳별로 늘어놓고, 화면마다 그림 · 가는 길 · 질문을 붙입니다. '
        '앱마다 화면이 달라 소스를 읽고 지금 빌드를 찍어 하나씩 만듭니다.</p></div>'
        '</div>'
        '<h2>서비스 피드백 화면 위계</h2>'
        '<p class="sub">모든 앱이 같은 틀을 씁니다. 사람들은 피드백 모음에서 앱을 고르고, '
        '그 앱의 소개 다섯 장을 넘긴 뒤, 의견을 보내고 다른 앱으로 돌아갑니다.</p>'
        '<div class="tree">'
        '<div class="lv"><div class="tag">L0<small>모음</small></div><div class="node"><b>피드백 모음</b>'
        '<p>앱 %d개가 아이콘 · 이름 · 한 줄 소개로 한 줄씩 놓입니다. 분야별로 묶고, 고르면 그 앱의 ①로 갑니다.</p></div></div>'
        '<div class="down">↓</div>'
        '<div class="lv"><div class="tag">L1<small>앱 소개</small></div><div class="flow">%s</div></div>'
        '<div class="down">↓</div>'
        '<div class="lv"><div class="tag">L2<small>끝</small></div><div class="node"><b>고마워요</b>'
        '<p>보낸 의견을 받았다고 알리고, 비슷한 분야의 다른 앱 두세 개를 보여 줍니다. 누르면 그 앱의 ①로, '
        '아니면 피드백 모음으로 돌아갑니다.</p></div></div>'
        '</div>'
        '<h2>설계 원칙</h2><div class="rules">%s</div>' % (n, flow, rules))


def render(apps, show, fbdata, cache, uidata=None):
    uidata = uidata or {}
    sc_apps, groups = show.get("apps", {}), show.get("groups", [])
    ls = {a["_slug"]: a for a in hub.live(apps)}
    missing = [s for s in ls if s not in fbdata or s not in sc_apps]
    ready = {s: a for s, a in ls.items() if s not in missing}

    order, seen = [], set()
    for g in groups:
        slugs = [s for s in g["slugs"] if s in ready and s not in seen]
        seen.update(slugs)
        if slugs:
            order.append((g["title"], slugs))
    rest = sorted((s for s in ready if s not in seen), key=lambda s: ready[s].get("name") or s)
    if rest:
        order.append(("📦 그 밖의 앱", rest))

    pick = "".join(
        '<div class="g"><span class="gl">%s</span>%s</div>'
        % (esc(t), "".join('<button data-s="%s">%s%s%s</button>'
                           % (esc(s), hub.icon_img(ready[s]), esc(ready[s].get("name") or s),
                              '<em>화면</em>' if s in uidata else "") for s in slugs))
        for t, slugs in order)
    bps = "".join(
        blueprint(ready[s], sc_apps[s], fbdata[s],
                  cache.get(str(ready[s].get("appStoreId") or "")) or {}, uidata.get(s))
        for _, slugs in order for s in slugs)

    n = len(ready)
    head = ('<div class="eyebrow">Feedback Screens</div><h1>피드백 화면 설계</h1>'
            '<p>앱 %d개를 사람들에게 보여 주고 의견을 받기 위한 화면의 위계와 앱별 설계도입니다. '
            '이 앱이 쓸모 있는지 묻는 서비스 피드백과, 화면이 쓰기 편한지 묻는 앱 화면 피드백 두 갈래로 나눴습니다.</p>' % n)
    main = (
        '<p class="note"><b>설계도이지 완성된 화면이 아닙니다.</b> 휴대폰 틀 안의 글은 실제로 들어갈 문구이고, '
        '버튼과 입력칸은 자리만 그렸습니다. 앱 소개 글은 쇼케이스에서, 그림과 가격은 App Store에서 가져오고, '
        '장면 · 1분 과제 · 질문만 따로 썼습니다.</p>'
        '%s'
        '<h2>앱별 설계도</h2>'
        '<p class="sub">앱을 고르면 그 앱의 서비스 피드백 다섯 장과 앱 화면 피드백이 나옵니다. 옆으로 밀어 넘겨 보세요. '
        '<b>화면</b> 표시가 붙은 앱은 화면 지도가 있습니다. 주소 끝에 #앱이름을 붙이면 그 앱으로 바로 열립니다.</p>'
        '<div class="pick">%s</div>%s'
        % (hierarchy(n), pick, bps))
    html = hub.page("피드백 화면 설계 — 리이오의 앱 포트폴리오",
                    "앱 %d개를 소개하고 의견을 받는 화면 다섯 장의 위계와 앱별 설계도" % n,
                    {"head": head, "main": main}, "feedback", CSS, JS)
    return html, missing, n


def main():
    apps = hub.load_apps()
    show = json.load(open(SHOW, encoding="utf-8"))
    fbdata = json.load(open(SRC, encoding="utf-8")).get("apps", {})
    uidata = json.load(open(UI, encoding="utf-8")).get("apps", {}) if os.path.exists(UI) else {}
    html, missing, n = render(apps, show, fbdata, load_cache(), uidata)
    with open(OUT, "w", encoding="utf-8") as fh:
        fh.write(html)
    print("  [공개] %s — %d개" % (os.path.relpath(OUT, hub.ROOT), n))
    if missing:
        print("  ⚠️ 설계 내용이 없는 앱 %d개: %s — scripts/feedback-screens.json · showcase-content.json 에 추가"
              % (len(missing), ", ".join(missing)))


if __name__ == "__main__":
    main()
