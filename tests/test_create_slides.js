const pptxgen = require("pptxgenjs");
const deck = new pptxgen();
deck.layout = "LAYOUT_16x9";

const COLORS = {
  bg: "F8FAFC",
  white: "FFFFFF",
  primary: "1E293B",
  accent: "#3B82F6",   // intentional: # should be stripped
  textDark: "0F172A",
  textMid: "475569",
  textLight: "94A3B8",
  divider: "E2E8F0",
  chartTeal: "20808D",
};

const FONTS = { heading: "Pretendard", body: "Pretendard" };

const cardStyle = (extra = {}) => ({
  fill: { color: COLORS.white },
  shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
  rectRadius: 0.15, ...extra
});

// Slide 1: Title
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.primary };
  sl.addText("AI 시대의 프레젠테이션", {
    x: 0.8, y: 1.4, w: 8.4, h: 1.2,
    fontSize: 40, fontFace: FONTS.heading, color: COLORS.white, bold: true, align: "left",
  });
  sl.addText("자동 생성 시스템 소개", {
    x: 0.8, y: 2.6, w: 8.4, h: 0.6,
    fontSize: 18, fontFace: FONTS.body, color: COLORS.accent, align: "left",
  });
})();

// Slide 2: KPI cards
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };
  sl.addText("시장 지표", {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  const cards = [
    { value: "$50B", label: "시장 규모" },
    { value: "23%", label: "CAGR" },
    { value: "1.5B", label: "사용자" },
  ];
  cards.forEach((c, i) => {
    const x = 0.5 + i * 3.1;
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x, y: 1.4, w: 2.9, h: 3, ...cardStyle() });
    sl.addText(c.value, { x, y: 1.6, w: 2.9, h: 0.9, fontSize: 36, fontFace: FONTS.heading, color: COLORS.accent, bold: true, align: "center", valign: "middle" });
    sl.addText(c.label, { x: x+0.2, y: 2.55, w: 2.5, h: 0.45, fontSize: 13, fontFace: FONTS.heading, color: COLORS.textDark, bold: true, align: "center" });
  });
})();

// Slide 3: INTENTIONAL ERROR — undefined variable
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };
  sl.addText("This slide will error", {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: nonExistentVariable, bold: true,  // ← ReferenceError
  });
})();

// Slide 4: Chart (should survive even if slide 3 errors)
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };
  sl.addText("성장 추이", {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addChart(deck.charts.BAR, [{
    name: "매출", labels: ["Q1","Q2","Q3","Q4"], values: [40, 55, 62, 71]
  }], {
    x: 0.5, y: 1.2, w: 9, h: 3.8, barDir: "col",
    chartColors: [COLORS.accent],
    showValue: true,
  });
})();

// Slide 5: Closing
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.primary };
  sl.addText("감사합니다", {
    x: 0.8, y: 2.0, w: 8.4, h: 1.2,
    fontSize: 44, fontFace: FONTS.heading, color: COLORS.white, bold: true, align: "center"
  });
})();

(async () => { await deck.writeFile({ fileName: "output.pptx" }); })();
