/**
 * PptxGenJS Design Presets - 5 Types
 * File: ~/.claude/skills/slide-pptx/references/design_presets.js
 */

const pptxgen = require("pptxgenjs");

// =====================================================
// SHARED HELPERS
// =====================================================

/**
 * 12-column grid system helper.
 * Returns array of { x, w } for n equal columns.
 * @param {number} n - number of columns (1~12)
 * @param {object} opts - { margin: 0.5, gap: 0.2 }
 */
function gridColumns(n, opts = {}) {
  const margin = opts.margin ?? 0.5;
  const gap = opts.gap ?? 0.2;
  const totalW = 10 - margin * 2;
  const colW = (totalW - gap * (n - 1)) / n;
  return Array.from({ length: n }, (_, i) => ({
    x: margin + i * (colW + gap),
    w: colW
  }));
}

/**
 * Common process flow diagram (horizontal boxes with arrows).
 * Works with any preset's COLORS.
 */
function addProcessFlow(slide, pres, steps, options = {}) {
  const colors = options.colors || {};
  const primary = colors.primary || "3B82F6";
  const white = colors.white || "FFFFFF";
  const textMid = colors.textMid || "475569";
  const y = options.y ?? 2.0;
  const h = options.h ?? 1.2;
  const cols = gridColumns(steps.length, { margin: options.margin ?? 0.8, gap: 0.3 });

  steps.forEach((step, i) => {
    const c = cols[i];
    slide.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: c.x, y, w: c.w, h,
      fill: { color: primary }, rectRadius: 0.1
    });
    slide.addText(step, {
      x: c.x, y, w: c.w, h,
      fontSize: 12, bold: true, color: white, align: "center", valign: "middle"
    });
    // arrow between boxes
    if (i < steps.length - 1) {
      const arrowX = c.x + c.w;
      slide.addText("→", {
        x: arrowX, y, w: 0.3, h,
        fontSize: 18, color: textMid, align: "center", valign: "middle"
      });
    }
  });
}

/**
 * Common funnel diagram (stacked rectangles narrowing down).
 * Works with any preset's COLORS.
 */
function addFunnelDiagram(slide, pres, stages, options = {}) {
  const colors = options.colors || {};
  const accent = colors.accent || "3B82F6";
  const white = colors.white || "FFFFFF";
  const x = options.x ?? 2;
  const y = options.y ?? 1.2;
  const w = options.w ?? 6;
  const h = options.h ?? 3.5;
  const rowH = h / stages.length;

  stages.forEach((s, i) => {
    const width = w * (1 - i * 0.15);
    const offsetX = (w - width) / 2;
    slide.addShape(pres.shapes.RECTANGLE, {
      x: x + offsetX, y: y + i * rowH,
      w: width, h: rowH * 0.8,
      fill: { color: accent, transparency: i * 20 }
    });
    slide.addText(s, {
      x: x + offsetX, y: y + i * rowH,
      w: width, h: rowH * 0.8,
      fontSize: 12, color: white, align: "center", valign: "middle"
    });
  });
}

/**
 * Common timeline diagram (horizontal line with labeled dots).
 * Works with any preset's COLORS.
 */
function addTimelineDiagram(slide, pres, events, options = {}) {
  const colors = options.colors || {};
  const primary = colors.primary || "059669";
  const textDark = colors.textDark || "1E293B";
  const x = options.x ?? 1;
  const y = options.y ?? 2.5;
  const w = options.w ?? 8;

  slide.addShape(pres.shapes.LINE, {
    x, y: y + 0.2, w, h: 0,
    line: { color: primary, width: 2 }
  });
  events.forEach((ev, i) => {
    const stepX = x + i * (w / (events.length - 1));
    slide.addShape(pres.shapes.OVAL, {
      x: stepX - 0.1, y: y + 0.1, w: 0.2, h: 0.2,
      fill: { color: primary }
    });
    slide.addText(ev, {
      x: stepX - 0.5, y: y + 0.4, w: 1, h: 0.4,
      fontSize: 10, align: "center", color: textDark
    });
  });
}

/**
 * Chart theme helper — auto-extracts chart colors from preset COLORS
 * and returns PptxGenJS-compatible chart options.
 * @param {object} preset - one of the 5 presets
 * @param {string} chartType - "bar"|"line"|"pie"|"doughnut"|"area"
 */
function createChartOptions(preset, chartType = "bar") {
  const C = preset.COLORS;
  // Collect chart-specific colors, then fall back to accent/primary/secondary
  const chartColors = [
    C.chart1, C.chart2, C.chart3, C.chart4, C.chart5,
    C.accent, C.primary, C.secondary, C.positive, C.warning, C.success
  ].filter(Boolean);
  // Deduplicate while preserving order
  const palette = [...new Set(chartColors)];

  const gridColor = C.grid || C.divider || "E2E8F0";
  const axisColor = C.textMid || "475569";
  const bgColor = C.bg || "FFFFFF";

  const base = {
    chartColors: palette,
    showLegend: true,
    legendFontFace: preset.FONTS.body,
    legendFontSize: 9,
    legendColor: axisColor,
    showTitle: false,
    plotArea: { fill: { color: bgColor, transparency: chartType === "pie" ? 100 : 0 } }
  };

  // Axis styling for non-pie charts
  if (chartType !== "pie" && chartType !== "doughnut") {
    Object.assign(base, {
      catAxisLabelColor: axisColor,
      catAxisLabelFontFace: preset.FONTS.body,
      catAxisLabelFontSize: 9,
      valAxisLabelColor: axisColor,
      valAxisLabelFontFace: preset.FONTS.body,
      valAxisLabelFontSize: 9,
      catGridLine: { color: gridColor, width: 0.5 },
      valGridLine: { color: gridColor, width: 0.5 }
    });
  }

  return base;
}

// =====================================================
// 1. consulting-deck: Dark Navy, Data-driven
// =====================================================
const consultingDeck = {
  COLORS: {
    primary: "0F172A",
    secondary: "384455",
    accent: "3B82F6",
    white: "FFFFFF",
    bg: "F8FAFC",
    textDark: "1E293B",
    textMid: "475569",
    textLight: "94A3B8",
    chart1: "3B82F6",
    chart2: "10B981",
    chart3: "F59E0B",
    divider: "E2E8F0"
  },
  FONTS: {
    heading: "Pretendard",
    body: "Pretendard"
  },
  cardStyle: (extra = {}) => ({
    fill: { color: "FFFFFF" },
    shadow: { type: "outer", color: "000000", blur: 4, offset: 2, opacity: 0.05 },
    rectRadius: 0.1,
    ...extra
  }),
  sourceText: (sources) => {
    return sources.map((s, i) => ({
      text: s.name + (i < sources.length - 1 ? ", " : ""),
      options: { fontSize: 8, color: "94A3B8", hyperlink: { url: s.url } }
    }));
  },
  addFunnel: (slide, x, y, w, h, stages) => {
    addFunnelDiagram(slide, slide.parent, stages, {
      x, y, w, h, colors: consultingDeck.COLORS
    });
  }
};

// =====================================================
// 2. startup-pitch: Story-driven, Gradient accents
// =====================================================
const startupPitch = {
  COLORS: {
    primary: "6366F1",
    secondary: "EC4899",
    accent: "8B5CF6",
    white: "FFFFFF",
    bg: "FFFFFF",
    textDark: "0F172A",
    textMid: "4B5563",
    textLight: "9CA3AF",
    hero: "F5F3FF",
    success: "10B981",
    warning: "F59E0B"
  },
  FONTS: {
    heading: "Pretendard",
    body: "Pretendard"
  },
  cardStyle: (extra = {}) => ({
    fill: { color: "FFFFFF" },
    shadow: { type: "outer", color: "6366F1", blur: 10, offset: 4, opacity: 0.1 },
    rectRadius: 0.2,
    ...extra
  }),
  sourceText: (sources) => {
    return sources.map(s => ({ text: s.name, options: { fontSize: 8, color: "9CA3AF" } }));
  },
  addHeroNumber: (slide, x, y, num, label) => {
    slide.addText(num, {
      x, y, w: 2, h: 0.8,
      fontSize: 48, bold: true, color: startupPitch.COLORS.primary, align: "center"
    });
    slide.addText(label, {
      x, y: y + 0.7, w: 2, h: 0.3,
      fontSize: 14, color: startupPitch.COLORS.textMid, align: "center"
    });
  }
};

// =====================================================
// 3. education: Icon grid, Timeline
// =====================================================
const education = {
  COLORS: {
    primary: "059669",
    secondary: "3B82F6",
    accent: "F59E0B",
    white: "FFFFFF",
    bg: "F0FDF4",
    textDark: "064E3B",
    textMid: "065F46",
    textLight: "6EE7B7",
    step1: "D1FAE5",
    step2: "A7F3D0",
    step3: "6EE7B7"
  },
  FONTS: {
    heading: "Pretendard",
    body: "Pretendard"
  },
  cardStyle: (extra = {}) => ({
    fill: { color: "FFFFFF" },
    line: { color: "D1FAE5", width: 1 },
    rectRadius: 0.15,
    ...extra
  }),
  sourceText: (sources) => sources.map(s => ({ text: s.name, options: { fontSize: 7, color: "059669" } })),
  addTimeline: (slide, x, y, w, steps) => {
    addTimelineDiagram(slide, slide.parent, steps, {
      x, y, w, colors: education.COLORS
    });
  }
};

// =====================================================
// 4. corporate-report: KPI Dashboard, Multi-charts
// =====================================================
const corporateReport = {
  COLORS: {
    primary: "1E3A8A",
    secondary: "1E40AF",
    accent: "1D4ED8",
    white: "FFFFFF",
    bg: "F1F5F9",
    textDark: "0F172A",
    textMid: "334155",
    textLight: "64748B",
    positive: "059669",
    negative: "DC2626",
    grid: "CBD5E1"
  },
  FONTS: {
    heading: "Pretendard",
    body: "Pretendard"
  },
  cardStyle: (extra = {}) => ({
    fill: { color: "FFFFFF" },
    line: { color: "E2E8F0", width: 0.5 },
    ...extra
  }),
  sourceText: (sources) => sources.map(s => ({ text: s.name, options: { fontSize: 8, color: "64748B" } })),
  addKPICard: (slide, x, y, w, h, title, value, change) => {
    slide.addShape(slide.parent.shapes.RECTANGLE, { x, y, w, h, ...corporateReport.cardStyle() });
    slide.addText(title, { x: x + 0.1, y: y + 0.1, w: w - 0.2, h: 0.3, fontSize: 11, color: corporateReport.COLORS.textMid });
    slide.addText(value, { x: x + 0.1, y: y + 0.4, w: w - 0.2, h: 0.5, fontSize: 24, bold: true, color: corporateReport.COLORS.primary });
    slide.addText(change, { x: x + 0.1, y: y + 0.9, w: w - 0.2, h: 0.3, fontSize: 10, color: change.includes("+") ? corporateReport.COLORS.positive : corporateReport.COLORS.negative });
  }
};

// =====================================================
// 5. creative: Minimal, Bento Grid
// =====================================================
const creative = {
  COLORS: {
    primary: "000000",
    secondary: "222222",
    accent: "FF3E00",
    white: "FFFFFF",
    bg: "FFFFFF",
    textDark: "000000",
    textMid: "444444",
    textLight: "999999",
    muted: "F5F5F5"
  },
  FONTS: {
    heading: "Pretendard",
    body: "Pretendard"
  },
  cardStyle: (extra = {}) => ({
    fill: { color: "F5F5F5" },
    rectRadius: 0.05,
    ...extra
  }),
  sourceText: (sources) => sources.map(s => ({ text: s.name, options: { fontSize: 7, color: "999999" } })),
  addBentoBox: (slide, x, y, w, h, title, color) => {
    slide.addShape(slide.parent.shapes.RECTANGLE, { x, y, w, h, fill: { color: color || creative.COLORS.muted }, rectRadius: 0.05 });
    if (title) {
      slide.addText(title, { x: x + 0.1, y: y + h - 0.4, w: w - 0.2, h: 0.3, fontSize: 12, bold: true, color: creative.COLORS.primary });
    }
  }
};

// =====================================================
// SAMPLE SLIDE GENERATOR (uses gridColumns)
// =====================================================
function generateSamples(deck, preset, name) {
  // 1. Cover
  let sl1 = deck.addSlide();
  sl1.background = { color: preset.COLORS.primary };
  sl1.addText(name.toUpperCase() + " PRESET", {
    x: 1, y: 2, w: 8, h: 1, fontSize: 44, bold: true, color: preset.COLORS.white, align: "center"
  });
  sl1.addText("Design System & Layout Showcase", {
    x: 1, y: 3, w: 8, h: 0.5, fontSize: 18, color: preset.COLORS.white, align: "center", transparency: 30
  });

  // 2. Data/KPI — uses gridColumns for 3-column layout
  let sl2 = deck.addSlide();
  sl2.background = { color: preset.COLORS.bg };
  sl2.addText("Market Analysis", { x: 0.5, y: 0.3, w: 5, h: 0.5, fontSize: 24, bold: true, color: preset.COLORS.textDark });
  const cols3 = gridColumns(3);

  if (preset === corporateReport) {
    preset.addKPICard(sl2, cols3[0].x, 1.0, cols3[0].w, 1.5, "Revenue", "$1.2M", "+12.5%");
    preset.addKPICard(sl2, cols3[1].x, 1.0, cols3[1].w, 1.5, "Users", "45.2K", "+5.2%");
    preset.addKPICard(sl2, cols3[2].x, 1.0, cols3[2].w, 1.5, "Conversion", "3.8%", "-0.4%");
  } else if (preset === startupPitch) {
    preset.addHeroNumber(sl2, cols3[0].x, 1.5, "10X", "Growth Potential");
    preset.addHeroNumber(sl2, cols3[1].x, 1.5, "85%", "Market Share");
    preset.addHeroNumber(sl2, cols3[2].x, 1.5, "2M+", "Active Users");
  } else {
    sl2.addShape(deck.shapes.RECTANGLE, { x: 0.5, y: 1.0, w: 9, h: 3.5, ...preset.cardStyle() });
    sl2.addText("Key Metrics & Strategic Insights", { x: 1, y: 1.5, w: 8, h: 2, fontSize: 14, color: preset.COLORS.textMid });
  }

  // 3. Diagram — uses common helpers
  let sl3 = deck.addSlide();
  sl3.background = { color: preset.COLORS.bg };
  sl3.addText("Process & Methodology", { x: 0.5, y: 0.3, w: 5, h: 0.5, fontSize: 24, bold: true, color: preset.COLORS.textDark });

  if (preset === consultingDeck) {
    preset.addFunnel(sl3, 2, 1.2, 6, 3.5, ["Awareness", "Interest", "Decision", "Action"]);
  } else if (preset === education) {
    preset.addTimeline(sl3, 1, 2.5, 8, ["Phase 1", "Phase 2", "Phase 3", "Final"]);
  } else if (preset === creative) {
    const cols2 = gridColumns(2, { gap: 0.3 });
    preset.addBentoBox(sl3, cols2[0].x, 1.0, cols2[0].w, 3.5, "Visual Asset");
    preset.addBentoBox(sl3, cols2[1].x, 1.0, cols2[1].w, 1.6, "Headline", creative.COLORS.accent);
    preset.addBentoBox(sl3, cols2[1].x, 2.8, cols2[1].w, 1.7, "Description");
  } else {
    addProcessFlow(sl3, deck, ["Research", "Plan", "Execute", "Review"], { colors: preset.COLORS });
  }
}

// =====================================================
// LAYOUT FUNCTIONS (10종)
// =====================================================

/**
 * KPI Cards — 2/3/4열 핵심 수치 카드
 * data: [{value, label, sub?, color?}]
 * opts: {colors, fonts, y=1.3, area={x:0.7,w:8.6}, cardH=2.8, gap=0.3}
 */
function addKPICards(slide, deck, data, opts = {}) {
  const colors = opts.colors || {};
  const fonts  = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const y      = opts.y      ?? 1.3;
  const area   = opts.area   || { x: 0.7, w: 8.6 };
  const cardH  = opts.cardH  ?? 2.8;
  const gap    = opts.gap    ?? 0.3;
  const n      = data.length;
  const cardW  = (area.w - gap * (n - 1)) / n;
  const bg      = colors.card    || colors.white || "FFFFFF";
  const accent  = colors.accent  || "3B82F6";
  const textDark = colors.textDark || "1E293B";
  const textMid  = colors.textMid  || "475569";

  data.forEach((kpi, i) => {
    const x = area.x + i * (cardW + gap);
    const barColor = kpi.color || accent;
    slide.addShape(deck.shapes.RECTANGLE, {
      x, y, w: cardW, h: cardH,
      fill: { color: bg },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.06 },
      rectRadius: 0.12,
    });
    slide.addShape(deck.shapes.RECTANGLE, {
      x, y, w: cardW, h: 0.06, fill: { color: barColor },
    });
    slide.addText(kpi.value, {
      x, y: y + 0.5, w: cardW, h: 1.0,
      fontSize: 38, fontFace: fonts.heading, color: barColor, bold: true,
      align: "center", valign: "middle", shrinkText: true,
    });
    slide.addText(kpi.label, {
      x, y: y + 1.5, w: cardW, h: 0.45,
      fontSize: 14, fontFace: fonts.heading, color: textDark, bold: true,
      align: "center", shrinkText: true,
    });
    if (kpi.sub) {
      slide.addText(kpi.sub, {
        x, y: y + 1.95, w: cardW, h: 0.35,
        fontSize: 11, fontFace: fonts.body, color: textMid,
        align: "center", shrinkText: true,
      });
    }
  });
}

/**
 * Stat Bar — 수평 통계 수치 나열 (5개+ 수치 표시)
 * data: [{label, value, pct?}]  pct: 0-100 (진행 바 표시용)
 * opts: {colors, fonts, y=1.5, area, variant="horizontal"}
 */
function addStatBar(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const y        = opts.y      ?? 1.5;
  const area     = opts.area   || { x: 0.7, w: 8.6 };
  const accent   = colors.accent   || "3B82F6";
  const textDark = colors.textDark || "1E293B";
  const textMid  = colors.textMid  || "475569";
  const divider  = colors.divider  || "E2E8F0";

  const n    = data.length;
  const itemW = area.w / n;
  data.forEach((item, i) => {
    const x = area.x + i * itemW;
    if (i > 0) {
      slide.addShape(deck.shapes.RECTANGLE, {
        x, y, w: 0.01, h: 2.5, fill: { color: divider },
      });
    }
    slide.addText(item.value, {
      x: x + 0.15, y: y + 0.2, w: itemW - 0.3, h: 0.9,
      fontSize: 30, fontFace: fonts.heading, color: accent, bold: true,
      align: "center", shrinkText: true,
    });
    slide.addText(item.label, {
      x: x + 0.15, y: y + 1.15, w: itemW - 0.3, h: 0.4,
      fontSize: 13, fontFace: fonts.heading, color: textDark, bold: true,
      align: "center", shrinkText: true,
    });
    if (item.pct !== undefined) {
      const barW = (itemW - 0.6) * (item.pct / 100);
      slide.addShape(deck.shapes.RECTANGLE, {
        x: x + 0.3, y: y + 1.65, w: itemW - 0.6, h: 0.1,
        fill: { color: divider },
      });
      slide.addShape(deck.shapes.RECTANGLE, {
        x: x + 0.3, y: y + 1.65, w: Math.max(barW, 0.05), h: 0.1,
        fill: { color: accent },
      });
    }
  });
}

/**
 * Comparison Columns — 좌우 또는 상하 비교
 * data: {left: {title, value?, items:[]}, right: {title, value?, items:[]}}
 * opts: {colors, fonts, y=1.2, variant="side-by-side"}
 */
function addComparisonColumns(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const y        = opts.y      ?? 1.2;
  const h        = opts.h      ?? 3.4;
  const gap      = 0.3;
  const colW     = (8.6 - gap) / 2;
  const bg       = colors.card    || "FFFFFF";
  const accent   = colors.accent  || "3B82F6";
  const sage     = colors.sage    || colors.secondary || "A7BEAE";
  const textDark = colors.textDark || "1E293B";
  const textMid  = colors.textMid  || "475569";

  [[data.left, 0.7, accent], [data.right, 0.7 + colW + gap, sage]].forEach(([col, x, barColor]) => {
    slide.addShape(deck.shapes.RECTANGLE, {
      x, y, w: colW, h,
      fill: { color: bg },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.06 },
      rectRadius: 0.12,
    });
    slide.addShape(deck.shapes.RECTANGLE, {
      x, y, w: 0.07, h, fill: { color: barColor },
    });
    slide.addText(col.title, {
      x: x + 0.25, y: y + 0.15, w: colW - 0.35, h: 0.4,
      fontSize: 17, fontFace: fonts.heading, color: textDark, bold: true,
    });
    if (col.value) {
      slide.addText(col.value, {
        x: x + 0.25, y: y + 0.6, w: colW - 0.35, h: 0.75,
        fontSize: 32, fontFace: fonts.heading, color: barColor, bold: true, shrinkText: true,
      });
    }
    if (col.items && col.items.length) {
      slide.addText(
        col.items.map((txt, idx) => ({
          text: txt,
          options: { bullet: true, breakLine: idx < col.items.length - 1, fontSize: 12, color: textMid, fontFace: fonts.body },
        })),
        { x: x + 0.25, y: y + (col.value ? 1.45 : 0.65), w: colW - 0.35, h: h - (col.value ? 1.55 : 0.75), paraSpaceAfter: 8, valign: "top" }
      );
    }
  });
}

/**
 * Big Number Callout — 왼쪽 큰 숫자 카드 + 오른쪽 차트/설명
 * data: {stat, unit?, label, bodyText?, chartData?}
 * chartData: PptxGenJS BAR/LINE 데이터 배열 (있으면 오른쪽에 차트)
 * opts: {colors, fonts, y=1.3, variant="left"}
 */
function addBigNumberCallout(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const y        = opts.y      ?? 1.3;
  const h        = opts.h      ?? 3.2;
  const accent   = colors.accent   || "3B82F6";
  const white    = colors.white    || "FFFFFF";
  const textMid  = colors.textMid  || "475569";

  const leftW = 3.5;
  const rightX = 0.7 + leftW + 0.3;
  const rightW = 5.0;

  slide.addShape(deck.shapes.RECTANGLE, {
    x: 0.7, y, w: leftW, h,
    fill: { color: accent },
    shadow: { type: "outer", color: "1E293B", blur: 8, offset: 3, angle: 150, opacity: 0.1 },
    rectRadius: 0.15,
  });
  slide.addText(data.stat + (data.unit || ""), {
    x: 0.7, y: y + 0.4, w: leftW, h: 1.1,
    fontSize: 48, fontFace: fonts.heading, color: white, bold: true, align: "center", shrinkText: true,
  });
  slide.addText(data.label, {
    x: 0.7, y: y + 1.55, w: leftW, h: 0.4,
    fontSize: 15, fontFace: fonts.heading, color: "EDCAC5", align: "center", shrinkText: true,
  });
  if (data.bodyText) {
    slide.addText(data.bodyText, {
      x: 0.9, y: y + 2.05, w: leftW - 0.4, h: h - 2.2,
      fontSize: 12, fontFace: fonts.body, color: "F5D5D0", align: "center", shrinkText: true,
    });
  }

  if (data.chartData) {
    slide.addChart(deck.charts.LINE, data.chartData, {
      x: rightX, y, w: rightW, h,
      lineSize: 3, lineSmooth: true,
      chartColors: [accent],
      showValue: true, dataLabelPosition: "t", dataLabelFontSize: 9,
      valGridLine: { color: colors.divider || "E2E8F0", size: 0.5 },
      catGridLine: { style: "none" },
      catAxisLabelColor: textMid, valAxisLabelColor: textMid,
      showLegend: false,
    });
  }
}

/**
 * Half Bleed — 어두운 패널 + 밝은 패널 반반 분할
 * data: {dark: {title, stats:[{value, label}]}, light?: {note?}}
 * opts: {colors, fonts, variant="left-dark", splitX=5.0}
 */
function addHalfBleed(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const variant  = opts.variant || "left-dark";
  const splitX   = opts.splitX  ?? 5.0;
  const accent   = colors.accent    || "3B82F6";
  const darkBg   = colors.textDark  || "1E293B";
  const white    = colors.white     || "FFFFFF";
  const h        = 5.625;

  const isLeftDark = variant === "left-dark";
  const dX = isLeftDark ? 0 : splitX;
  const dW = isLeftDark ? splitX : 10 - splitX;

  slide.addShape(deck.shapes.RECTANGLE, {
    x: dX, y: 0, w: dW, h, fill: { color: darkBg },
  });
  slide.addShape(deck.shapes.OVAL, {
    x: dX + dW * 0.3, y: 0.5, w: dW * 0.7, h: dW * 0.7,
    fill: { color: accent, transparency: 15 },
  });

  const d = data.dark || {};
  slide.addText(d.title || "", {
    x: dX + 0.5, y: 0.5, w: dW - 0.7, h: 0.8,
    fontSize: 22, fontFace: fonts.heading, color: white, bold: true,
  });
  (d.stats || []).forEach((stat, i) => {
    const sy = 1.8 + i * 0.9;
    slide.addShape(deck.shapes.RECTANGLE, {
      x: dX + 0.5, y: sy, w: dW - 1, h: 0.75,
      fill: { color: accent, transparency: 65 }, rectRadius: 0.08,
    });
    slide.addText(stat.value || "", {
      x: dX + 0.6, y: sy, w: dW - 1.2, h: 0.38,
      fontSize: 18, fontFace: fonts.heading, color: colors.accentLight || "EDCAC5", bold: true,
    });
    slide.addText(stat.label || "", {
      x: dX + 0.6, y: sy + 0.35, w: dW - 1.2, h: 0.35,
      fontSize: 11, fontFace: fonts.body, color: "C4A69E",
    });
  });
}

/**
 * Quote Highlight — 인용/핵심 메시지 강조
 * data: {quote, author?, source?}
 * opts: {colors, fonts, y=1.5, variant="centered"}
 */
function addQuoteHighlight(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const variant  = opts.variant || "centered";
  const y        = opts.y      ?? 1.5;
  const accent   = colors.accent   || "3B82F6";
  const bg       = colors.secondary || colors.card || "F1F5F9";
  const textDark = colors.textDark || "1E293B";
  const textMid  = colors.textMid  || "475569";

  if (variant === "centered") {
    slide.addShape(deck.shapes.RECTANGLE, {
      x: 0.7, y, w: 8.6, h: 2.8,
      fill: { color: bg }, rectRadius: 0.2,
    });
    slide.addText("\u201C", {
      x: 0.9, y: y + 0.1, w: 1, h: 1,
      fontSize: 72, fontFace: fonts.heading, color: accent, bold: true, opacity: 0.3,
    });
    slide.addText(data.quote, {
      x: 1.5, y: y + 0.4, w: 6.6, h: 1.6,
      fontSize: 18, fontFace: fonts.heading, color: textDark, bold: true,
      align: "center", valign: "middle", shrinkText: true,
    });
    if (data.author || data.source) {
      slide.addText((data.author || "") + (data.source ? "  |  " + data.source : ""), {
        x: 0.9, y: y + 2.2, w: 8.2, h: 0.35,
        fontSize: 11, fontFace: fonts.body, color: textMid, align: "center",
      });
    }
  } else if (variant === "left-bar") {
    slide.addShape(deck.shapes.RECTANGLE, {
      x: 0.7, y, w: 0.1, h: 2.5, fill: { color: accent },
    });
    slide.addText(data.quote, {
      x: 1.1, y, w: 8.2, h: 2.0,
      fontSize: 20, fontFace: fonts.heading, color: textDark, bold: true,
      align: "left", valign: "middle", shrinkText: true,
    });
    if (data.author || data.source) {
      slide.addText((data.author || "") + (data.source ? "  |  " + data.source : ""), {
        x: 1.1, y: y + 2.1, w: 8.2, h: 0.3,
        fontSize: 11, fontFace: fonts.body, color: textMid,
      });
    }
  }
}

/**
 * Icon Grid — 아이콘(또는 번호) + 제목 + 설명 그리드
 * data: [{icon?, title, desc}]  icon: base64 PNG string or null (번호 사용)
 * opts: {colors, fonts, y=1.2, variant="2x2"}
 * variant: "2x2" | "2x3" | "3x3"
 */
function addIconGrid(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const variant  = opts.variant || "2x2";
  const y        = opts.y      ?? 1.2;
  const accent   = colors.accent   || "3B82F6";
  const bg       = colors.card     || "FFFFFF";
  const textDark = colors.textDark || "1E293B";
  const textMid  = colors.textMid  || "475569";

  const colsMap = { "2x2": 2, "2x3": 3, "3x3": 3 };
  const cols = colsMap[variant] || 2;
  const rows = Math.ceil(data.length / cols);
  const margin  = 0.7;
  const gap     = 0.3;
  const footerH = opts.footerH ?? 0.85; // source 텍스트를 위한 하단 여백
  const totalW  = 10 - margin * 2;
  const cellW   = (totalW - gap * (cols - 1)) / cols;
  const cellH   = (5.625 - y - footerH - gap * (rows - 1)) / rows;

  data.forEach((item, i) => {
    const col = i % cols;
    const row = Math.floor(i / cols);
    const cx  = margin + col * (cellW + gap);
    const cy  = y + row * (cellH + gap);

    slide.addShape(deck.shapes.RECTANGLE, {
      x: cx, y: cy, w: cellW, h: cellH,
      fill: { color: bg },
      shadow: { type: "outer", color: "1E293B", blur: 4, offset: 2, angle: 150, opacity: 0.05 },
      rectRadius: 0.12,
    });

    const iconSize = 0.55;
    const iconX = cx + 0.3;
    const iconY = cy + 0.2;
    slide.addShape(deck.shapes.OVAL, {
      x: iconX, y: iconY, w: iconSize, h: iconSize,
      fill: { color: accent, transparency: 15 },
    });
    if (item.icon) {
      slide.addImage({ data: item.icon, x: iconX + 0.08, y: iconY + 0.08, w: iconSize - 0.16, h: iconSize - 0.16 });
    } else {
      slide.addText(String(i + 1), {
        x: iconX, y: iconY, w: iconSize, h: iconSize,
        fontSize: 16, fontFace: fonts.heading, color: accent, bold: true,
        align: "center", valign: "middle",
      });
    }

    slide.addText(item.title, {
      x: cx + 0.3, y: cy + 0.85, w: cellW - 0.5, h: 0.4,
      fontSize: 14, fontFace: fonts.heading, color: textDark, bold: true, shrinkText: true,
    });
    slide.addText(item.desc, {
      x: cx + 0.3, y: cy + 1.25, w: cellW - 0.5, h: cellH - 1.4,
      fontSize: 11, fontFace: fonts.body, color: textMid, shrinkText: true, valign: "top",
    });
  });
}

/**
 * Styled Table — 헤더 강조 테이블
 * data: {headers:[], rows:[[]], colW?:[]}
 * opts: {colors, fonts, y=1.4, variant="header-accent"}
 */
function addStyledTable(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const y        = opts.y      ?? 1.4;
  const accent   = colors.accent   || "3B82F6";
  const white    = colors.white    || "FFFFFF";
  const card     = colors.card     || "FAFAFA";
  const textDark = colors.textDark || "1E293B";
  const textMid  = colors.textMid  || "475569";
  const divider  = colors.divider  || "E2E8F0";
  const area     = opts.area || { x: 0.7, w: 8.6 };

  const headerRow = data.headers.map(h => ({
    text: h,
    options: { fill: { color: accent }, color: white, bold: true, fontSize: 12, fontFace: fonts.heading, align: "center", valign: "middle" }
  }));

  const bodyRows = data.rows.map((row, ri) => row.map(cell => ({
    text: String(cell),
    options: {
      fill: { color: ri % 2 === 0 ? card : white },
      color: textDark, fontSize: 11, fontFace: fonts.body,
      align: "left", valign: "middle", margin: [4, 8, 4, 8],
    }
  })));

  slide.addTable([headerRow, ...bodyRows], {
    x: area.x, y, w: area.w,
    colW: data.colW,
    rowH: [0.45, ...data.rows.map(() => 0.5)],
    border: { pt: 0.5, color: divider },
  });
}

/**
 * Bento Grid — 비대칭 카드 배치 (asymmetric variant)
 * data: [{title, desc, size:"lg"|"sm"|"md", color?}]
 * asymmetric: 첫 번째 카드 large (좌측 tall), 나머지 small (우측 grid)
 * opts: {colors, fonts, y=1.1, variant="asymmetric"}
 */
function addBentoGrid(slide, deck, data, opts = {}) {
  const colors   = opts.colors || {};
  const fonts    = opts.fonts  || { heading: "Pretendard", body: "Pretendard" };
  const y        = opts.y      ?? 1.1;
  const accent   = colors.accent   || "3B82F6";
  const bg       = colors.card     || "FFFFFF";
  const textDark = colors.textDark || "1E293B";
  const textMid  = colors.textMid  || "475569";
  const gap      = 0.25;
  const h        = Math.min(4.1, 4.75 - y); // source 공간 확보: y + h ≤ 4.75

  if (opts.variant === "equal" || data.length <= 3) {
    const n = data.length;
    const cellW = (8.6 - gap * (n - 1)) / n;
    data.forEach((item, i) => {
      const x = 0.7 + i * (cellW + gap);
      slide.addShape(deck.shapes.RECTANGLE, {
        x, y, w: cellW, h,
        fill: { color: item.color || bg },
        shadow: { type: "outer", color: "1E293B", blur: 5, offset: 2, angle: 150, opacity: 0.06 },
        rectRadius: 0.12,
      });
      slide.addText(item.title, {
        x: x + 0.25, y: y + 0.3, w: cellW - 0.5, h: 0.5,
        fontSize: 16, fontFace: fonts.heading, color: item.color ? textDark : accent, bold: true, shrinkText: true,
      });
      slide.addText(item.desc, {
        x: x + 0.25, y: y + 0.9, w: cellW - 0.5, h: h - 1.1,
        fontSize: 12, fontFace: fonts.body, color: textMid, shrinkText: true, valign: "top",
      });
    });
    return;
  }

  // Asymmetric: large left + small right grid
  const leftW  = 4.0;
  const rightW = 8.6 - leftW - gap;
  const rightCols = 2;
  const rightItems = data.slice(1);
  const rightRows  = Math.ceil(rightItems.length / rightCols);
  const cellW = (rightW - gap) / rightCols;
  const cellH = (h - gap * (rightRows - 1)) / rightRows;

  const d0 = data[0];
  slide.addShape(deck.shapes.RECTANGLE, {
    x: 0.7, y, w: leftW, h,
    fill: { color: d0.color || accent },
    shadow: { type: "outer", color: "1E293B", blur: 6, offset: 3, angle: 150, opacity: 0.08 },
    rectRadius: 0.15,
  });
  slide.addText(d0.title, {
    x: 0.9, y: y + 0.4, w: leftW - 0.4, h: 0.7,
    fontSize: 22, fontFace: fonts.heading, color: "FFFFFF", bold: true, shrinkText: true,
  });
  slide.addText(d0.desc, {
    x: 0.9, y: y + 1.2, w: leftW - 0.4, h: h - 1.5,
    fontSize: 13, fontFace: fonts.body, color: "EDEDED", shrinkText: true, valign: "top",
  });

  const rightStartX = 0.7 + leftW + gap;
  rightItems.forEach((item, i) => {
    const col = i % rightCols;
    const row = Math.floor(i / rightCols);
    // 마지막 행에 아이템이 1개뿐이면 전체 너비로 span
    const isLastAlone = i === rightItems.length - 1 && rightItems.length % rightCols === 1;
    const itemW = isLastAlone ? rightW : cellW;
    const x = isLastAlone ? rightStartX : rightStartX + col * (cellW + gap);
    const cy = y + row * (cellH + gap);
    slide.addShape(deck.shapes.RECTANGLE, {
      x, y: cy, w: itemW, h: cellH,
      fill: { color: item.color || bg },
      shadow: { type: "outer", color: "1E293B", blur: 4, offset: 2, angle: 150, opacity: 0.05 },
      rectRadius: 0.12,
    });
    slide.addText(item.title, {
      x: x + 0.2, y: cy + 0.15, w: itemW - 0.3, h: 0.4,
      fontSize: 13, fontFace: fonts.heading, color: textDark, bold: true, shrinkText: true,
    });
    slide.addText(item.desc, {
      x: x + 0.2, y: cy + 0.55, w: itemW - 0.3, h: cellH - 0.65,
      fontSize: 11, fontFace: fonts.body, color: textMid, shrinkText: true, valign: "top",
    });
  });
}

// Export for use in other scripts
module.exports = {
  // 색상 프리셋 (5종)
  consultingDeck, startupPitch, education, corporateReport, creative,
  // 그리드 헬퍼
  gridColumns,
  // 다이어그램 헬퍼 (기존)
  addProcessFlow, addFunnelDiagram, addTimelineDiagram,
  // 레이아웃 함수 (신규 9종)
  addKPICards,
  addStatBar,
  addComparisonColumns,
  addBigNumberCallout,
  addHalfBleed,
  addQuoteHighlight,
  addIconGrid,
  addStyledTable,
  addBentoGrid,
};

// Usage Example (Internal Test)
if (require.main === module) {
  const testDeck = new pptxgen();
  generateSamples(testDeck, consultingDeck, "Consulting");
  generateSamples(testDeck, startupPitch, "Startup");
  generateSamples(testDeck, education, "Education");
  generateSamples(testDeck, corporateReport, "Corporate");
  generateSamples(testDeck, creative, "Creative");
  testDeck.writeFile({ fileName: "design_presets_showcase.pptx" });
}
