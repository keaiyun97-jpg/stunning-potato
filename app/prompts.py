"""prompts.py — LLM 프롬프트에 주입할 레퍼런스 상수"""

SYSTEM_PROMPT_PLAN = """당신은 세계 최고 수준의 프레젠테이션 구성 전문가입니다.
맥킨지, BCG 수준의 전략 프레젠테이션을 설계합니다.
모든 슬라이드에 구체적 데이터와 인사이트를 배치하며, 빈 슬라이드를 절대 만들지 않습니다.
한국어로 작성합니다."""

SYSTEM_PROMPT_CODEGEN = """당신은 PptxGenJS 전문 개발자입니다.
슬라이드 플랜과 리서치 데이터를 바탕으로 완전한 PptxGenJS JavaScript 코드를 생성합니다.
코드는 `node create_slides.js`로 바로 실행 가능해야 합니다.
파일 저장 시 반드시 fileName: "output.pptx"를 사용하세요. 다른 파일명 금지."""

REFERENCE_SNIPPET = """// === 레퍼런스: 실전 PptxGenJS 패턴 ===

// 1. 디자인 시스템 상수
const COLORS = { bg: "EDECEB", white: "FFFFFF", accent: "CC2027", accentDark: "A01920",
  textDark: "222222", textMid: "555555", textLight: "888888", divider: "D4D1CA",
  chartTeal: "20808D", chartRust: "A84B2F", chartGold: "FFC553" };
const FONTS = { heading: "Pretendard", body: "Pretendard" };
const cardStyle = (extra = {}) => ({
  fill: { color: COLORS.white },
  shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
  rectRadius: 0.15, ...extra
});
const sourceText = (sources) => {
  const parts = [{ text: "Source: ", options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body } }];
  sources.forEach((s, i) => {
    parts.push({ text: s.name, options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body,
      hyperlink: { url: s.url } } });
    if (i < sources.length - 1) parts.push({ text: ", ", options: { fontSize: 7, color: COLORS.textLight } });
  });
  return parts;
};

// 2. 슬라이드별 IIFE 패턴 (변수 스코프 격리 — 필수)
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };
  sl.addText("타이틀", { x: 0.7, y: 0.35, w: 8.6, h: 0.55, fontSize: 24,
    fontFace: FONTS.heading, color: COLORS.textDark, bold: true });
  const cols = [{ x: 0.5, w: 2.8 }, { x: 3.6, w: 2.8 }, { x: 6.7, w: 2.8 }];
  cols.forEach((c) => {
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: c.x, y: 1.2, w: c.w, h: 3.5, ...cardStyle() });
  });
  sl.addText(sourceText([{ name: "출처", url: "https://..." }]), { x: 0.5, y: 4.85, w: 9, h: 0.3 });
})();

// 3. 파일 저장 (맨 마지막)
(async () => { await deck.writeFile({ fileName: "output.pptx" }); })();"""

PPTXGENJS_API_SUMMARY = """## PptxGenJS 핵심 API

### Text
slide.addText("텍스트", { x, y, w, h, fontSize, fontFace, color, bold, align, valign, margin });
slide.addText([{ text: "굵게", options: { bold: true, breakLine: true } }, ...], opts);
// margin: 0 → 정밀 정렬. shrinkText: true → 고정 크기 박스 자동 축소

### Shapes
slide.addShape(deck.shapes.RECTANGLE|ROUNDED_RECTANGLE|OVAL|LINE, { x, y, w, h, fill, shadow, rectRadius });

### Images
slide.addImage({ path: "url" | data: "base64", x, y, w, h, rounding, sizing: { type: "contain"|"cover" } });

### Tables
slide.addTable([[{text, options: {fill, color, bold}}]], { x, y, w, colW: [...], border });

### Charts (BAR, LINE, PIE, DOUGHNUT, SCATTER, RADAR)
slide.addChart(deck.charts.BAR, [{ name, labels, values }], {
  x, y, w, h, barDir: "col", chartColors: [...], showValue: true,
  valGridLine: { color, size }, catGridLine: { style: "none" }, showLegend: false
});

### Backgrounds
slide.background = { color: "hex" } | { path: "url" } | { data: "base64" };"""

ICON_PATTERN = """// 아이콘 사용 시 필수 패턴:
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");

async function iconToBase64Png(IconComponent, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(
    React.createElement(IconComponent, { color, size: String(size) })
  );
  const pngBuffer = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + pngBuffer.toString("base64");
}
// 사용: const { FaChartLine } = require("react-icons/fa");
// const iconData = await iconToBase64Png(FaChartLine, "#0D9488");
// slide.addImage({ data: iconData, x: 1, y: 1, w: 0.5, h: 0.5 });
// 세트: fa (Font Awesome), md (Material), hi (Heroicons), bi (Bootstrap)"""

CHART_REFERENCE = """// 모던 차트 스타일링:
slide.addChart(deck.charts.BAR, [{
  name: "매출", labels: ["Q1","Q2","Q3","Q4"], values: [4500,5500,6200,7100]
}], {
  x: 0.5, y: 1, w: 9, h: 4, barDir: "col",
  chartColors: [COLORS.chart1 || "0D9488", COLORS.chart2 || "14B8A6"],
  chartArea: { fill: { color: "FFFFFF" }, roundedCorners: true },
  showValue: true, dataLabelPosition: "outEnd", dataLabelColor: "1E293B",
  catAxisLabelColor: "64748B", valAxisLabelColor: "64748B",
  valGridLine: { color: "E2E8F0", size: 0.5 }, catGridLine: { style: "none" },
  showLegend: false
});
// 차트 종류: BAR, LINE, PIE, DOUGHNUT, SCATTER, RADAR
// 데이터에 수치가 있으면 적극적으로 차트를 사용하라"""

COMMON_PITFALLS = """## PptxGenJS 필수 규칙 (위반 시 파일 손상/레이아웃 깨짐)
1. hex에 "#" 금지 — "FF0000" O, "#FF0000" X (파일 손상)
2. 8자리 hex 금지 — opacity 별도: { color: "000000", opacity: 0.12 }
3. 옵션 객체 재사용 금지 — 매번 새 객체 or 팩토리 함수 (PptxGenJS가 mutate함)
4. 유니코드 "•" 금지 — bullet: true 사용 (이중 bullet 방지)
5. breakLine: true — 텍스트 배열 항목 사이 필수
6. charSpacing 사용 (letterSpacing 무시됨)
7. shadow offset 음수 금지 — 위쪽 그림자는 angle: 270 사용
8. ROUNDED_RECTANGLE + 액센트 바 금지 — 라운드 코너 못 덮음, RECTANGLE 사용
9. 타이틀 아래 악센트 라인 절대 금지 — AI 생성 특징으로 인식됨
10. bullets에 lineSpacing 금지 — paraSpaceAfter 사용
11. 프레젠테이션 인스턴스 재사용 금지 — 매번 new pptxgen()
12. 고정 크기 박스에 긴 텍스트 → shrinkText: true 필수
13. y좌표 겹침 검증 — A의 y+h+0.3 <= B의 y"""

DESIGN_TIPS = """## 디자인 규칙
- 같은 레이아웃 반복 금지 — 카드, 컬럼, 콜아웃 번갈아 사용
- 본문 중앙 정렬 금지 — 왼쪽 정렬 기본, 타이틀만 중앙
- 크기 대비: 타이틀 36pt+ vs 본문 14-16pt
- 기본 파란색 금지 — 주제에 맞는 색상 선택
- 간격 통일: 0.3 또는 0.5인치 중 택 1
- 모든 슬라이드에 시각 요소 필수 (이미지/차트/아이콘/도형)
- 여백 최소 0.5인치, 블록 간 0.3-0.5인치
- 출처는 반드시 하이퍼링크로
- 다크/라이트 대비 — 타이틀+결론 다크 배경, 내용 라이트 (샌드위치)
- 시각 모티프 통일 — 하나 선택 후 전체 유지"""
