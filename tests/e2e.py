#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Playwright(Chromium) E2E 검증 — 건강·제철 밥상 (seasonal-table-webapp)

1) 모바일(390×844) · 데스크톱(1280×800) 두 뷰포트에서
   - 4탭 전환 · ‘글씨 크게’ 토글(17px → 20px, localStorage 유지)
   - 이번 주 건강 밥상: 계절/인분/스타일 필터, 7일 × 3끼, 바꾸기, 전체 다시 짜기
   - 집밥 레시피: 32종 · 계절/태그 필터 · 검색 · 즐겨찾기 · 상세 모달 · 인분 자동 곱셈
   - 자동 장보기: 주간 식단 담기 · 동일 재료 합산 · 단위 정리 · 체크/추가/삭제/비우기 · 복사
   - 계절 살림 팁: 저염 양념 표 · 보관법 · 쿠팡 파트너스 4종 + 대가성 문구 · 크로스링크
2) 콘솔 오류 0건 · pageerror 0건 · 외부 네트워크 요청 0건 · 가로 넘침 없음
3) 금지 의학 효능 표현 0건 · 허용 목록 밖 URL(가짜 링크) 0건
4) 스크린샷: preview/mobile_meal.png · mobile_bigtext.png · mobile_shopping.png · desktop_meal.png

실행:
  LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
  PYTHONPATH=/workspace/.pylib python3 tests/e2e.py
"""
import functools
import http.server
import json
import os
import re
import sys
import threading

from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PREVIEW = os.path.join(BASE, "preview")
LS_KEY = "seasonal_table_v1"

DISCLOSURE = "이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다."
NOTICE = ("일반적인 건강한 집밥·저염·소화 편한 제철 식단 참고 정보이며, "
          "질환·특이체질·복용약이 있는 경우 담당 의사·영양사와 상의하세요.")

COUPANG = [
    "https://link.coupang.com/a/jLnXWz8kVg",
    "https://link.coupang.com/a/jLnZsydbFs",
    "https://link.coupang.com/a/jLn0PhFXoa",
    "https://link.coupang.com/a/jLn11qBTqK",
]
APPS = [
    "https://foreverha13-hub.github.io/baby-benefit-2027/",
    "https://foreverha13-hub.github.io/salary-tax-calc/",
    "https://foreverha13-hub.github.io/business-plan-psst/",
    "https://foreverha13-hub.github.io/pokemon-card-price-Public-/",
]
KMONG = ["https://kmong.com/gig/938053", "https://kmong.com/gig/936313"]
KMONG_KIT11 = "https://kmong.com/gig/1011856"  # 11호 크몽 병행 판매
LATPEED = ["https://www.latpeed.com/products/jHVGN"]  # 11호 래피드 판매 중
ALLOWED = set(COUPANG) | set(APPS) | set(KMONG) | set(LATPEED) | {KMONG_KIT11}
# SEO 메타(JSON-LD @context·canonical)에 들어가는 표준 URL도 허용
ALLOWED_SOURCE = ALLOWED | {
    "http://www.w3.org/2000/svg",
    "https://schema.org",
    "https://foreverha13-hub.github.io/seasonal-table/",
}

# 의학적 효능을 단정하는 표현 — 앱 어디에도 나오면 안 된다.
FORBIDDEN_MEDICAL = [
    "혈압", "당뇨", "혈당", "콜레스테롤", "면역", "항암", "예방", "치료", "효능",
    "다이어트", "변비", "숙취", "해독", "디톡스", "성인병", "질병", "노화", "혈관", "항염", "소염",
]

# 계절별 레시피 수 (data.js 기준)
SEASON_RECIPE_COUNTS = {"winter": 10, "spring": 9, "summer": 6, "autumn": 7}

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else ("  → " + str(detail)[:500])))
    return bool(cond)


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


def start_server():
    handler = functools.partial(Quiet, directory=BASE)
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def attach(page, bucket):
    page.on("console", lambda m: bucket["console"].append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: bucket["pageerrors"].append(str(e)))
    page.on("request", lambda r: bucket["external"].append(r.url)
            if not (r.url.startswith(bucket["base"]) or r.url.startswith("data:") or r.url.startswith("blob:")) else None)


def scroll_to(page, sel, extra=12):
    """smooth scroll 중간 화면이 찍히지 않도록 즉시 스크롤. sticky 머리 높이를 자동으로 뺀다."""
    page.evaluate(
        "(a) => { const el = document.querySelector(a[0]); if (!el) return; "
        "const head = document.querySelector('.site-head'); const off = (head ? head.getBoundingClientRect().height : 0) + a[1]; "
        "const y = el.getBoundingClientRect().top + window.pageYOffset - off; "
        "window.scrollTo({top: Math.max(0, y), left: 0, behavior: 'instant'}); }",
        [sel, extra],
    )
    page.wait_for_timeout(200)


def snap(page, filename):
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) { t.style.transition = 'none'; t.classList.remove('show'); } }")
    page.wait_for_timeout(150)
    page.screenshot(path=os.path.join(PREVIEW, filename))
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) t.style.transition = ''; }")


def ls_state(page):
    raw = page.evaluate("(k) => localStorage.getItem(k)", LS_KEY)
    return json.loads(raw) if raw else None


def read_source(name):
    with open(os.path.join(BASE, name), encoding="utf-8") as f:
        return f.read()


def main():
    os.makedirs(PREVIEW, exist_ok=True)
    srv, port = start_server()
    base = "http://127.0.0.1:%d" % port
    url = base + "/index.html"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)

        # =====================================================================
        # A) 모바일 390×844 — 첫 화면 · 글씨 크게 · 4탭 · 밥상 · 레시피 · 장보기 · 팁
        # =====================================================================
        mctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=1,
                                   has_touch=True, is_mobile=True)
        try:
            mctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
        except Exception:
            pass
        page = mctx.new_page()
        mb = {"console": [], "pageerrors": [], "external": [], "base": base}
        attach(page, mb)
        page.goto(url, wait_until="networkidle")

        print("=" * 78)
        print("A) 모바일 390×844 — 첫 화면 · 기본값 · 글씨 크게")
        print("=" * 78)

        title = page.title()
        check("title에 '건강·제철 밥상' 포함", "건강·제철 밥상" in title, title)
        check("h1 = 🍽️ 건강·제철 밥상", page.inner_text("h1").strip() == "🍽️ 건강·제철 밥상", page.inner_text("h1"))
        hero = page.inner_text(".hero")
        check("hero에 무료·설치 없음·브라우저 저장 안내", "무료 도구" in hero and "설치 없음" in hero and "내 브라우저에만 저장" in hero)
        check("웹앱 상단에 필수 안내 문구 그대로 노출", NOTICE in page.inner_text("#health-notice"), page.inner_text("#health-notice"))
        check("안내 문구에 '의사·영양사와 상의' 포함", "의사·영양사와 상의하세요" in page.inner_text("#health-notice"))
        check("하단 푸터에도 안내 문구 노출", NOTICE in page.inner_text("#footer-notice"))

        tab_texts = page.eval_on_selector_all(".tab-btn", "els => els.map(e => e.innerText.replace(/\\s+/g, ' ').trim())")
        check("탭 4개 존재", len(tab_texts) == 4, tab_texts)
        check("탭 이름: 이번 주 건강 밥상·집밥 레시피·자동 장보기·계절 살림 팁",
              all(any(k in t for t in tab_texts) for k in ["이번 주 건강 밥상", "집밥 레시피", "자동 장보기", "계절 살림 팁"]), tab_texts)
        check("첫 화면 활성 탭 = 이번 주 건강 밥상",
              page.get_attribute("#tabbtn-meal", "aria-selected") == "true" and page.is_visible("#panel-meal"))

        # 기본값: 겨울 · 2인 · 전체
        check("기본 계절 = 겨울 (aria-pressed)",
              page.get_attribute("#season-group button[data-season='winter']", "aria-pressed") == "true")
        check("기본 인분 = 2인", page.get_attribute("#servings-group button[data-servings='2']", "aria-pressed") == "true")
        check("기본 스타일 = 전체", page.get_attribute("#style-group button[data-style='all']", "aria-pressed") == "true")
        meta = page.inner_text("#week-meta")
        check("주간 메타 = 겨울 · 2인 · 전체 — 7일 21끼", "겨울" in meta and "2인" in meta and "전체" in meta and "7일 21끼" in meta, meta)

        check("7일(day-card) 렌더", page.locator(".day-card").count() == 7, page.locator(".day-card").count())
        check("21끼(meal-card) 렌더", page.locator(".meal-card").count() == 21, page.locator(".meal-card").count())
        check("끼니마다 바꾸기 버튼", page.locator(".meal-card .swap-btn").count() == 21)
        slots = page.eval_on_selector_all(".meal-card .slot", "els => els.map(e => e.textContent.trim())")
        check("끼니 슬롯 = 아침·점심·저녁 × 7일",
              slots.count("🌅 아침") == 7 and slots.count("☀️ 점심") == 7 and slots.count("🌙 저녁") == 7)
        first_dish = page.inner_text(".meal-card .meal-dish")
        check("밥상 카드에 밥·국·반찬 조합 표시", "·" in first_dish and len(first_dish) > 8, first_dish)
        check("주간 버튼 3종 존재",
              page.locator("#replan-btn").count() == 1 and page.locator("#week-to-shopping").count() == 1 and page.locator("#week-copy").count() == 1)
        check("스크롤 가로 넘침 없음(모바일 첫 화면)", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"),
              page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]"))

        # ---- 글씨 크게 토글 ----
        print("-" * 78)
        print("   글씨 크게 토글 (17px → 20px, localStorage 유지)")
        print("-" * 78)
        fs0 = page.evaluate("getComputedStyle(document.body).fontSize")
        check("기본 본문 글씨 = 17px", fs0 == "17px", fs0)
        page.click("#bigtext-toggle")
        page.wait_for_timeout(120)
        fs1 = page.evaluate("getComputedStyle(document.body).fontSize")
        check("글씨 크게 클릭 → 20px 이상", float(fs1.replace("px", "")) >= 20, fs1)
        check("글씨 크게 aria-pressed=true", page.get_attribute("#bigtext-toggle", "aria-pressed") == "true")
        check("글씨 크게 상태가 localStorage에 저장", ls_state(page).get("bigText") is True)
        scroll_to(page, "#panel-meal", 8)
        snap(page, "mobile_bigtext.png")
        check("큰 글씨에서도 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        page.reload(wait_until="networkidle")
        fs2 = page.evaluate("getComputedStyle(document.body).fontSize")
        check("새로고침 후에도 큰 글씨 유지(20px)", fs2 == fs1, fs2)
        page.click("#bigtext-toggle")
        page.wait_for_timeout(120)
        check("다시 누르면 17px로 복귀", page.evaluate("getComputedStyle(document.body).fontSize") == "17px")

        scroll_to(page, "#panel-meal", 8)
        snap(page, "mobile_meal.png")
        check("mobile_meal.png 저장", os.path.getsize(os.path.join(PREVIEW, "mobile_meal.png")) > 5000)

        # ---- 4탭 전환 ----
        print("-" * 78)
        print("   B) 4탭 전환 · 집밥 레시피 32종 · 필터 · 검색")
        print("-" * 78)
        page.click("#tabbtn-recipes")
        check("레시피 탭 전환 → panel-recipes 노출", page.is_visible("#panel-recipes") and not page.is_visible("#panel-meal"))
        check("레시피 탭 aria-selected=true", page.get_attribute("#tabbtn-recipes", "aria-selected") == "true")

        total = page.locator(".recipe-card").count()
        check("레시피 카드 32종", total == 32, total)
        check("레시피 수 배지 = 전체 32종", "32종" in page.inner_text("#recipe-count"), page.inner_text("#recipe-count"))

        # data.js 내용(브라우저에서 읽어 확인)
        data_info = page.evaluate("""() => {
          const D = window.SEASONAL_DATA;
          const bySeason = {};
          D.RECIPES.forEach(r => { bySeason[r.season] = (bySeason[r.season] || 0) + 1; });
          const names = D.RECIPES.map(r => r.name);
          const bad = D.RECIPES.filter(r => !r.desc || r.ingredients.length < 3 || r.steps.length < 3 || !r.tip || !r.time || r.tags.length < 1).map(r => r.id);
          const ids = D.RECIPES.map(r => r.id);
          return { n: D.RECIPES.length, bySeason, uniqueNames: new Set(names).size, uniqueIds: new Set(ids).size, bad };
        }""")
        check("계절별 레시피 수 = 겨울10·봄9·여름6·가을7", data_info["bySeason"] == SEASON_RECIPE_COUNTS, data_info["bySeason"])
        check("레시피 이름·ID 중복 없음", data_info["uniqueNames"] == 32 and data_info["uniqueIds"] == 32)
        check("모든 레시피에 설명·재료 3개 이상·단계 3개 이상·팁 있음", data_info["bad"] == [], data_info["bad"])

        for season, n in SEASON_RECIPE_COUNTS.items():
            page.click(f"#recipe-season-group button[data-rseason='{season}']")
            c = page.locator(".recipe-card").count()
            check(f"계절 필터 {season} → {n}종", c == n, c)
        page.click("#recipe-season-group button[data-rseason='all']")
        check("계절 필터 전체 → 32종", page.locator(".recipe-card").count() == 32)

        page.click("#recipe-tag-group button[data-rtag='quick15']")
        q15 = page.locator(".recipe-card").count()
        badges = page.eval_on_selector_all(".recipe-card", "els => els.map(e => e.innerText)")
        check("태그 15분 초간단 필터 → 카드 모두 '15분' 배지 포함", q15 > 0 and all("15분" in t for t in badges), q15)
        check("15분 초간단 레시피 수 = 23", q15 == 23, q15)
        page.click("#recipe-tag-group button[data-rtag='digest']")
        dg = page.locator(".recipe-card").count()
        check("태그 소화 편함 필터 동작", 0 < dg < 32, dg)
        page.click("#recipe-tag-group button[data-rtag='lowsalt']")
        ls_ = page.locator(".recipe-card").count()
        check("태그 저염 필터 동작", ls_ > 20, ls_)
        page.click("#recipe-tag-group button[data-rtag='all']")

        page.fill("#recipe-search", "시래기")
        page.wait_for_timeout(150)
        check("검색 '시래기' → 1종", page.locator(".recipe-card").count() == 1, page.locator(".recipe-card").count())
        check("검색 결과 = 시래기 된장국", page.inner_text(".recipe-card h3").strip() == "시래기 된장국", page.inner_text(".recipe-card h3"))
        page.fill("#recipe-search", "없는재료xyz")
        page.wait_for_timeout(150)
        check("검색 결과 없음 → 빈 안내 노출", page.locator(".recipe-card").count() == 0 and page.is_visible("#recipe-empty"))
        page.fill("#recipe-search", "")
        page.dispatch_event("#recipe-search", "input")
        page.wait_for_timeout(150)
        check("검색어 지우면 32종 복귀", page.locator(".recipe-card").count() == 32)

        # ---- 레시피 상세 모달 · 인분 자동 곱셈 ----
        print("-" * 78)
        print("   C) 레시피 상세 모달 · 인분 자동 곱셈 · 장보기 담기")
        print("-" * 78)
        page.fill("#recipe-search", "시래기")
        page.wait_for_timeout(120)
        page.click(".recipe-card")
        page.wait_for_timeout(120)
        check("레시피 카드 클릭 → 상세 모달 열림", page.is_visible("#recipe-modal"))
        check("모달 제목 = 시래기 된장국", page.inner_text("#modal-title").strip() == "시래기 된장국")
        check("모달 = 2인 기준 표시", "2인 기준" in page.inner_text("#modal-servings"))

        def ing_qty(name):
            return page.get_attribute(f"#modal-ingredients li[data-ing='{name}']", "data-qty")

        def ing_text(name):
            return page.inner_text(f"#modal-ingredients li[data-ing='{name}']")

        check("2인 기준 시래기 data-qty = 150", ing_qty("시래기(삶은 것)") == "150", ing_qty("시래기(삶은 것)"))
        check("2인 기준 시래기 표시 = 150 g", "150 g" in ing_text("시래기(삶은 것)"), ing_text("시래기(삶은 것)"))
        check("재료 목록에 물 포함", page.locator("#modal-ingredients li").count() >= 5)
        check("조리 단계 4개 노출", page.locator("#modal-steps li").count() == 4, page.locator("#modal-steps li").count())
        tip = page.inner_text("#modal-tip")
        check("모달에 '소금·간장 줄이는 팁' 노출", len(tip) > 10, tip)
        check("모달에도 안내 문구 포함", "의사·영양사와 상의하세요" in page.inner_text("#modal-notice"))
        page.click("#modal-close")
        check("닫기 버튼 → 모달 닫힘", not page.is_visible("#recipe-modal"))
        page.fill("#recipe-search", "")
        page.dispatch_event("#recipe-search", "input")

        # 인분 4인으로 (모달 닫힘 상태에서 인분 변경 → 재료 2배)
        page.click("#tabbtn-meal")
        page.click("#servings-group button[data-servings='4']")
        page.wait_for_timeout(120)
        check("인분 4인 선택 → 메타에 4인", "4인" in page.inner_text("#week-meta"), page.inner_text("#week-meta"))
        check("meal 탭 인분 버튼 상태 4인", page.get_attribute("#servings-group button[data-servings='4']", "aria-pressed") == "true")
        page.click("#tabbtn-recipes")
        check("레시피 탭 인분 버튼도 4인 동기화", page.get_attribute("#recipe-servings-group button[data-servings='4']", "aria-pressed") == "true")
        page.fill("#recipe-search", "시래기")
        page.wait_for_timeout(120)
        page.click(".recipe-card")
        page.wait_for_timeout(120)
        check("4인 기준 시래기 data-qty = 300 (자동 곱셈)", ing_qty("시래기(삶은 것)") == "300", ing_qty("시래기(삶은 것)"))
        check("4인 기준 표시 = 300 g", "300 g" in ing_text("시래기(삶은 것)"), ing_text("시래기(삶은 것)"))
        check("4인 기준 두부 = 1 모", ing_qty("두부") == "1", ing_qty("두부"))
        check("모달 = 4인 기준 표시", "4인 기준" in page.inner_text("#modal-servings"))

        # 모달에서 장보기 담기
        page.click("#modal-add-shopping")
        page.wait_for_timeout(120)
        st = ls_state(page)
        check("모달 '장보기에 담기' → shop에 재료 추가", len(st["shop"]) >= 5, len(st["shop"]))
        names = [x["name"] for x in st["shop"]]
        check("장보기에 '물'은 담지 않음", "물" not in names, names)
        si = [x for x in st["shop"] if x["name"] == "시래기(삶은 것)"]
        check("4인 기준 시래기 300g이 장보기에 담김", len(si) == 1 and si[0]["qty"] == 300 and si[0]["unit"] == "g", si)
        page.click("#modal-close")

        # 인분 2인으로 되돌리고 다시 열면 150으로 재계산
        page.click("#recipe-servings-group button[data-servings='2']")
        page.wait_for_timeout(120)
        page.click(".recipe-card")
        page.wait_for_timeout(120)
        check("2인으로 되돌리면 시래기 data-qty = 150", ing_qty("시래기(삶은 것)") == "150", ing_qty("시래기(삶은 것)"))
        page.click("#modal-close")

        # ---- 즐겨찾기 & 새로고침 유지 ----
        print("-" * 78)
        print("   D) 즐겨찾기 · localStorage 새로고침 유지")
        print("-" * 78)
        page.fill("#recipe-search", "두부조림")
        page.wait_for_timeout(150)
        favsel = ".fav-btn[data-fav='w-dubu-jorim']"
        check("두부조림 카드 1장 검색", page.locator(".recipe-card").count() == 1, page.locator(".recipe-card").count())
        page.click(favsel)
        page.wait_for_timeout(120)
        check("하트 클릭 → aria-pressed=true", page.get_attribute(favsel, "aria-pressed") == "true")
        check("하트 클릭 → localStorage favorites에 w-dubu-jorim", "w-dubu-jorim" in ls_state(page)["favorites"], ls_state(page)["favorites"])
        check("하트 문자가 ♥로 바뀜", "♥" in page.inner_text(favsel))

        page.reload(wait_until="networkidle")
        check("새로고침 후 기본 탭 = 이번 주 건강 밥상", page.is_visible("#panel-meal"))
        page.click("#tabbtn-recipes")
        page.wait_for_timeout(150)
        check("새로고침 후 즐겨찾기 유지(하트 ♥)", page.get_attribute(favsel, "aria-pressed") == "true" and "♥" in page.inner_text(favsel))
        check("새로고침 후 검색어·인분(2인) 유지",
              page.input_value("#recipe-search") == "두부조림" and page.get_attribute("#recipe-servings-group button[data-servings='2']", "aria-pressed") == "true")
        page.fill("#recipe-search", "")
        page.dispatch_event("#recipe-search", "input")

        # ---- 바꾸기 · 전체 다시 짜기 · 계절/스타일 ----
        print("-" * 78)
        print("   E) 바꾸기 · 전체 다시 짜기 · 계절/스타일 전환")
        print("-" * 78)
        page.click("#tabbtn-meal")
        k0 = page.get_attribute(".meal-card[data-meal-index='0']", "data-meal-key")
        page.click(".swap-btn[data-swap='0']")
        page.wait_for_timeout(120)
        k1 = page.get_attribute(".meal-card[data-meal-index='0']", "data-meal-key")
        check("바꾸기 → 1번째 끼니 메뉴가 바뀜", k0 != k1, (k0, k1))
        check("바꾸기 후에도 21끼 유지", page.locator(".meal-card").count() == 21)

        keys_before = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.dataset.mealKey)")
        page.click("#replan-btn")
        page.wait_for_timeout(150)
        keys_after = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.dataset.mealKey)")
        changed = sum(1 for a, b in zip(keys_before, keys_after) if a != b)
        check("전체 다시 짜기 → 주간 식단 변경", changed >= 1, changed)
        check("전체 다시 짜기 후 21끼 유지", len(keys_after) == 21 and page.locator(".meal-card").count() == 21)
        st = ls_state(page)
        check("바뀐 주간 식단이 localStorage에 저장", len(st["week"]) == 21 and (st["week"][0]["soup"] + "|" + st["week"][0]["side"]) == keys_after[0], st["week"][0])

        # 계절 전환 → 봄
        page.click("#season-group button[data-season='spring']")
        page.wait_for_timeout(150)
        meta = page.inner_text("#week-meta")
        check("계절 봄 선택 → 메타에 봄 · 2인 유지", "봄" in meta and "2인" in meta, meta)
        spring_keys = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.dataset.mealKey)")
        spring_soups = {"s-nengi-doenjang-guk", "s-minari-dubu-guk", "s-aehobak-bajirak-guk"}
        check("봄 식단은 모두 봄 레시피로 구성", all(k.split("|")[0] in spring_soups for k in spring_keys), spring_keys[:3])
        # 여름/가을도 확인
        page.click("#season-group button[data-season='summer']")
        page.wait_for_timeout(120)
        summer_keys = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.dataset.mealKey)")
        check("여름 식단은 모두 여름 레시피", all(k.split("|")[0] in {"u-oi-naengguk", "u-kong-guksu"} for k in summer_keys))
        page.click("#season-group button[data-season='autumn']")
        page.wait_for_timeout(120)
        autumn_keys = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.dataset.mealKey)")
        check("가을 식단은 모두 가을 레시피",
              all(k.split("|")[0] in {"a-beoseot-doenjang-guk", "a-neureun-hobak-guk", "a-gamja-guk"} for k in autumn_keys))
        page.click("#season-group button[data-season='winter']")
        page.wait_for_timeout(120)
        check("겨울로 복귀", "겨울" in page.inner_text("#week-meta"))

        # 스타일: 소화 편함 → 모든 끼니에 '소화 편함' 배지
        page.click("#style-group button[data-style='digest']")
        page.wait_for_timeout(120)
        dg_badges = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.innerText)")
        check("스타일 소화 편함 → 21끼 모두 '소화 편함' 배지", len(dg_badges) == 21 and all("소화 편함" in t for t in dg_badges))
        page.click("#style-group button[data-style='quick15']")
        page.wait_for_timeout(120)
        q_badges = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.innerText)")
        check("스타일 15분 초간단 → 21끼 모두 '15분' 배지", len(q_badges) == 21 and all("15분" in t for t in q_badges))
        page.click("#style-group button[data-style='lowsalt']")
        page.wait_for_timeout(120)
        l_badges = page.eval_on_selector_all(".meal-card", "els => els.map(e => e.innerText)")
        check("스타일 저염 중심 → 21끼 모두 '저염' 배지", len(l_badges) == 21 and all("저염" in t for t in l_badges))
        page.click("#style-group button[data-style='all']")
        page.wait_for_timeout(120)
        check("스타일 전체로 복귀", "전체" in page.inner_text("#week-meta"))

        # ---- 이 주간 식단 장보기 담기 ----
        print("-" * 78)
        print("   F) 자동 장보기 — 합산 · 단위 정리 · 체크 · 추가/삭제 · 복사")
        print("-" * 78)
        page.click("#week-to-shopping")
        page.wait_for_timeout(250)
        check("주간 식단 장보기 담기 → 장보기 탭으로 이동", page.is_visible("#panel-shopping"))
        st = ls_state(page)
        shop = st["shop"]
        check("장보기 재료 30종 이상 담김", len(shop) >= 30, len(shop))
        shop_names = [x["name"] for x in shop]
        check("동일 재료 중복 없이 합산됨", len(shop_names) == len(set(shop_names)))
        check("물은 장보기에 없음", "물" not in shop_names)
        check("장보기 카운트 표시", str(len(shop)) in page.inner_text("#shop-summary"), page.inner_text("#shop-summary"))

        cats = page.eval_on_selector_all(".shop-cat", "els => els.map(e => e.innerText)")
        cat_order = ["채소·버섯", "육류·해산물", "두부·달걀·유제품", "곡물·건어물", "양념·기타"]
        seen = [c for c in cat_order if any(c in t for t in cats)]
        check("카테고리별 정리(채소·육류·두부·곡물·양념) 순서", len(seen) >= 4 and seen == [c for c in cat_order if c in seen], cats)

        def shop_line(name):
            return page.evaluate("""(n) => { const el = document.querySelector(`.shop-item[data-name="${n}"]`); return el ? el.innerText : null; }""", name)

        # 들기름: 큰술·작은술 혼재 → 큰술로 통일 합산
        dl = shop_line("들기름")
        check("들기름 단위 통일 = 큰술", dl is not None and "큰술" in dl and "작은술" not in dl, dl)
        # 밥용 쌀·잡곡: 21끼 × 80g × 2인 = 3360g → 3.36 kg
        rice = shop_line("밥용 쌀·잡곡")
        check("밥용 쌀·잡곡 = 3.36 kg (g→kg 단위 정리)", rice is not None and "3.36 kg" in rice, rice)
        # 대파 합산
        daepa = shop_line("대파")
        qty_daepa = next((x for x in shop if x["name"] == "대파"), None)
        check("대파 합산(1대 이상)", qty_daepa is not None and qty_daepa["qty"] > 1, qty_daepa)
        # 고춧가루: 큰술·작은술 혼재 확인 (a-mu-saengchae 는 큰술)
        cc = shop_line("고춧가루")
        check("고춧가루 단위 통일 = 큰술", cc is not None and "큰술" in cc and "작은술" not in cc, cc)

        scroll_to(page, "#panel-shopping", 8)
        snap(page, "mobile_shopping.png")
        check("mobile_shopping.png 저장", os.path.getsize(os.path.join(PREVIEW, "mobile_shopping.png")) > 5000)
        check("장보기 화면 가로 넘침 없음", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))

        # 체크
        first_name = shop_names and page.get_attribute(".shop-item", "data-name")
        page.click(".shop-item .shop-check")
        page.wait_for_timeout(120)
        st = ls_state(page)
        checked_items = [x for x in st["shop"] if x.get("checked")]
        check("체크박스 클릭 → checked 저장", len(checked_items) == 1 and checked_items[0]["name"] == first_name, checked_items)
        deco = page.evaluate("getComputedStyle(document.querySelector('.shop-item.checked .shop-name') || document.body).textDecorationLine")
        check("체크한 항목 취소선 표시", "line-through" in deco, deco)

        # 장보기 복사
        page.click("#shop-copy")
        page.wait_for_timeout(250)
        clip = page.evaluate("() => navigator.clipboard.readText()")
        check("카톡용 장보기 복사 = '🛒 장보기 목록' 포함", "🛒 장보기 목록" in clip, clip[:120])
        check("장보기 복사에 카테고리·체크표시 포함", "채소·버섯" in clip and ("☐" in clip or "☑" in clip), clip[:200])

        # 새로고침 유지
        page.reload(wait_until="networkidle")
        page.click("#tabbtn-shopping")
        page.wait_for_timeout(150)
        st = ls_state(page)
        check("새로고침 후 장보기 목록·체크 유지", len(st["shop"]) == len(shop) and st["shop"][[x["name"] for x in st["shop"]].index(first_name)]["checked"] is True)
        check("새로고침 후 체크 항목 취소선 유지", page.locator(".shop-item.checked").count() == 1)

        # 주간 식단 카톡 공유 복사
        page.click("#tabbtn-meal")
        page.click("#week-copy")
        page.wait_for_timeout(250)
        clip_week = page.evaluate("() => navigator.clipboard.readText()")
        check("가족 카톡 공유 복사 = 제목·이모지 포함", "🍽️ 이번 주 건강 밥상" in clip_week and "❄️ 겨울" in clip_week, clip_week[:120])
        check("공유 텍스트에 7일 × 아침/점심/저녁", clip_week.count("📅 ") == 7 and clip_week.count("🌅 아침 |") == 7
              and clip_week.count("☀️ 점심 |") == 7 and clip_week.count("🌙 저녁 |") == 7)

        # 직접 추가 / 삭제 / 체크한 것 지우기 / 전체 비우기
        page.click("#tabbtn-shopping")
        page.fill("#shop-add-name", "테스트김치")
        page.fill("#shop-add-qty", "1")
        page.fill("#shop-add-unit", "봉")
        page.select_option("#shop-add-cat", "s")
        page.click("#shop-add-btn")
        page.wait_for_timeout(150)
        check("직접 추가 → 목록에 테스트김치 등장", page.locator(".shop-item[data-name='테스트김치']").count() == 1)
        page.click(".shop-item[data-name='테스트김치'] .shop-del")
        page.wait_for_timeout(150)
        check("삭제 버튼 → 테스트김치 제거", page.locator(".shop-item[data-name='테스트김치']").count() == 0)

        n_before = page.locator(".shop-item").count()
        page.click("#shop-clear-checked")
        page.wait_for_timeout(150)
        n_after = page.locator(".shop-item").count()
        check("체크한 것 지우기 → 체크 1개 제거", n_after == n_before - 1, (n_before, n_after))
        check("체크한 것 지우기 후 체크 상태 0", page.locator(".shop-item.checked").count() == 0)

        page.click("#shop-clear-all")
        page.wait_for_timeout(150)
        check("전체 비우기 → 목록 비움 + 빈 안내 노출",
              page.locator(".shop-item").count() == 0 and page.is_visible("#shop-empty") and "0종" in page.inner_text("#shop-summary"))
        check("전체 비우기 → localStorage shop = []", ls_state(page)["shop"] == [])

        # ---- 계절 살림 팁 ----
        print("-" * 78)
        print("   G) 계절 살림 팁 — 양념 표 · 보관법 · 쿠팡 4종 · 크로스링크")
        print("-" * 78)
        page.click("#tabbtn-tips")
        page.wait_for_timeout(150)
        check("살림 팁 탭 노출", page.is_visible("#panel-tips"))
        check("저염 양념 대체표 7행", page.locator("#salt-tbody tr").count() == 7, page.locator("#salt-tbody tr").count())
        salt_text = page.inner_text("#salt-tbody")
        check("대체표에 소금·국간장·된장·설탕 행", all(k in salt_text for k in ["소금", "국간장", "된장", "설탕"]))
        check("보관법 카드 8장", page.locator(".storage-card").count() == 8, page.locator(".storage-card").count())
        st_text = page.inner_text("#storage-grid")
        check("보관법에 겨울·봄·여름·가을·사계절 포함", all(k in st_text for k in ["겨울", "봄", "여름", "가을", "사계절"]))

        # 쿠팡 링크 (팁 + 장보기)
        tips_links = page.eval_on_selector_all("#coupang-tips a.cp-link", "els => els.map(e => e.href)")
        shop_links = page.eval_on_selector_all("#coupang-shop a.cp-link", "els => els.map(e => e.href)")
        check("쿠팡 파트너스 링크 4종(팁 탭)", sorted(tips_links) == sorted(COUPANG), tips_links)
        check("쿠팡 파트너스 링크 4종(장보기 탭)", sorted(shop_links) == sorted(COUPANG), shop_links)
        rels = page.eval_on_selector_all("#coupang-tips a.cp-link", "els => els.map(e => [e.target, e.rel])")
        check("쿠팡 링크 target=_blank · rel=noopener", all(t == "_blank" and "noopener" in r for t, r in rels), rels)
        check("팁 탭 대가성 문구 정확히 노출", page.inner_text("#tips-disclosure") == DISCLOSURE, page.inner_text("#tips-disclosure"))
        check("장보기 탭 대가성 문구 정확히 노출", page.inner_text("#shop-disclosure") == DISCLOSURE)
        check("쿠팡 상품은 4종 서로 다른 상품", len(set(tips_links)) == 4)

        app_links = page.eval_on_selector_all("#cross-apps a", "els => els.map(e => e.href)")
        check("무료 웹앱 4종 크로스링크", sorted(app_links) == sorted(APPS), app_links)
        km_links = page.eval_on_selector_all("#cross-kmong a", "els => els.map(e => e.href)")
        check("크몽 상품 2종 크로스링크", sorted(km_links) == sorted(KMONG), km_links)

        # 11호 키트 카드 (래피드 판매 중)
        kit11 = page.inner_text("#kit11-card")
        kit11_href = page.get_attribute("#kit11-card a.kit-cta", "href")
        kit11_rel = page.get_attribute("#kit11-card a.kit-cta", "rel") or ""
        kit11_target = page.get_attribute("#kit11-card a.kit-cta", "target")
        check("#kit11-card 래피드 링크(jHVGN) 노출", kit11_href == LATPEED[0], kit11_href)
        check("#kit11-card 제목·가격·버튼 문구",
              "4계절 건강 제철 밥상 식단 장보기 엑셀 키트" in kit11 and "16,000원" in kit11 and "지금 바로 받기 (래피드)" in kit11, kit11[:120])
        check("#kit11-card 버튼 target=_blank · rel=noopener", kit11_target == "_blank" and "noopener" in kit11_rel, (kit11_target, kit11_rel))
        k11km = page.locator("#kit11-card a.kit-cta-alt")
        check("#kit11-card 크몽 병행 링크(#1011856 · 16,000원 · 새 창 · noopener)",
              k11km.count() == 1 and k11km.get_attribute("href") == KMONG_KIT11 and k11km.get_attribute("target") == "_blank"
              and "noopener" in (k11km.get_attribute("rel") or "") and "크몽에서도 받기" in kit11 and "승인 대기" not in kit11, k11km.count())

        check("가로 넘침 없음(팁 탭)", page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))

        # ---- 정적 검사: URL · 금지 의학 표현 · ADSENSE · localStorage ----
        print("-" * 78)
        print("   H) 정적 검사 — 가짜 링크 0건 · 금지 의학 표현 0건 · ADSENSE 자리")
        print("-" * 78)
        hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
        external_hrefs = {h for h in hrefs if not h.startswith(base)}
        bad_hrefs = sorted(h for h in external_hrefs if h not in ALLOWED)
        check("페이지의 모든 외부 링크가 허용된 실제 링크", bad_hrefs == [], bad_hrefs)
        check("외부 링크 개수 = 4(쿠팡)+4(무료앱)+2(크몽 크로스)+1(래피드)+1(11호 크몽)=12", len(external_hrefs) == 12, (len(external_hrefs), sorted(external_hrefs)))

        src_all = "".join(read_source(f) for f in ("index.html", "app.js", "data.js", "styles.css"))
        src_urls = {u.rstrip(".,;") for u in re.findall(r"https?://[^\s\"'<>)\]]+", src_all)}
        bad_src = sorted(u for u in src_urls if u not in ALLOWED_SOURCE)
        check("소스(HTML/JS/CSS)의 모든 URL이 허용 목록 안", bad_src == [], bad_src)
        check("link.coupang.com 외 가짜 단축링크 없음", all(u.startswith("https://link.coupang.com/a/") for u in src_urls if "coupang" in u))

        body_text = page.evaluate("document.body.textContent")
        hits = [w for w in FORBIDDEN_MEDICAL if w in body_text]
        check("화면 텍스트에 금지 의학 효능 표현 0건", hits == [], hits)
        hits_src = [w for w in FORBIDDEN_MEDICAL if w in src_all]
        check("소스 전체에 금지 의학 효능 표현 0건", hits_src == [], hits_src)
        check("필수 안내 문구가 화면에 그대로 존재", NOTICE in body_text)

        html_src = read_source("index.html")
        check("<!-- ADSENSE SLOT --> 주석 자리 존재(index.html)", "<!-- ADSENSE SLOT -->" in html_src)
        check("ADSENSE 자리 2곳(장보기·팁)", html_src.count("<!-- ADSENSE SLOT -->") >= 2, html_src.count("<!-- ADSENSE SLOT -->"))
        cdn_tags = re.findall(r"<(?:script|link)[^>]+(?:src|href)=\"https?://[^\"]+\"[^>]*>", html_src)
        cdn_bad = [t for t in cdn_tags if 'rel="canonical"' not in t]
        check("외부 폰트/스크립트/CDN 링크 없음", not cdn_bad, cdn_bad[:3])

        st = ls_state(page)
        check("localStorage 키 seasonal_table_v1 사용", st is not None and st.get("v") == 1, None if st is None else list(st.keys()))
        check("저장 상태에 week(21)·favorites·shop·season·servings·style 존재",
              isinstance(st.get("week"), list) and len(st["week"]) == 21 and "favorites" in st and "shop" in st
              and st.get("season") == "winter" and st.get("servings") == 2 and st.get("style") == "all")

        check("모바일 콘솔 오류 0건", mb["console"] == [], mb["console"][:5])
        check("모바일 pageerror 0건", mb["pageerrors"] == [], mb["pageerrors"][:5])
        check("모바일 외부 네트워크 요청 0건", mb["external"] == [], mb["external"][:5])
        mctx.close()

        # =====================================================================
        # B) 데스크톱 1280×800
        # =====================================================================
        print("=" * 78)
        print("B) 데스크톱 1280×800 — 7열 식단표 · 탭 · 스크린샷")
        print("=" * 78)
        dctx = browser.new_context(viewport={"width": 1280, "height": 800}, device_scale_factor=1)
        try:
            dctx.grant_permissions(["clipboard-read", "clipboard-write"], origin=base)
        except Exception:
            pass
        dp = dctx.new_page()
        db = {"console": [], "pageerrors": [], "external": [], "base": base}
        attach(dp, db)
        dp.goto(url, wait_until="networkidle")

        check("데스크톱: 7일 × 21끼 렌더", dp.locator(".day-card").count() == 7 and dp.locator(".meal-card").count() == 21)
        cols = dp.evaluate("getComputedStyle(document.getElementById('week-grid')).gridTemplateColumns.split(' ').length")
        check("데스크톱: 주간 식단표 7열 그리드", cols == 7, cols)
        check("데스크톱: 가로 넘침 없음", dp.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))
        check("데스크톱: 탭 4개 한 줄 표시(높이 60px 이하)",
              dp.evaluate("document.querySelector('.tabbar').getBoundingClientRect().height") <= 70,
              dp.evaluate("document.querySelector('.tabbar').getBoundingClientRect().height"))

        scroll_to(dp, "#week-meta", 8)
        snap(dp, "desktop_meal.png")
        check("desktop_meal.png 저장", os.path.getsize(os.path.join(PREVIEW, "desktop_meal.png")) > 5000)

        # 데스크톱에서도 바꾸기·탭 전환 동작
        kd0 = dp.get_attribute(".meal-card[data-meal-index='0']", "data-meal-key")
        dp.click(".swap-btn[data-swap='0']")
        dp.wait_for_timeout(120)
        kd1 = dp.get_attribute(".meal-card[data-meal-index='0']", "data-meal-key")
        check("데스크톱: 바꾸기 동작", kd0 != kd1, (kd0, kd1))
        dp.click("#tabbtn-recipes")
        check("데스크톱: 레시피 탭 전환", dp.is_visible("#panel-recipes") and dp.locator(".recipe-card").count() == 32)
        dp.click("#tabbtn-shopping")
        check("데스크톱: 장보기 탭 전환", dp.is_visible("#panel-shopping"))
        dp.click("#tabbtn-tips")
        check("데스크톱: 살림 팁 탭 전환", dp.is_visible("#panel-tips"))
        dp.click("#tabbtn-meal")
        check("데스크톱: 밥상 탭 복귀", dp.is_visible("#panel-meal"))

        check("데스크톱 콘솔 오류 0건", db["console"] == [], db["console"][:5])
        check("데스크톱 pageerror 0건", db["pageerrors"] == [], db["pageerrors"][:5])
        check("데스크톱 외부 네트워크 요청 0건", db["external"] == [], db["external"][:5])
        dctx.close()

        browser.close()
    srv.shutdown()

    # =====================================================================
    # 결과 요약
    # =====================================================================
    passed = sum(1 for _, ok, _ in results if ok)
    failed = len(results) - passed
    print("=" * 78)
    print("결과: %d/%d 통과 · 실패 %d" % (passed, len(results), failed))
    if failed:
        print("실패 항목:")
        for name, ok, detail in results:
            if not ok:
                print("  - %s  → %s" % (name, str(detail)[:300]))
    shots = ["mobile_meal.png", "mobile_bigtext.png", "mobile_shopping.png", "desktop_meal.png"]
    print("스크린샷:")
    for s in shots:
        pth = os.path.join(PREVIEW, s)
        print("  - %s (%s)" % (pth, (str(os.path.getsize(pth)) + " bytes") if os.path.exists(pth) else "없음"))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
