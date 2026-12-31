# 🍽️ 건강·제철 밥상 — 7일 제철 집밥 식단표 · 레시피 32종 · 자동 장보기

40~60대 중년 여성을 위한 **무료 정적 웹앱**(GitHub Pages 배포용)입니다.
외부 API·CDN·폰트·광고 스크립트·유료 요소 **0원**, 바닐라 HTML/CSS/JS만으로 동작하고,
모든 기록은 브라우저 `localStorage` 키 **`seasonal_table_v1`** 에만 저장됩니다.

- 저장소(권장): **`seasonal-table`** (Public) → GitHub Pages `main` / `/ (root)` 로 바로 배포
- 기준일: 2026-12-25 · 쿠팡 파트너스 ID: `AF6274004`

---

## 1. 화면 구성 (4탭)

| 탭 | 내용 |
|---|---|
| 📅 **이번 주 건강 밥상** | 계절(❄️ 겨울·🌱 봄·☀️ 여름·🍂 가을, 기본 겨울) · 인분(1~4인, 기본 2인) · 스타일(전체·저염 중심·소화 편함·15분 초간단). 월~일 7일 × 아침·점심·저녁 21끼 카드(밥·국·반찬 조합). 끼니별 **🔄 바꾸기**, **🔀 전체 다시 짜기**, **🛒 이 주간 식단 장보기 담기**, **📋 가족 카톡 공유 복사** |
| 🍳 **집밥 레시피** | 계절별 집밥 레시피 **32종**(겨울 10 · 봄 9 · 여름 6 · 가을 7). 검색(이름·설명·재료) · 계절 필터 · 태그 필터(저염/소화 편함/15분) · 즐겨찾기 하트. 카드 클릭 → 상세 모달: **인분에 맞춰 자동 곱셈되는 재료**, 쉬운 단계별 조리법, 소금·간장 줄이는 팁, **🛒 장보기에 담기** |
| 🛒 **자동 장보기** | 식단·레시피에서 담은 재료를 **같은 재료 합산 + 단위 정리**(g→kg, ml→L, 작은술→큰술). 채소·버섯 / 육류·해산물 / 두부·달걀·유제품 / 곡물·건어물 / 양념·기타 5분류 정렬. 체크(취소선) · 직접 추가/삭제 · 체크한 것 지우기 · 전체 비우기 · **📋 카톡용 장보기 복사**. 하단에 쿠팡 파트너스 주방템 4종 + 대가성 문구 |
| 💡 **계절 살림 팁** | 저염 양념 황금비율 대체표(7행) · 제철 식재료 손질·보관법(8장) · 쿠팡 파트너스 주방템 4종 + 대가성 문구 · 추후 AdSense 자리(`<!-- ADSENSE SLOT -->`) · 무료 웹앱 4종 + 크몽 상품 2종 크로스링크 |
| 🧾 **11호 키트 카드** (탭 아래 공통) | `#kit11-card` — 4계절 건강 제철 밥상 식단 장보기 엑셀 키트 · 16,000원 · 「지금 바로 받기 (래피드)」 → https://www.latpeed.com/products/jHVGN + 크몽 `#1011856` 병행 버튼(16,000원 · 2026-12-31 승인) |

공통 기능

- 상단 **🔎 글씨 크게** 토글: 기본 17px → **20px** (모든 글씨·버튼·카드가 rem 비례 확대, `localStorage` 유지)
- 탭 바는 스크롤해도 상단 고정. 버튼·입력칸 터치 영역 44px 이상.
- 모바일(390px) 1열 → 태블릿 2열 → 데스크톱(1100px+) 7일이 한 줄로 보이는 주간 식단표.
- 키보드: 탭 버튼에서 ←/→ 로 탭 이동, 레시피 카드 Enter/Space, Esc로 모달 닫기.

### 안내 문구 (필수 · 앱 상단·모달·푸터에 표시)

> 일반적인 건강한 집밥·저염·소화 편한 제철 식단 참고 정보이며, 질환·특이체질·복용약이 있는 경우 담당 의사·영양사와 상의하세요.

질환·증상별 효능이나 의학적 효과를 단정하는 표현은 앱 어디에도 넣지 않았고, E2E 검사가 이를 자동 점검합니다.

---

## 2. 파일 구조

```
seasonal-table-webapp/
├── index.html          # 4탭 화면 뼈대 · 레시피 모달 · 푸터
├── styles.css          # 크림(#FBF6EE)·올리브(#5E7A3A)·테라코타(#C4653F) 테마, rem 기반 · .big-text
├── data.js             # 레시피 32종 · 계절 풀 · 팁 · 쿠팡 상품 4종 · 크로스링크
├── app.js              # 식단 생성/바꾸기, 장보기 합산, 필터, 모달, 복사, localStorage
├── tests/e2e.py        # Playwright Chromium E2E (162개 체크 · 스크린샷 4장 생성)
├── preview/            # mobile_meal.png · mobile_bigtext.png · mobile_shopping.png · desktop_meal.png
├── .nojekyll           # GitHub Pages Jekyll 처리 건너뛰기
└── README.md
```

`localStorage` 저장 형태(`seasonal_table_v1`) — JSON:

```json
{
  "v": 1,
  "season": "winter",          // winter | spring | summer | autumn
  "servings": 2,               // 1 | 2 | 3 | 4
  "style": "all",              // all | lowsalt | digest | quick15
  "bigText": false,
  "week": [ { "soup": "w-siraegi-doenjang", "side": "w-dubu-jorim", "grain": "현미밥" } /* ×21 */ ],
  "favorites": ["w-dubu-jorim"],
  "shop": [ { "name": "시래기(삶은 것)", "qty": 300, "unit": "g", "cat": "v", "checked": false } ],
  "filter": { "season": "all", "tag": "all", "q": "" }
}
```

- `cat`: `v` 채소·버섯 / `m` 육류·해산물 / `t` 두부·달걀·유제품 / `g` 곡물·건어물 / `s` 양념·기타
- 재료량은 모두 **2인 기준**으로 데이터에 적고, 화면에서 `인분 ÷ 2` 를 곱합니다.
- `물`은 레시피에는 보이지만 장보기 합산에서 제외됩니다.
- 장보기에서 `작은술`은 `큰술`로 합산(3작은술 = 1큰술), `g` 1,000 이상은 `kg`, `ml` 1,000 이상은 `L`로 표시합니다.

---

## 3. GitHub Pages 배포

1. GitHub에서 새 저장소 **`seasonal-table`** (Public)을 만듭니다.
2. 이 폴더의 내용을 `main` 브랜치로 push 합니다(이미 `git init` → `main` 첫 커밋 완료).
   ```bash
   git remote add origin https://github.com/<계정>/seasonal-table.git
   git push -u origin main
   ```
3. GitHub 저장소 → **Settings → Pages** → Source: `Deploy from a branch` → Branch: **`main` / `/ (root)`** → Save.
4. 1~2분 뒤 **`https://<계정>.github.io/seasonal-table/`** 에서 열립니다. (`.nojekyll` 포함, 빌드 과정 없음)

Pickle GitHub 앱 연결 저장소로 push하려면 저장소를 앱 설치 설정(Installed GitHub Apps → Pickle)에 추가해야 합니다.

---

## 4. 쿠팡 파트너스 링크 (AF6274004 · 2026-12-25 발급)

`https://partners.coupang.com/` 로그인 상태에서 **링크 생성 → 간편 링크 만들기**로 쿠팡 상품 URL을 변환해 발급한 정식 단축 링크 4종입니다.
발급 직후 각 링크의 리다이렉트에서 `lptag=AF6274004` · `ctag=<상품번호>` 를 확인했습니다.

| 구분 | 상품(2026-12-25 확인) | 표시가 | 쿠팡 상품번호 | 제휴 링크 |
|---|---|---|---|---|
| 도마 | ONDO 양면 스텐304 원목 나무 도마 (38cm, 거치대 포함) | 19,800원 (~58,000원) | 9693499504 | https://link.coupang.com/a/jLnXWz8kVg |
| 밀폐용기 | 락앤락 인디고 글라스 밀폐용기 7p | 36,000원 (~56,100원) | 9165309964 | https://link.coupang.com/a/jLnZsydbFs |
| 주방저울 | 카스 디지털 주방저울 (최대 1kg) | 22,800원 (~36,800원) | 8199705622 | https://link.coupang.com/a/jLn0PhFXoa |
| 찜기 | 시샘 스텐 미니 찜냄비 20cm (인덕션 겸용) | 17,190원 (~22,000원) | 9219231497 | https://link.coupang.com/a/jLn11qBTqK |

- 링크가 들어가는 **모든 영역**(장보기 탭 하단, 살림 팁 탭 하단)에 대가성 문구를 그대로 표시합니다:

  > 이 게시물은 쿠팡 파트너스 활동의 일환으로, 이에 따른 일정액의 수수료를 제공받습니다.

- 가격·리뷰 수는 확인 시점 기준이며 `data.js` → `COUPANG_NOTE` 에 안내를 함께 표기합니다.

### 🔁 쿠팡 상품/링크 교체 가이드

1. `partners.coupang.com` → **링크 생성 → 간편 링크 만들기**에서 쿠팡 상품 URL(예: `https://www.coupang.com/vp/products/<상품번호>`)을 넣고 **링크 생성** → `https://link.coupang.com/a/...` 복사.
2. `data.js` 의 `COUPANG` 배열에서 해당 항목의 `name` · `price` · `was` · `note` · `proof` · `url` 을 새 값으로 바꿉니다.
   - 상품을 통째로 바꿀 때는 `id`(doma/glass/scale/steamer)와 `emoji`, `cat` 도 함께 맞춰 주세요.
   - 4종을 유지하면 장보기·살림 팁 두 곳에 자동 반영됩니다(개수를 바꿔도 그대로 렌더).
3. `tests/e2e.py` 상단 `COUPANG` 목록을 새 링크로 고친 뒤 E2E를 다시 돌립니다(링크 전수 검사가 실패하면 가짜·오래된 링크가 남은 것).
4. `README.md` 의 위 표도 함께 갱신합니다.

> ⚠️ 새 링크를 지어내지 마세요. 파트너스 로그인이 막히면 기존 링크를 그대로 두거나, 링크 없이 상품 안내만 남깁니다.

### 추후 AdSense

`index.html` 의 `<!-- ADSENSE SLOT -->` 주석 2곳(장보기 탭 하단 · 살림 팁 탭 쿠팡 박스 위)에 광고 단위 스크립트를 넣을 자리입니다. 광고 스크립트를 넣으면 외부 요청이 생기므로 E2E의 “외부 네트워크 요청 0건” 검사를 그에 맞게 조정하세요.

---

## 5. 크로스링크 (승인·공개 확인분만)

무료 웹앱 4종 (살림 팁 탭 하단)

- 2027 출산·육아 지원금 계산기 — https://foreverha13-hub.github.io/baby-benefit-2027/
- 연말정산·2027 실수령액 계산기 — https://foreverha13-hub.github.io/salary-tax-calc/
- 2027 PSST 사업계획서 작성기 — https://foreverha13-hub.github.io/business-plan-psst/
- 포켓몬 카드 시세 도감 — https://foreverha13-hub.github.io/pokemon-card-price-Public-/

크몽 디지털 상품 2종 (승인 완료분 · 2026-12-29 가격 인하 반영)

- 2027 N잡러 부업 정산 마진 3.3 세금 엑셀 (13,000원) — https://kmong.com/gig/938053
- 직장인 실무 복붙 AI 프롬프트 100선 자료집 (11,000원) — https://kmong.com/gig/936313
- *(참고: 래피드의 같은 상품은 기존 가격 17,000원·19,000원 그대로)*

11호 키트 카드 (`#kit11-card` · 탭 아래 공통 · 2026-12-29 추가)

- **4계절 건강 제철 밥상 식단 장보기 엑셀 키트** (16,000원) — https://www.latpeed.com/products/jHVGN (래피드 `AI 머니노트`, 판매 중) + 크몽 병행 https://kmong.com/gig/1011856 (16,000원 · 2026-12-31 승인)
- 이 웹앱과 같은 레시피 32종·저염 양념·보관 데이터를 가이드북 PDF 33쪽 + 자동 계산 엑셀 6시트 + 체크리스트 2종으로 담은 키트입니다. 크몽 `#1011856`이 2026-12-31 승인되어 `#kit11-card`에 `.kit-cta-alt` 「같은 키트 크몽에서도 받기 · 16,000원」 병행 버튼을 추가했습니다.
- `index.html` 의 `<section class="monetize wrap">` 안 `#kit11-card` · 스타일은 `styles.css` 의 `.kit-card` 블록(올리브·테라코타 — 키트 썸네일 톤).

링크 목록은 `data.js` 의 `LINKS` 에서 관리합니다. **E2E는 허용 목록(COUPANG 4 + APPS 4 + KMONG 2 + LATPEED 1 + 11호 크몽 1 = 12) 밖의 URL이 화면·소스 어디에도 없으면 통과**합니다. 새 링크를 추가하면 `tests/e2e.py`·`tests/live_verify.py` 의 `ALLOWED` 도 함께 늘리세요.

---

## 6. 콘텐츠 관리

- **레시피 추가/수정**: `data.js` → `RECIPES` 배열. 필드: `id, name, season, role, time, tags[], desc, ingredients[[이름, 수량(2인 기준), 단위, 카테고리]], steps[], tip`.
  - `tags` 값: `lowsalt`(저염) · `digest`(소화 편함) · `quick15`(15분).
  - 새 레시피를 계절 식단 풀에 넣으려면 `SEASONS[계절].soups` 또는 `.sides` 에 `id`를 추가합니다.
  - 메뉴 조합(국 × 반찬)은 자동으로 만들어집니다. 스타일 필터는 **두 레시피 모두** 해당 태그를 가질 때만 그 조합을 씁니다.
- **양념 대체표 / 보관법**: `data.js` → `TIPS`.
- **기준일 표기**: `data.js` → `ASOF`, `index.html` 의 푸터·hero chip 문구.
- **안내 문구**: `data.js` → `NOTICE` / `NOTICE_SHORT` (index.html 의 `#health-notice` 문장과 같은 내용으로 유지).

---

## 7. 검증 (E2E)

```bash
cd work/seasonal-table-webapp
LD_LIBRARY_PATH=/workspace/.syslibs/usr/lib/x86_64-linux-gnu:/workspace/.syslibs/lib/x86_64-linux-gnu \
PYTHONPATH=/workspace/.pylib python3 tests/e2e.py
```

- Playwright Chromium(헤드리스) · 로컬 `127.0.0.1` 간이 서버로 `index.html` 제공
- **모바일 390×844** · **데스크톱 1280×800**
- 검사 항목(요약):
  - 4탭 전환, 기본값(겨울·2인·전체), 7일 × 21끼, 계절별 레시피 수(10/9/6/7 = 32종, 중복 없음)
  - `글씨 크게` 17px → 20px, 새로고침 유지
  - 바꾸기·전체 다시 짜기, 계절·스타일 전환 시 식단 재구성
  - 인분 2인 → 4인 시 모달 재료 150 g → 300 g 자동 곱셈
  - 즐겨찾기·장보기·검색어 등 `localStorage` 새로고침 유지
  - 장보기 합산·단위 통일(들기름 큰술, 밥용 쌀·잡곡 3.36 kg), 체크/추가/삭제/비우기
  - 카톡 공유/장보기 클립보드 복사 내용
  - 쿠팡 4종 링크 · 대가성 문구 · 크로스링크 10개 + `#kit11-card` 래피드·크몽 `#1011856` 병행 링크(외부 링크 총 12개)
  - 가짜 URL 0건(소스 전체 URL 허용 목록 대조) · 금지 의학 효능 표현 0건 · `<!-- ADSENSE SLOT -->` 2곳
  - 콘솔 오류 0 · pageerror 0 · 외부 네트워크 요청 0 · 가로 넘침 없음
- 스크린샷: `preview/mobile_meal.png`, `preview/mobile_bigtext.png`, `preview/mobile_shopping.png`, `preview/desktop_meal.png`

---

## 8. 알려 둘 점

- 월~일 식단은 무작위 셔플로 짜므로 새로고침/다시 짜기마다 조합이 달라집니다(같은 계절·스타일 풀 안에서).
- 기본 계절은 **겨울**로 고정되어 있습니다. 계절 자동 판별을 원하면 `app.js` 의 `loadState()` 기본값 `season: 'winter'` 를 현재 월 기준 함수로 바꾸면 됩니다.
- 인분을 바꾸면 모달의 재료량은 즉시 다시 계산되지만, **이미 장보기에 담긴 수량은 담은 시점 기준**으로 남습니다(원하면 전체 비우기 후 다시 담기).
- 외부 링크(쿠팡·크로스링크)는 모두 새 탭(`target="_blank" rel="noopener noreferrer"`)으로 엽니다.
