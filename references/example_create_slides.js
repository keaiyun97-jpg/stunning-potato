const pptxgen = require("pptxgenjs");

const deck = new pptxgen();
deck.layout = "LAYOUT_16x9"; // 10" x 5.625"

// =====================================================
// DESIGN SYSTEM — inspired by Brandlogy template
// =====================================================
const COLORS = {
  bg: "EDECEB",
  white: "FFFFFF",
  card: "F8F8F7",
  accent: "CC2027",
  accentDark: "A01920",
  textDark: "222222",
  textMid: "555555",
  textLight: "888888",
  divider: "D4D1CA",
  chartTeal: "20808D",
  chartRust: "A84B2F",
  chartDarkTeal: "1B474D",
  chartCyan: "BCE2E7",
  chartMauve: "944454",
  chartGold: "FFC553",
};

const FONTS = {
  heading: "Calibri",
  body: "Calibri",
};

// Card style factory — always fresh object to avoid EMU mutation
const cardStyle = (extra = {}) => ({
  fill: { color: COLORS.white },
  shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
  rectRadius: 0.15,
  ...extra,
});

// Source text helper
const sourceText = (sources) => {
  const parts = [{ text: "Source: ", options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body } }];
  sources.forEach((s, i) => {
    parts.push({
      text: s.name,
      options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body, hyperlink: { url: s.url } },
    });
    if (i < sources.length - 1) {
      parts.push({ text: ", ", options: { fontSize: 7, color: COLORS.textLight, fontFace: FONTS.body } });
    }
  });
  return parts;
};

// =====================================================
// SLIDE 1: Title Slide (fixed: 런닝→러닝, improved contrast)
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.accent };

  sl.addText("러닝 문화 트렌드 리포트", {
    x: 0.8, y: 1.4, w: 8.4, h: 1.2,
    fontSize: 40, fontFace: FONTS.heading, color: COLORS.white, bold: true, align: "left",
  });
  sl.addText("글로벌 시장 동향 및 한국 러닝 문화 심층 분석", {
    x: 0.8, y: 2.6, w: 8.4, h: 0.6,
    fontSize: 18, fontFace: FONTS.body, color: COLORS.white, align: "left",
  });
  sl.addText("2026.03", {
    x: 0.8, y: 4.4, w: 3, h: 0.5,
    fontSize: 16, fontFace: FONTS.body, color: "FFCCCC", align: "left",
  });
})();

// =====================================================
// SLIDE 2: Table of Contents (fixed spacing, margins)
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("목차", {
    x: 0.7, y: 0.4, w: 8.6, h: 0.7,
    fontSize: 28, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });

  const items = [
    { num: "01", title: "글로벌 러닝 시장 현황", desc: "시장 규모 및 성장 전망" },
    { num: "02", title: "한국 러닝 시장 분석", desc: "인구, 소비, 마라톤, 러닝 크루" },
    { num: "03", title: "글로벌 트렌드 6선", desc: "기술, 커뮤니티, 지속가능성" },
    { num: "04", title: "브랜드 경쟁 지형", desc: "나이키, 호카, 온러닝, 아식스" },
    { num: "05", title: "한국 러닝 패션 트렌드", desc: "러닝코어와 소비 데이터" },
    { num: "06", title: "시사점 및 전망", desc: "비즈니스 기회와 미래 방향" },
  ];

  items.forEach((item, i) => {
    const y = 1.3 + i * 0.62;
    sl.addText(item.num, {
      x: 0.9, y: y, w: 0.7, h: 0.5,
      fontSize: 22, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
      align: "left", valign: "middle",
    });
    sl.addText(item.title, {
      x: 1.6, y: y, w: 5, h: 0.3,
      fontSize: 16, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
      align: "left", valign: "middle",
    });
    sl.addText(item.desc, {
      x: 1.6, y: y + 0.28, w: 5, h: 0.25,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid, align: "left", valign: "top",
    });
    if (i < items.length - 1) {
      sl.addShape(deck.shapes.RECTANGLE, {
        x: 0.9, y: y + 0.55, w: 7.8, h: 0.01,
        fill: { color: COLORS.divider },
      });
    }
  });
})();

// =====================================================
// SLIDE 3: Section Divider — 글로벌 러닝 시장
// =====================================================
const addSectionDivider = (num, title, subtitle) => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.accent };
  sl.addText(num, {
    x: 0.8, y: 1.6, w: 2, h: 1,
    fontSize: 60, fontFace: FONTS.heading, color: "E85555", bold: true, align: "left",
  });
  sl.addText(title, {
    x: 0.8, y: 2.6, w: 8, h: 0.8,
    fontSize: 30, fontFace: FONTS.heading, color: COLORS.white, bold: true, align: "left",
  });
  sl.addText(subtitle, {
    x: 0.8, y: 3.4, w: 8, h: 0.5,
    fontSize: 14, fontFace: FONTS.body, color: "FFCCCC", align: "left",
  });
};

addSectionDivider("01", "글로벌 러닝 시장 현황", "시장 규모, 성장률, 지역별 동향");

// =====================================================
// SLIDE 4: Global Market Size — 3 KPI cards
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("글로벌 러닝 시장 규모", {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addText("2025년 기준 주요 시장 지표", {
    x: 0.7, y: 0.85, w: 8.6, h: 0.35,
    fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid,
  });

  const cards = [
    { value: "$19.5B", label: "러닝화 시장 (2025)", sub: "CAGR 5.1% (2025-2034)", subValue: "2034년 $30.5B 전망" },
    { value: "$30.6B", label: "러닝 의류/신발 (2025)", sub: "CAGR 6.74% (2025-2033)", subValue: "아시아태평양 최고 성장" },
    { value: "$45.3B", label: "러닝 기어 전체 (2024)", sub: "CAGR 5.47% (2025-2032)", subValue: "2032년 $69B 전망" },
  ];

  cards.forEach((c, i) => {
    const x = 0.5 + i * 3.1;
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: x, y: 1.4, w: 2.9, h: 3, ...cardStyle() });
    sl.addText(c.value, {
      x: x, y: 1.6, w: 2.9, h: 0.9,
      fontSize: 36, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
      align: "center", valign: "middle",
    });
    sl.addText(c.label, {
      x: x + 0.2, y: 2.55, w: 2.5, h: 0.45,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
      align: "center", valign: "middle",
    });
    sl.addShape(deck.shapes.RECTANGLE, {
      x: x + 0.4, y: 3.1, w: 2.1, h: 0.01, fill: { color: COLORS.divider },
    });
    sl.addText(c.sub, {
      x: x + 0.2, y: 3.2, w: 2.5, h: 0.35,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid, align: "center", valign: "middle",
    });
    sl.addText(c.subValue, {
      x: x + 0.2, y: 3.55, w: 2.5, h: 0.35,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.accent, align: "center", valign: "middle", bold: true,
    });
  });

  sl.addText(sourceText([
    { name: "Custom Market Insights", url: "https://www.custommarketinsights.com/report/running-shoe-market/" },
    { name: "Market Report Analytics", url: "https://www.marketreportanalytics.com/reports/running-apparel-and-footwear-market-4231" },
    { name: "SNS Insider", url: "https://finance.yahoo.com/news/running-gear-market-size-surpass-100000863.html" },
  ]), { x: 0.5, y: 4.85, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 5: Global Market — Regional & Segment
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("지역별 시장 동향", {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });

  // Left card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 1.1, w: 4.3, h: 3.6, ...cardStyle() });
  sl.addText("지역별 특성", {
    x: 0.8, y: 1.25, w: 3.7, h: 0.4,
    fontSize: 16, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  const regions = [
    { region: "북미", share: "35.2%", desc: "최대 시장, 높은 피트니스 문화" },
    { region: "아시아태평양", share: "최고 성장", desc: "도시화, 건강의식, 중산층 확대" },
    { region: "유럽", share: "안정 성장", desc: "지속가능성 중심 소비 트렌드" },
  ];
  regions.forEach((r, i) => {
    const y = 1.85 + i * 0.9;
    sl.addText(r.region, {
      x: 0.9, y: y, w: 1.6, h: 0.3,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
    });
    sl.addText(r.share, {
      x: 2.6, y: y, w: 1.5, h: 0.3,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
    });
    sl.addText(r.desc, {
      x: 0.9, y: y + 0.3, w: 3.5, h: 0.3,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.textMid,
    });
  });

  // Right card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 5.2, y: 1.1, w: 4.3, h: 3.6, ...cardStyle() });
  sl.addText("부문별 구성 (2024)", {
    x: 5.5, y: 1.25, w: 3.7, h: 0.4,
    fontSize: 16, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  const segments = [
    { label: "러닝화", value: "51.7%", desc: "시장 최대 부문" },
    { label: "온라인 판매", value: "38.4%", desc: "유통 채널 중 최대 비중" },
    { label: "남성 소비자", value: "40.4%", desc: "주요 소비층" },
    { label: "여성 부문", value: "최고 CAGR", desc: "조직 러닝/피트니스 참여 확대" },
  ];
  segments.forEach((s, i) => {
    const y = 1.8 + i * 0.72;
    sl.addText(s.label, {
      x: 5.5, y: y, w: 2, h: 0.3,
      fontSize: 12, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
    });
    sl.addText(s.value, {
      x: 7.5, y: y, w: 1.5, h: 0.3,
      fontSize: 12, fontFace: FONTS.heading, color: COLORS.accent, bold: true, align: "right",
    });
    sl.addText(s.desc, {
      x: 5.5, y: y + 0.28, w: 3.5, h: 0.25,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid,
    });
  });

  sl.addText(sourceText([
    { name: "SNS Insider", url: "https://finance.yahoo.com/news/running-gear-market-size-surpass-100000863.html" },
  ]), { x: 0.5, y: 4.95, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 6: Section Divider — 한국 러닝 시장
// =====================================================
addSectionDivider("02", "한국 러닝 시장 분석", "러닝 인구, 소비 트렌드, 마라톤, 크루 문화");

// =====================================================
// SLIDE 7: Korea Running — Key Stats
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("한국 러닝 인구 천만 시대", {
    x: 0.7, y: 0.3, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });

  // 4 KPI cards — ALL use accent color for consistency
  const kpis = [
    { value: "1,000만+", label: "러닝 인구 (2025)" },
    { value: "4조원+", label: "운동화 시장 (2024)" },
    { value: "1조원", label: "러닝화 시장 (2024)" },
    { value: "400+", label: "연간 마라톤 대회" },
  ];

  kpis.forEach((k, i) => {
    const x = 0.4 + i * 2.35;
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: x, y: 1.05, w: 2.2, h: 1.6, ...cardStyle() });
    sl.addText(k.value, {
      x: x, y: 1.15, w: 2.2, h: 0.7,
      fontSize: 26, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
      align: "center", valign: "middle",
    });
    sl.addText(k.label, {
      x: x, y: 1.9, w: 2.2, h: 0.45,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid,
      align: "center", valign: "middle",
    });
  });

  // Bottom context card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 0.4, y: 2.9, w: 9.2, h: 2.1, ...cardStyle() });
  sl.addText("주요 지표", {
    x: 0.7, y: 3.0, w: 3, h: 0.35,
    fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  const bullets = [
    "조깅/달리기 경험률: 2021년 23% \u2192 2023년 32% (한국갤럽)",
    "2025년 러닝 인구 전년 대비 60% 증가",
    "2025 서울국제마라톤 역대 최대 4만명 참가",
    "인스타그램 '러닝' 해시태그 400만건 돌파 (2023년 대비 2배)",
    "'러닝' 관련 검색량 전년 대비 270% 증가 (2025년)",
  ];
  bullets.forEach((b, i) => {
    sl.addText([
      { text: "\u2022  ", options: { color: COLORS.accent, bold: true } },
      { text: b, options: {} },
    ], {
      x: 0.7, y: 3.4 + i * 0.3, w: 8.5, h: 0.28,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark,
      align: "left", valign: "middle",
    });
  });

  sl.addText(sourceText([
    { name: "\uB9E4\uC77C\uACBD\uC81C", url: "https://www.mk.co.kr/news/economy/11412106" },
    { name: "\uC11C\uC6B8\uACBD\uC81CTV", url: "https://www.sentv.co.kr/article/view/sentv202601220089" },
  ]), { x: 0.5, y: 5.0, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 8: Korea — Consumption & Age
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("세대별 러닝 소비 급증", {
    x: 0.7, y: 0.3, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addText("2024년 러닝 관련 소비 금액 증가율 (신한카드 빅데이터)", {
    x: 0.7, y: 0.8, w: 8.6, h: 0.35,
    fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid,
  });

  sl.addChart(deck.charts.BAR, [
    { name: "소비 증가율 (%)", labels: ["20대", "30대", "40대"], values: [177, 232, 225] },
  ], {
    x: 0.5, y: 1.3, w: 4.5, h: 3.3,
    showValue: true,
    dataLabelPosition: "outEnd",
    dataLabelFontSize: 12,
    dataLabelColor: COLORS.textDark,
    dataLabelFormatCode: '#"%"',
    chartColors: [COLORS.accent],
    barDir: "col",
    barGrouping: "clustered",
    catAxisLabelColor: COLORS.textDark,
    catAxisLabelFontSize: 12,
    valAxisLabelColor: COLORS.textLight,
    valAxisLabelFontSize: 9,
    valGridLine: { style: "none" },
    catGridLine: { style: "none" },
    valAxisHidden: true,
    chartArea: { fill: { color: COLORS.white }, border: { color: COLORS.divider, pt: 0.5 }, roundedCorners: true },
    plotArea: { fill: { color: COLORS.white } },
  });

  // Wider insights card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 5.2, y: 1.3, w: 4.3, h: 3.3, ...cardStyle() });
  sl.addText("핵심 인사이트", {
    x: 5.45, y: 1.45, w: 3.8, h: 0.4,
    fontSize: 15, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  const insights = [
    "30대(232%)가 최고 증가율, 소비의 중심축으로 부상",
    "20대 주도 열풍이 30~40대 직장인까지 확산",
    "전 연령대 170%+ 증가, 세대 초월 라이프스타일",
    "운동화 시장 2.77조 → 4조원 돌파 (유로모니터)",
  ];
  insights.forEach((ins, i) => {
    sl.addText([
      { text: "\u2022  ", options: { color: COLORS.accent, bold: true } },
      { text: ins, options: {} },
    ], {
      x: 5.45, y: 2.0 + i * 0.58, w: 3.85, h: 0.52,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.textDark,
      align: "left", valign: "top", lineSpacing: 14,
    });
  });

  sl.addText(sourceText([
    { name: "\uB9E4\uC77C\uACBD\uC81C", url: "https://www.mk.co.kr/news/economy/11412106" },
    { name: "\uC11C\uC6B8\uACBD\uC81CTV", url: "https://www.sentv.co.kr/article/view/sentv202601220089" },
  ]), { x: 0.5, y: 4.85, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 9: Korea — Running Crew Culture
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("러닝 크루 문화의 폭발적 성장", {
    x: 0.7, y: 0.3, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });

  const crewStats = [
    { value: "2,000+", label: "전국 러닝 크루 (2023)", sub: "개인 운동에서 집단 문화로" },
    { value: "4배", label: "당근 러닝 모임 증가", sub: "2024.1월 \u2192 2025.8월" },
    { value: "46%", label: "네이버 밴드 모임 증가", sub: "최근 2년간" },
  ];
  crewStats.forEach((c, i) => {
    const x = 0.4 + i * 3.15;
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: x, y: 1.05, w: 2.95, h: 1.7, ...cardStyle() });
    sl.addText(c.value, {
      x: x, y: 1.15, w: 2.95, h: 0.55,
      fontSize: 28, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
      align: "center", valign: "middle",
    });
    sl.addText(c.label, {
      x: x + 0.15, y: 1.7, w: 2.65, h: 0.4,
      fontSize: 11, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
      align: "center", valign: "middle",
    });
    sl.addText(c.sub, {
      x: x + 0.15, y: 2.1, w: 2.65, h: 0.3,
      fontSize: 9.5, fontFace: FONTS.body, color: COLORS.textMid,
      align: "center", valign: "middle",
    });
  });

  // Bottom cards
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 0.4, y: 3.0, w: 4.5, h: 1.95, ...cardStyle() });
  sl.addText("Strava 커뮤니티 성장", {
    x: 0.65, y: 3.1, w: 4, h: 0.35,
    fontSize: 14, fontFace: FONTS.heading, color: COLORS.chartTeal, bold: true,
  });
  const stravaItems = [
    "전 세계 사용자 1.8억명",
    "클럽 수 4배 증가, 러닝 클럽 3.5배 증가",
    "140억 쿠도스 (전년 대비 20% 증가)",
    "58% 러너가 그룹 통해 새 친구를 만듦",
  ];
  stravaItems.forEach((s, i) => {
    sl.addText([
      { text: "\u2022  ", options: { color: COLORS.chartTeal, bold: true } },
      { text: s, options: {} },
    ], {
      x: 0.65, y: 3.5 + i * 0.32, w: 4.1, h: 0.28,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.textDark, align: "left", valign: "middle",
    });
  });

  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 5.1, y: 3.0, w: 4.5, h: 1.95, ...cardStyle() });
  sl.addText("한국 크루 문화 특징", {
    x: 5.35, y: 3.1, w: 4, h: 0.35,
    fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });
  const crewFeatures = [
    "팀워크와 팀 내 경쟁 구조 형성",
    "전체 모임 40%가 연령 제한 없이 운영",
    "소셜미디어(인스타)와 결합한 인증 문화",
    "브랜드 협업 오프라인 이벤트로 확장",
  ];
  crewFeatures.forEach((f, i) => {
    sl.addText([
      { text: "\u2022  ", options: { color: COLORS.accent, bold: true } },
      { text: f, options: {} },
    ], {
      x: 5.35, y: 3.5 + i * 0.32, w: 4.1, h: 0.28,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.textDark, align: "left", valign: "middle",
    });
  });

  sl.addText(sourceText([
    { name: "\uB9E4\uC77C\uACBD\uC81C", url: "https://www.mk.co.kr/news/economy/11412106" },
    { name: "\uB300\uAD6CMBC", url: "https://dgmbc.com/article/_HYQYZ7clUw0Ppg8A8X_r" },
    { name: "Strava", url: "https://www.hereandthere.club/p/a-look-at-stravas-2025-year-in-sport" },
  ]), { x: 0.5, y: 5.1, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 10: Section Divider — 글로벌 트렌드
// =====================================================
addSectionDivider("03", "글로벌 러닝 트렌드 6선", "기술, 커뮤니티, 지속가능성, 포용성");

// =====================================================
// SLIDE 11: Global Trends — 6 cards (2x3 grid) — fixed margins
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("2025 글로벌 러닝 6대 트렌드", {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });

  const trends = [
    { num: "01", title: "맥시멀 쿠셔닝", desc: "슈퍼 트레이너 부상, 카본 플레이트 없이도 레이스데이 반발력" },
    { num: "02", title: "AI 코칭 & 데이터", desc: "HRV/수면 기반 맞춤 트레이닝, Garmin/Coros/Strava 연동" },
    { num: "03", title: "지속가능 디자인", desc: "재활용 어퍼, 바이오 미드솔, 순환 디자인 친환경 러닝 기어" },
    { num: "04", title: "소셜 러닝 부활", desc: "러닝 크루/파크런 중심 커뮤니티, 기록보다 소통과 라이프스타일" },
    { num: "05", title: "포용적 커뮤니티", desc: "Slow Runner 무브먼트, 페이스 다양성, 초보자/가족 참여 확대" },
    { num: "06", title: "여성 러너 급성장", desc: "여성 러닝화 검색 +200%, 하이서포트 브라 검색 +680%" },
  ];

  trends.forEach((t, i) => {
    const col = i % 3;
    const row = Math.floor(i / 3);
    const x = 0.4 + col * 3.15;
    const y = 0.75 + row * 2.25;

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: x, y: y, w: 2.95, h: 2.05, ...cardStyle() });

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: x + 0.2, y: y + 0.2, w: 0.55, h: 0.35,
      fill: { color: COLORS.accent }, rectRadius: 0.08,
    });
    sl.addText(t.num, {
      x: x + 0.2, y: y + 0.2, w: 0.55, h: 0.35,
      fontSize: 11, fontFace: FONTS.heading, color: COLORS.white, bold: true,
      align: "center", valign: "middle",
    });
    sl.addText(t.title, {
      x: x + 0.2, y: y + 0.65, w: 2.55, h: 0.35,
      fontSize: 14, fontFace: FONTS.heading, color: COLORS.textDark, bold: true, align: "left", valign: "middle",
    });
    sl.addText(t.desc, {
      x: x + 0.2, y: y + 1.05, w: 2.55, h: 0.8,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid,
      align: "left", valign: "top", lineSpacing: 14,
    });
  });

  sl.addText(sourceText([
    { name: "Fit2Run", url: "https://www.fit2run.com/blogs/news/running-trends-2025" },
    { name: "Redtorch", url: "https://redtorch.sport/insights/sportonsocial-global-running-culture-2025-key-findings/" },
  ]), { x: 0.5, y: 5.15, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 12: Section Divider — 브랜드 경쟁 지형
// =====================================================
addSectionDivider("04", "브랜드 경쟁 지형", "나이키, 호카, 온러닝, 아식스의 춘추전국시대");

// =====================================================
// SLIDE 13: Brand Landscape — 4 brand cards (wider text boxes)
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("러닝화 브랜드 경쟁 구도", {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addText("기존 강자의 위기와 신흥 브랜드의 약진", {
    x: 0.7, y: 0.6, w: 8.6, h: 0.3,
    fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid,
  });

  const brands = [
    {
      name: "Nike", status: "재정비 중", statusColor: COLORS.accent,
      points: ["글로벌 1위, 점유율은 하락", "실적 부진과 CEO 교체 단행", "페가수스/알파플라이 주력"],
    },
    {
      name: "HOKA", status: "급성장", statusColor: COLORS.chartTeal,
      points: ["매출 60% 증가, $14억 돌파", "글로벌 점유율 약 10%", "본디/클리프톤 시리즈 인기"],
    },
    {
      name: "On Running", status: "급성장", statusColor: COLORS.chartTeal,
      points: ["CloudTec 기술 차별화", "클라우드 몬스터/서퍼 인기", "라이프스타일 크로스오버"],
    },
    {
      name: "ASICS", status: "강세", statusColor: COLORS.chartTeal,
      points: ["한국 크림 거래액 275% 성장", "크림 기준 나이키 이은 2위", "노바블라스트/젤님버스 주력"],
    },
  ];

  brands.forEach((b, i) => {
    const x = 0.3 + i * 2.4;
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: x, y: 1.0, w: 2.25, h: 3.8, ...cardStyle() });

    sl.addText(b.name, {
      x: x + 0.1, y: 1.15, w: 2.05, h: 0.45,
      fontSize: 18, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
      align: "center", valign: "middle",
    });

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: x + 0.35, y: 1.7, w: 1.55, h: 0.35,
      fill: { color: b.statusColor }, rectRadius: 0.08,
    });
    sl.addText(b.status, {
      x: x + 0.35, y: 1.7, w: 1.55, h: 0.35,
      fontSize: 11, fontFace: FONTS.heading, color: COLORS.white, bold: true,
      align: "center", valign: "middle",
    });

    sl.addShape(deck.shapes.RECTANGLE, {
      x: x + 0.2, y: 2.25, w: 1.85, h: 0.01, fill: { color: COLORS.divider },
    });

    b.points.forEach((p, j) => {
      sl.addText([
        { text: "\u2022  ", options: { color: b.statusColor, bold: true, fontSize: 10 } },
        { text: p, options: { fontSize: 10 } },
      ], {
        x: x + 0.12, y: 2.4 + j * 0.58, w: 2.0, h: 0.52,
        fontFace: FONTS.body, color: COLORS.textDark,
        align: "left", valign: "top", lineSpacing: 13,
      });
    });
  });

  sl.addText(sourceText([
    { name: "\uB274\uB2C9", url: "https://newneek.co/@featuring/article/31467" },
    { name: "fashionbiz", url: "https://fashionbiz.co.kr/article/221204" },
  ]), { x: 0.5, y: 5.0, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 14: Korea Brand Performance
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("한국 시장 브랜드 성과", {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addText("크림(KREAM) 거래 기준 및 주요 브랜드 실적", {
    x: 0.7, y: 0.6, w: 8.6, h: 0.3,
    fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid,
  });

  const tableRows = [
    [
      { text: "브랜드", options: { bold: true, color: COLORS.white, fill: { color: COLORS.accent }, align: "center", fontSize: 11 } },
      { text: "성장률", options: { bold: true, color: COLORS.white, fill: { color: COLORS.accent }, align: "center", fontSize: 11 } },
      { text: "비고", options: { bold: true, color: COLORS.white, fill: { color: COLORS.accent }, align: "center", fontSize: 11 } },
    ],
    [
      { text: "아디다스", options: { bold: true, fontSize: 11, align: "center" } },
      { text: "906%", options: { color: COLORS.accent, bold: true, fontSize: 11, align: "center" } },
      { text: "2024년 5위 \u2192 2025년 3위", options: { fontSize: 10, align: "center" } },
    ],
    [
      { text: "아식스", options: { bold: true, fontSize: 11, align: "center" } },
      { text: "275%", options: { color: COLORS.accent, bold: true, fontSize: 11, align: "center" } },
      { text: "나이키에 이은 2위", options: { fontSize: 10, align: "center" } },
    ],
    [
      { text: "스케쳐스", options: { bold: true, fontSize: 11, align: "center" } },
      { text: "29%", options: { color: COLORS.accent, bold: true, fontSize: 11, align: "center" } },
      { text: "2024년 매출 3,200억원 (역대 최고)", options: { fontSize: 10, align: "center" } },
    ],
  ];

  sl.addTable(tableRows, {
    x: 0.5, y: 1.05, w: 9, colW: [2, 2, 5],
    rowH: [0.4, 0.4, 0.4, 0.4],
    border: { type: "solid", color: COLORS.divider, pt: 0.5 },
    fontFace: FONTS.body, color: COLORS.textDark, valign: "middle",
  });

  // Bottom left
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 0.5, y: 2.8, w: 4.3, h: 2.15, ...cardStyle() });
  sl.addText("연령별 구매 성장 (크림 기준)", {
    x: 0.75, y: 2.9, w: 3.8, h: 0.35,
    fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  const ageData = [
    { age: "30대 여성", growth: "거래량 274%, 거래액 226% 증가" },
    { age: "30대 남성", growth: "거래 166% 상승" },
    { age: "20대 여성", growth: "구매자 수 182%, 거래량 200% 성장" },
    { age: "20대 남성", growth: "구매자 수 114% 증가" },
  ];
  ageData.forEach((a, i) => {
    sl.addText(a.age, {
      x: 0.75, y: 3.35 + i * 0.38, w: 1.3, h: 0.32,
      fontSize: 11, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
    });
    sl.addText(a.growth, {
      x: 2.1, y: 3.35 + i * 0.38, w: 2.5, h: 0.32,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid,
    });
  });

  // Bottom right
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 5.2, y: 2.8, w: 4.3, h: 2.15, ...cardStyle() });
  sl.addText("액세서리 거래액 폭증 (크림)", {
    x: 5.45, y: 2.9, w: 3.8, h: 0.35,
    fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  sl.addChart(deck.charts.BAR, [
    { name: "거래액 증가율 (%)", labels: ["볼캡", "양말", "러닝화"], values: [1205, 659, 129] },
  ], {
    x: 5.4, y: 3.3, w: 3.9, h: 1.5,
    showValue: true, dataLabelPosition: "outEnd",
    dataLabelFontSize: 9, dataLabelColor: COLORS.textDark,
    dataLabelFormatCode: '#,##0"%"',
    chartColors: [COLORS.accent],
    barDir: "bar", barGrouping: "clustered",
    catAxisLabelColor: COLORS.textDark, catAxisLabelFontSize: 10,
    valAxisHidden: true, valGridLine: { style: "none" }, catGridLine: { style: "none" },
    plotArea: { fill: { color: COLORS.white } },
  });

  sl.addText(sourceText([
    { name: "fashionbiz", url: "https://fashionbiz.co.kr/article/221204" },
    { name: "\uC11C\uC6B8\uACBD\uC81CTV", url: "https://www.sentv.co.kr/article/view/sentv202601220089" },
  ]), { x: 0.5, y: 5.1, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 15: Section Divider — 한국 러닝 패션
// =====================================================
addSectionDivider("05", "한국 러닝 패션 트렌드", "러닝코어: 머리부터 발끝까지 세팅하고 뛴다");

// =====================================================
// SLIDE 16: Korea Running Fashion
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("러닝코어: 패션이 된 러닝", {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });
  sl.addText("운동을 넘어 감각적 패션까지, 러닝 라이프스타일의 진화", {
    x: 0.7, y: 0.6, w: 8.6, h: 0.3,
    fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid,
  });

  // Left: fashion brands
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 0.4, y: 1.0, w: 4.5, h: 3.75, ...cardStyle() });
  sl.addText("러닝웨어 브랜드 성과", {
    x: 0.65, y: 1.1, w: 4, h: 0.4,
    fontSize: 15, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  const fashionBrands = [
    { brand: "안다르", data: "2025 2Q 매출 891억원 (+33%)", sub: "영업이익 133억원, 역대 최대" },
    { brand: "젝시믹스 RX", data: "러닝 컬렉션 매출 100억원+", sub: "출시 1년 만에 달성" },
    { brand: "지그재그", data: "러닝 바람막이 거래액 +513%", sub: "검색량 +1,664%" },
    { brand: "에이블리 4910", data: "러닝 매출 9.7배 증가", sub: "주문 수 7배 증가 (남성 플랫폼)" },
    { brand: "코오롱FnC", data: "러닝 관련 매출 +145%", sub: "러닝웨어 매출 +30%" },
  ];
  fashionBrands.forEach((fb, i) => {
    const y = 1.6 + i * 0.58;
    sl.addText(fb.brand, {
      x: 0.65, y: y, w: 1.5, h: 0.26,
      fontSize: 11, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
    });
    sl.addText(fb.data, {
      x: 2.15, y: y, w: 2.6, h: 0.26,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.accent, bold: true,
    });
    sl.addText(fb.sub, {
      x: 2.15, y: y + 0.24, w: 2.6, h: 0.22,
      fontSize: 9, fontFace: FONTS.body, color: COLORS.textMid,
    });
  });

  // Right: runcore concept
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 5.1, y: 1.0, w: 4.5, h: 3.75, ...cardStyle() });
  sl.addText("러닝코어 트렌드란?", {
    x: 5.35, y: 1.1, w: 4, h: 0.4,
    fontSize: 15, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
  });

  const runcoreItems = [
    "러닝을 위한 전신 스타일링 문화",
    "기능성과 패션성을 동시에 추구",
    "바람막이, 레깅스, UV차단 의류 등 카테고리 세분화",
    "볼캡, 양말, 고글 등 액세서리까지 풀 코디",
    "인스타그램 인증 문화와 결합한 '보이는 러닝' 확산",
    "러닝 인플루언서를 통한 자연스러운 브랜드 노출",
  ];
  runcoreItems.forEach((item, i) => {
    sl.addText([
      { text: "\u2022  ", options: { color: COLORS.accent, bold: true } },
      { text: item, options: {} },
    ], {
      x: 5.35, y: 1.6 + i * 0.48, w: 4.05, h: 0.43,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.textDark,
      align: "left", valign: "top", lineSpacing: 13,
    });
  });

  sl.addText(sourceText([
    { name: "\uC11C\uC6B8\uACBD\uC81CTV", url: "https://www.sentv.co.kr/article/view/sentv202601220089" },
    { name: "fashionbiz", url: "https://fashionbiz.co.kr/article/221204" },
    { name: "ELLE", url: "https://www.elle.co.kr/article/1881611" },
  ]), { x: 0.5, y: 4.95, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 17: Section Divider — 시사점
// =====================================================
addSectionDivider("06", "시사점 및 전망", "비즈니스 기회와 미래 방향");

// =====================================================
// SLIDE 18: Implications — 3 pillars (same accent color)
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("러닝 시장의 비즈니스 기회", {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });

  const pillars = [
    {
      title: "커뮤니티 중심 전략",
      items: [
        "러닝 크루/브랜드 협업 이벤트 확대",
        "Strava 클럽 기반 챌린지/캠페인",
        "온/오프라인 동시 소구 전략 설계",
        "인플루언서 활용 커뮤니티 구축",
      ],
    },
    {
      title: "제품/기술 혁신",
      items: [
        "AI 코칭/웨어러블 연동 서비스",
        "지속가능 소재, 순환 디자인 도입",
        "여성 전용 퍼포먼스 기어 확대",
        "신발/의류/액세서리 기어 에코시스템",
      ],
    },
    {
      title: "시장 확장 기회",
      items: [
        "아시아태평양 시장 최고 성장률",
        "30~40대 신규 소비층 적극 공략",
        "러닝 패션/라이프스타일 카테고리 확대",
        "초보자/가족 대상 진입 장벽 낮추기",
      ],
    },
  ];

  pillars.forEach((p, i) => {
    const x = 0.3 + i * 3.2;
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: x, y: 0.8, w: 3, h: 4.1, ...cardStyle() });

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: x + 0.25, y: 1.0, w: 2.5, h: 0.4,
      fill: { color: COLORS.accent }, rectRadius: 0.08,
    });
    sl.addText(p.title, {
      x: x + 0.25, y: 1.0, w: 2.5, h: 0.4,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.white, bold: true,
      align: "center", valign: "middle",
    });

    p.items.forEach((item, j) => {
      sl.addText([
        { text: "\u2022  ", options: { color: COLORS.accent, bold: true } },
        { text: item, options: {} },
      ], {
        x: x + 0.2, y: 1.6 + j * 0.6, w: 2.6, h: 0.55,
        fontSize: 10.5, fontFace: FONTS.body, color: COLORS.textDark,
        align: "left", valign: "top", lineSpacing: 14,
      });
    });
  });
})();

// =====================================================
// SLIDE 19: Future Outlook (simplified text)
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg };

  sl.addText("러닝 문화의 미래 전망", {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark, bold: true,
  });

  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, { x: 0.4, y: 0.8, w: 9.2, h: 3.95, ...cardStyle() });

  const outlooks = [
    {
      title: "운동에서 라이프스타일로",
      desc: "러닝은 단순한 운동이 아닌, 사회적 정체성과 커뮤니티를 형성하는 라이프스타일로 진화. '피트니스는 취미가 아니라 문화'가 되었다.",
    },
    {
      title: "기술과 감성의 융합",
      desc: "AI 코칭, HRV 기반 트레이닝, 스마트 웨어러블 등 기술 혁신과 동시에 커뮤니티/소셜미디어를 통한 감성적 연결이 핵심 가치로 부상.",
    },
    {
      title: "포용과 다양성의 확대",
      desc: "Slow Runner 무브먼트, 가족 참여형 이벤트, 여성 전용 기어 확대로 러닝의 문턱이 낮아지며 전 세대가 즐기는 보편적 스포츠로 성장.",
    },
    {
      title: "한국 시장의 기회",
      desc: "러닝 인구 1,000만 시대, 운동화 시장 4조원 돌파. 한국은 아시아 러닝 허브로 부상하며 패션/IT/관광 등 산업 융합이 가속화.",
    },
  ];

  outlooks.forEach((o, i) => {
    const y = 0.95 + i * 0.88;
    sl.addText(o.title, {
      x: 0.7, y: y, w: 8.5, h: 0.35,
      fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent, bold: true,
    });
    sl.addText(o.desc, {
      x: 0.7, y: y + 0.32, w: 8.5, h: 0.52,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.textDark, lineSpacing: 14,
    });
  });

  sl.addText(sourceText([
    { name: "Strava Business", url: "https://business.strava.com/resources/year-in-sport-brands-2025" },
    { name: "Redtorch", url: "https://redtorch.sport/insights/sportonsocial-global-running-culture-2025-key-findings/" },
    { name: "\uB9E4\uC77C\uACBD\uC81C", url: "https://www.mk.co.kr/news/economy/11412106" },
  ]), { x: 0.5, y: 4.95, w: 9, h: 0.3 });
})();

// =====================================================
// SLIDE 20: Thank you
// =====================================================
(() => {
  const sl = deck.addSlide();
  sl.background = { color: COLORS.accent };

  sl.addText("감사합니다", {
    x: 0.8, y: 1.8, w: 8.4, h: 1,
    fontSize: 40, fontFace: FONTS.heading, color: COLORS.white, bold: true,
    align: "center", valign: "middle",
  });
  sl.addText("러닝 문화 트렌드 리포트 2026", {
    x: 0.8, y: 2.9, w: 8.4, h: 0.5,
    fontSize: 16, fontFace: FONTS.body, color: COLORS.white, align: "center",
  });

  sl.addText(sourceText([
    { name: "\uB9E4\uC77C\uACBD\uC81C", url: "https://www.mk.co.kr/news/economy/11412106" },
    { name: "\uC11C\uC6B8\uACBD\uC81CTV", url: "https://www.sentv.co.kr/article/view/sentv202601220089" },
    { name: "Strava", url: "https://business.strava.com/resources/year-in-sport-brands-2025" },
    { name: "Redtorch", url: "https://redtorch.sport/insights/sportonsocial-global-running-culture-2025-key-findings/" },
    { name: "Fit2Run", url: "https://www.fit2run.com/blogs/news/running-trends-2025" },
    { name: "Custom Market Insights", url: "https://www.custommarketinsights.com/report/running-shoe-market/" },
  ]), { x: 0.5, y: 4.2, w: 9, h: 0.3 });
})();

// =====================================================
// SAVE
// =====================================================
(async () => {
  await deck.writeFile({ fileName: "/home/user/workspace/running_culture_report_v2.pptx" });
  console.log("PPTX v2 created successfully!");
})();