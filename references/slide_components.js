/**
 * PptxGenJS Slide Layout Component Library
 *
 * Each function creates a complete slide given structured data.
 * The LLM outputs JSON; assembler.js calls these functions.
 *
 * @param {object} deck - pptxgen instance
 * @param {object} data - layout-specific content object
 * @param {object} designSystem - { COLORS: {...}, FONTS: {...} }
 */

// =====================================================
// INTERNAL HELPERS (not exported)
// =====================================================

// =====================================================
// COLOR CONTRAST HELPERS
// =====================================================

/** Parse 6-char hex to {r, g, b} */
function hexToRgb(hex) {
  var h = String(hex).replace(/^#/, "").slice(0, 6);
  var num = parseInt(h, 16);
  if (isNaN(num)) return { r: 0, g: 0, b: 0 };
  return { r: (num >> 16) & 255, g: (num >> 8) & 255, b: num & 255 };
}

/** Relative luminance (WCAG 2.1) */
function luminance(rgb) {
  var channels = [rgb.r, rgb.g, rgb.b].map(function (c) {
    var s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2];
}

/** Contrast ratio between two hex colors */
function contrastRatio(hex1, hex2) {
  var l1 = luminance(hexToRgb(hex1));
  var l2 = luminance(hexToRgb(hex2));
  var lighter = Math.max(l1, l2);
  var darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

/**
 * Ensure text color has sufficient contrast against background.
 * If contrast ratio < minRatio, returns white or dark fallback.
 * @param {string} textColor - hex text color
 * @param {string} bgColor - hex background color
 * @param {number} [minRatio=4.5] - minimum contrast ratio (4.5 for normal text, 3 for large)
 * @returns {string} safe text color hex
 */
function ensureContrast(textColor, bgColor, minRatio) {
  minRatio = minRatio || 4.5;
  textColor = textColor || "222222";
  bgColor = bgColor || "FFFFFF";
  if (contrastRatio(textColor, bgColor) >= minRatio) return textColor;
  // Pick white or dark based on bg luminance
  var bgLum = luminance(hexToRgb(bgColor));
  return bgLum < 0.5 ? "FFFFFF" : "222222";
}

/** Card style factory — fresh object every call to avoid EMU mutation */
function cardStyle(COLORS, extra) {
  extra = extra || {};
  return Object.assign({
    fill: { color: COLORS.white || "FFFFFF" },
    shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
    rectRadius: 0.15,
  }, extra);
}

/** Source text with optional hyperlinks */
function sourceText(sources, COLORS, FONTS) {
  if (!sources || sources.length === 0) return [];
  const parts = [{ text: "Source: ", options: { fontSize: 7, color: COLORS.textLight || "888888", fontFace: FONTS.body } }];
  sources.forEach((s, i) => {
    parts.push({
      text: s.name || s,
      options: {
        fontSize: 7,
        color: COLORS.textLight || "888888",
        fontFace: FONTS.body,
        hyperlink: s.url ? { url: s.url } : undefined,
      },
    });
    if (i < sources.length - 1) {
      parts.push({ text: ", ", options: { fontSize: 7, color: COLORS.textLight || "888888", fontFace: FONTS.body } });
    }
  });
  return parts;
}

/**
 * Get safe accent color for use on a given background.
 * For large text (headings, KPI values), use minRatio=3.
 * For small text (body), use minRatio=4.5.
 */
function safeAccent(COLORS, bgColor, minRatio) {
  bgColor = bgColor || COLORS.bg || "F1F5F9";
  minRatio = minRatio || 3;
  var accent = COLORS.accent || "3B82F6";
  if (contrastRatio(accent, bgColor) >= minRatio) return accent;
  // Fallback: pick a dark or contrasting alternative
  var bgLum = luminance(hexToRgb(bgColor));
  return bgLum >= 0.5 ? "1E3A5F" : "3B82F6";
}

/** Grid columns helper — returns array of { x, w } for n equal columns */
function gridColumns(n, opts) {
  opts = opts || {};
  const margin = opts.margin || 0.5;
  const gap = opts.gap || 0.2;
  const totalW = 10 - margin * 2;
  const colW = (totalW - gap * (n - 1)) / n;
  return Array.from({ length: n }, function (_, i) { return { x: margin + i * (colW + gap), w: colW }; });
}

// =====================================================
// 1. TITLE SLIDE
// =====================================================

/**
 * @param {object} data - { title, subtitle, badge?, date? }
 */
function titleSlide(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  var bgColor = COLORS.primary || COLORS.accent || "1E293B";
  sl.background = { color: bgColor };
  var textOnBg = ensureContrast(COLORS.white || "FFFFFF", bgColor, 4.5);

  if (data.badge) {
    sl.addText(data.badge, {
      x: 0.8, y: 0.8, w: 3, h: 0.4,
      fontSize: 12, fontFace: FONTS.body, color: textOnBg,
      align: "left",
    });
  }

  sl.addText(data.title, {
    x: 0.8, y: 1.6, w: 8.4, h: 1.4,
    fontSize: 36, fontFace: FONTS.heading, color: textOnBg,
    bold: true, align: "center", valign: "middle", shrinkText: true,
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.8, y: 3.2, w: 8.4, h: 0.7,
      fontSize: 16, fontFace: FONTS.body, color: textOnBg,
      align: "center", valign: "middle", shrinkText: true,
    });
  }

  if (data.date) {
    sl.addText(data.date, {
      x: 0.8, y: 4.4, w: 3, h: 0.5,
      fontSize: 14, fontFace: FONTS.body, color: textOnBg,
      align: "left",
    });
  }
}

// =====================================================
// 2. TABLE OF CONTENTS
// =====================================================

/**
 * @param {object} data - { title, items: [{ number, text, description? }] }
 */
function tableOfContents(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title || "Table of Contents", {
    x: 0.7, y: 0.4, w: 8.6, h: 0.7,
    fontSize: 28, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  const items = data.items || [];
  items.forEach(function (item, i) {
    const y = 1.3 + i * 0.62;
    sl.addText(String(item.number), {
      x: 0.9, y: y, w: 0.7, h: 0.5,
      fontSize: 22, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true, align: "left", valign: "middle",
    });
    sl.addText(item.text, {
      x: 1.7, y: y, w: 7, h: 0.3,
      fontSize: 16, fontFace: FONTS.body, color: COLORS.textDark || "222222",
      bold: true, align: "left", valign: "middle", shrinkText: true,
    });
    if (item.description) {
      sl.addText(item.description, {
        x: 1.7, y: y + 0.28, w: 7, h: 0.25,
        fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid || "555555",
        align: "left", valign: "top",
      });
    }
    if (i < items.length - 1) {
      sl.addShape(deck.shapes.RECTANGLE, {
        x: 0.9, y: y + 0.55, w: 7.8, h: 0.01,
        fill: { color: COLORS.divider || "D4D1CA" },
      });
    }
  });
}

// =====================================================
// 3. SECTION DIVIDER
// =====================================================

/**
 * @param {object} data - { number, title, subtitle? }
 */
function sectionDivider(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  var bgColor = COLORS.accent || "3B82F6";
  sl.background = { color: bgColor };
  var textOnBg = ensureContrast(COLORS.white || "FFFFFF", bgColor, 4.5);
  // Number uses a slightly different shade for visual depth
  var numColor = ensureContrast(COLORS.accentDark || "1E3A5F", bgColor, 1.5);

  sl.addText(String(data.number), {
    x: 0.8, y: 1.6, w: 2, h: 1,
    fontSize: 60, fontFace: FONTS.heading, color: numColor,
    bold: true, align: "left",
  });

  sl.addText(data.title, {
    x: 0.8, y: 2.6, w: 8, h: 0.8,
    fontSize: 30, fontFace: FONTS.heading, color: textOnBg,
    bold: true, align: "left", shrinkText: true,
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.8, y: 3.4, w: 8, h: 0.5,
      fontSize: 14, fontFace: FONTS.body, color: textOnBg,
      transparency: 20,
      align: "left",
    });
  }
}

// =====================================================
// 4. KPI CARDS
// =====================================================

/**
 * @param {object} data - { title, subtitle?, cards: [{ value, label, description?, subValue? }], sources? }
 */
function kpiCards(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  var bgColor = COLORS.bg || "F1F5F9";
  sl.background = { color: bgColor };
  var accentOnWhite = safeAccent(COLORS, COLORS.white || "FFFFFF", 3);
  var textDark = ensureContrast(COLORS.textDark || "222222", COLORS.white || "FFFFFF", 4.5);

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const contentStartY = data.subtitle ? 1.3 : 1.2;

  const cards = data.cards || [];
  const cols = gridColumns(cards.length, { margin: 0.5, gap: 0.2 });

  cards.forEach(function (card, i) {
    const col = cols[i];
    const cardH = 3.2;
    const cardY = contentStartY;

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: col.x, y: cardY, w: col.w, h: cardH,
      fill: { color: COLORS.white || "FFFFFF" },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
      rectRadius: 0.15,
    });

    sl.addText(card.value, {
      x: col.x, y: cardY + 0.3, w: col.w, h: 0.9,
      fontSize: 36, fontFace: FONTS.heading, color: accentOnWhite,
      bold: true, align: "center", valign: "middle", shrinkText: true,
    });

    sl.addText(card.label, {
      x: col.x + 0.2, y: cardY + 1.3, w: col.w - 0.4, h: 0.5,
      fontSize: 13, fontFace: FONTS.heading, color: textDark,
      bold: true, align: "center", valign: "middle", shrinkText: true,
    });

    sl.addShape(deck.shapes.RECTANGLE, {
      x: col.x + 0.3, y: cardY + 1.9, w: col.w - 0.6, h: 0.01,
      fill: { color: COLORS.divider || "D4D1CA" },
    });

    if (card.description) {
      sl.addText(card.description, {
        x: col.x + 0.2, y: cardY + 2.0, w: col.w - 0.4, h: card.subValue ? 0.45 : 0.8,
        fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid || "555555",
        align: "center", valign: "top", shrinkText: true,
      });
    }

    if (card.subValue) {
      sl.addText(card.subValue, {
        x: col.x + 0.2, y: cardY + 2.5, w: col.w - 0.4, h: 0.35,
        fontSize: 11, fontFace: FONTS.body, color: accentOnWhite,
        align: "center", valign: "middle", bold: true,
      });
    }
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 5. TWO COLUMN
// =====================================================

/**
 * @param {object} data - { title, subtitle?, left: { heading, items: [string] }, right: { heading, items: [string] }, sources? }
 */
function twoColumn(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const contentStartY = data.subtitle ? 1.3 : 1.1;
  const cols = gridColumns(2, { margin: 0.5, gap: 0.3 });

  [data.left, data.right].forEach(function (col, ci) {
    const g = cols[ci];
    const cardY = contentStartY;
    const cardH = data.subtitle ? 3.3 : 3.5;

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: g.x, y: cardY, w: g.w, h: cardH,
      fill: { color: COLORS.white || "FFFFFF" },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
      rectRadius: 0.15,
    });

    sl.addText(col.heading, {
      x: g.x + 0.25, y: cardY + 0.15, w: g.w - 0.5, h: 0.45,
      fontSize: 16, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true, align: "left", valign: "middle",
    });

    sl.addShape(deck.shapes.RECTANGLE, {
      x: g.x + 0.25, y: cardY + 0.65, w: g.w - 0.5, h: 0.01,
      fill: { color: COLORS.divider || "D4D1CA" },
    });

    const runs = [];
    (col.items || []).forEach(function (item) {
      runs.push({ text: "\u2022  ", options: { color: COLORS.accent || "3B82F6", bold: true, fontSize: 12, fontFace: FONTS.body } });
      runs.push({ text: String(item), options: { fontSize: 12, fontFace: FONTS.body, color: COLORS.textDark || "222222", breakLine: true } });
    });

    sl.addText(runs, {
      x: g.x + 0.25, y: cardY + 0.8, w: g.w - 0.5, h: cardH - 1.0,
      valign: "top", shrinkText: true,
    });
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 6. CHART BAR
// =====================================================

/**
 * @param {object} data - { title, subtitle?, chart: { labels: [], datasets: [{ name, values: [] }] }, insight?, sources? }
 */
function chartBar(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const contentStartY = data.subtitle ? 1.3 : 1.1;

  const chartColors = [
    COLORS.accent || "3B82F6",
    COLORS.chartTeal || "20808D",
    COLORS.chartRust || "A84B2F",
    COLORS.chartGold || "FFC553",
    COLORS.chartMauve || "944454",
    COLORS.chartCyan || "BCE2E7",
  ];

  const chartData = (data.chart.datasets || []).map(function (dataset) {
    return {
      name: dataset.name,
      labels: data.chart.labels,
      values: dataset.values,
    };
  });

  const hasInsight = !!data.insight;
  const chartX = 0.5;
  const chartW = hasInsight ? 5.5 : 8.6;
  const chartH = 3.5;

  sl.addChart(deck.charts.BAR, chartData, {
    x: chartX, y: contentStartY, w: chartW, h: chartH,
    showValue: true,
    valueFontSize: 9,
    catAxisLabelFontSize: 10,
    valAxisLabelFontSize: 9,
    catAxisLabelFontFace: FONTS.body,
    valAxisLabelFontFace: FONTS.body,
    chartColors: chartColors,
    catGridLine: { style: "none" },
    valGridLine: { color: COLORS.divider || "D4D1CA", style: "dash" },
    showLegend: chartData.length > 1,
    legendFontSize: 9,
    legendFontFace: FONTS.body,
  });

  if (hasInsight) {
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: 6.2, y: contentStartY, w: 3.3, h: chartH,
      fill: { color: COLORS.white || "FFFFFF" },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
      rectRadius: 0.15,
    });
    sl.addText("\uD575\uC2EC \uC778\uC0AC\uC774\uD2B8", {
      x: 6.4, y: contentStartY + 0.15, w: 2.9, h: 0.4,
      fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true,
    });
    sl.addText(data.insight, {
      x: 6.4, y: contentStartY + 0.65, w: 2.9, h: chartH - 0.85,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark || "222222",
      align: "left", valign: "top", shrinkText: true,
    });
  }

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 7. CHART LINE
// =====================================================

/**
 * @param {object} data - { title, subtitle?, chart: { labels: [], datasets: [{ name, values: [] }] }, insight?, sources? }
 */
function chartLine(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const contentStartY = data.subtitle ? 1.3 : 1.1;

  const chartColors = [
    COLORS.accent || "3B82F6",
    COLORS.chartTeal || "20808D",
    COLORS.chartRust || "A84B2F",
    COLORS.chartGold || "FFC553",
    COLORS.chartMauve || "944454",
    COLORS.chartCyan || "BCE2E7",
  ];

  const chartData = (data.chart.datasets || []).map(function (dataset) {
    return {
      name: dataset.name,
      labels: data.chart.labels,
      values: dataset.values,
    };
  });

  const hasInsight = !!data.insight;
  const chartX = 0.5;
  const chartW = hasInsight ? 5.5 : 8.6;
  const chartH = 3.5;

  sl.addChart(deck.charts.LINE, chartData, {
    x: chartX, y: contentStartY, w: chartW, h: chartH,
    lineSmooth: true,
    showMarker: true,
    lineDataSymbolSize: 6,
    showValue: false,
    catAxisLabelFontSize: 10,
    valAxisLabelFontSize: 9,
    catAxisLabelFontFace: FONTS.body,
    valAxisLabelFontFace: FONTS.body,
    chartColors: chartColors,
    catGridLine: { style: "none" },
    valGridLine: { color: COLORS.divider || "D4D1CA", style: "dash" },
    showLegend: chartData.length > 1,
    legendFontSize: 9,
    legendFontFace: FONTS.body,
  });

  if (hasInsight) {
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: 6.2, y: contentStartY, w: 3.3, h: chartH,
      fill: { color: COLORS.white || "FFFFFF" },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
      rectRadius: 0.15,
    });
    sl.addText("\uD575\uC2EC \uC778\uC0AC\uC774\uD2B8", {
      x: 6.4, y: contentStartY + 0.15, w: 2.9, h: 0.4,
      fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true,
    });
    sl.addText(data.insight, {
      x: 6.4, y: contentStartY + 0.65, w: 2.9, h: chartH - 0.85,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark || "222222",
      align: "left", valign: "top", shrinkText: true,
    });
  }

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 8. CHART PIE
// =====================================================

/**
 * @param {object} data - { title, subtitle?, chart: { labels: [], values: [] }, insight?, sources? }
 */
function chartPie(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const contentStartY = data.subtitle ? 1.3 : 1.1;

  const chartColors = [
    COLORS.accent || "3B82F6",
    COLORS.chartTeal || "20808D",
    COLORS.chartRust || "A84B2F",
    COLORS.chartGold || "FFC553",
    COLORS.chartMauve || "944454",
    COLORS.chartCyan || "BCE2E7",
  ];

  const chartData = [{
    name: "Data",
    labels: data.chart.labels,
    values: data.chart.values,
  }];

  sl.addChart(deck.charts.DOUGHNUT, chartData, {
    x: 0.5, y: contentStartY, w: 4.5, h: 3.5,
    showPercent: true,
    showLegend: false,
    dataLabelFontSize: 9,
    dataLabelFontFace: FONTS.body,
    chartColors: chartColors,
    holeSize: 50,
  });

  // Right side: legend + insight card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
    x: 5.3, y: contentStartY, w: 4.2, h: 3.5,
    fill: { color: COLORS.white || "FFFFFF" },
    shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
    rectRadius: 0.15,
  });

  var labels = data.chart.labels || [];
  var legendEntries = [];
  labels.forEach(function (label, i) {
    legendEntries.push({
      text: "\u25A0 " + label + ": " + (data.chart.values[i] || ""),
      options: {
        fontSize: 11,
        fontFace: FONTS.body,
        color: chartColors[i % chartColors.length],
        breakLine: true,
      },
    });
  });

  sl.addText(legendEntries, {
    x: 5.5, y: contentStartY + 0.2, w: 3.8, h: 2.0,
    valign: "top", shrinkText: true,
  });

  if (data.insight) {
    sl.addShape(deck.shapes.RECTANGLE, {
      x: 5.6, y: contentStartY + 2.2, w: 3.6, h: 0.01,
      fill: { color: COLORS.divider || "D4D1CA" },
    });
    sl.addText(data.insight, {
      x: 5.5, y: contentStartY + 2.3, w: 3.8, h: 1.0,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      italic: true, valign: "top", shrinkText: true,
    });
  }

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 9. ICON GRID
// =====================================================

/**
 * @param {object} data - { title, subtitle?, items: [{ icon_text, heading, description, number? }], sources? }
 */
function iconGrid(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const contentStartY = data.subtitle ? 1.3 : 1.1;

  const items = data.items || [];
  // Determine grid: 2 cols if <=4, 3 cols if >4
  const numCols = items.length <= 4 ? 2 : 3;
  const numRows = Math.ceil(items.length / numCols);
  const cols = gridColumns(numCols, { margin: 0.5, gap: 0.25 });
  const rowGap = 0.2;
  const availH = data.subtitle ? 3.8 : 4.0;
  const rowH = (availH - 0.2) / numRows - rowGap;

  items.forEach(function (item, i) {
    const ci = i % numCols;
    const ri = Math.floor(i / numCols);
    const col = cols[ci];
    const y = contentStartY + ri * (rowH + rowGap);

    // Card background
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: col.x, y: y, w: col.w, h: rowH,
      fill: { color: COLORS.white || "FFFFFF" },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
      rectRadius: 0.15,
    });

    if (item.number) {
      // Numbered badge
      sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
        x: col.x + 0.2, y: y + 0.15, w: 0.55, h: 0.35,
        fill: { color: COLORS.accent || "3B82F6" }, rectRadius: 0.08,
      });
      sl.addText(String(item.number), {
        x: col.x + 0.2, y: y + 0.15, w: 0.55, h: 0.35,
        fontSize: 11, fontFace: FONTS.heading, color: COLORS.white || "FFFFFF",
        bold: true, align: "center", valign: "middle",
      });

      // Heading
      sl.addText(item.heading, {
        x: col.x + 0.9, y: y + 0.15, w: col.w - 1.1, h: 0.35,
        fontSize: 13, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
        bold: true, align: "left", valign: "middle", shrinkText: true,
      });

      // Description
      sl.addText(item.description || "", {
        x: col.x + 0.9, y: y + 0.52, w: col.w - 1.1, h: rowH - 0.67,
        fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
        align: "left", valign: "top", shrinkText: true,
      });
    } else {
      // Icon circle
      var circleSize = 0.5;
      sl.addShape(deck.shapes.OVAL, {
        x: col.x + 0.2, y: y + 0.2, w: circleSize, h: circleSize,
        fill: { color: COLORS.accent || "3B82F6" },
      });
      sl.addText(item.icon_text || "", {
        x: col.x + 0.2, y: y + 0.2, w: circleSize, h: circleSize,
        fontSize: 16, align: "center", valign: "middle",
        color: COLORS.white || "FFFFFF", fontFace: FONTS.body,
      });

      // Heading
      sl.addText(item.heading, {
        x: col.x + 0.85, y: y + 0.15, w: col.w - 1.1, h: 0.35,
        fontSize: 13, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
        bold: true, align: "left", valign: "middle", shrinkText: true,
      });

      // Description
      sl.addText(item.description || "", {
        x: col.x + 0.85, y: y + 0.5, w: col.w - 1.1, h: rowH - 0.65,
        fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
        align: "left", valign: "top", shrinkText: true,
      });
    }
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 10. COMPARISON
// =====================================================

/**
 * @param {object} data - { title, subtitle?, left: { heading, items: [string] }, right: { heading, items: [string] }, leftColor?, rightColor? }
 */
function comparison(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const contentStartY = data.subtitle ? 1.3 : 1.1;

  var leftColor = data.leftColor || COLORS.textMid || "555555";
  var rightColor = data.rightColor || COLORS.accent || "3B82F6";

  var cols = gridColumns(2, { margin: 0.5, gap: 0.6 });
  var cardY = contentStartY;
  var cardH = data.subtitle ? 3.3 : 3.5;

  // Left card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
    x: cols[0].x, y: cardY, w: cols[0].w, h: cardH,
    fill: { color: COLORS.white || "FFFFFF" },
    shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
    rectRadius: 0.15,
    line: { color: leftColor, width: 1.5 },
  });

  // Accent bar on top of left card
  sl.addShape(deck.shapes.RECTANGLE, {
    x: cols[0].x, y: cardY, w: cols[0].w, h: 0.06,
    fill: { color: leftColor },
  });

  sl.addText(data.left.heading, {
    x: cols[0].x + 0.2, y: cardY + 0.15, w: cols[0].w - 0.4, h: 0.45,
    fontSize: 16, fontFace: FONTS.heading, color: leftColor,
    bold: true, align: "center", valign: "middle",
  });

  var leftRuns = [];
  (data.left.items || []).forEach(function (item) {
    leftRuns.push({ text: "\u2022  ", options: { color: leftColor, bold: true, fontSize: 12, fontFace: FONTS.body } });
    leftRuns.push({ text: String(item), options: { fontSize: 12, fontFace: FONTS.body, color: COLORS.textDark || "222222", breakLine: true } });
  });

  sl.addText(leftRuns, {
    x: cols[0].x + 0.2, y: cardY + 0.7, w: cols[0].w - 0.4, h: cardH - 0.9,
    valign: "top", shrinkText: true,
  });

  // VS divider
  sl.addText("VS", {
    x: 4.5, y: cardY + 1.3, w: 1, h: 0.6,
    fontSize: 18, fontFace: FONTS.heading, color: COLORS.textLight || "888888",
    bold: true, align: "center", valign: "middle",
  });

  // Right card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
    x: cols[1].x, y: cardY, w: cols[1].w, h: cardH,
    fill: { color: COLORS.white || "FFFFFF" },
    shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
    rectRadius: 0.15,
    line: { color: rightColor, width: 1.5 },
  });

  // Accent bar on top of right card
  sl.addShape(deck.shapes.RECTANGLE, {
    x: cols[1].x, y: cardY, w: cols[1].w, h: 0.06,
    fill: { color: rightColor },
  });

  sl.addText(data.right.heading, {
    x: cols[1].x + 0.2, y: cardY + 0.15, w: cols[1].w - 0.4, h: 0.45,
    fontSize: 16, fontFace: FONTS.heading, color: rightColor,
    bold: true, align: "center", valign: "middle",
  });

  var rightRuns = [];
  (data.right.items || []).forEach(function (item) {
    rightRuns.push({ text: "\u2022  ", options: { color: rightColor, bold: true, fontSize: 12, fontFace: FONTS.body } });
    rightRuns.push({ text: String(item), options: { fontSize: 12, fontFace: FONTS.body, color: COLORS.textDark || "222222", breakLine: true } });
  });

  sl.addText(rightRuns, {
    x: cols[1].x + 0.2, y: cardY + 0.7, w: cols[1].w - 0.4, h: cardH - 0.9,
    valign: "top", shrinkText: true,
  });
}

// =====================================================
// 11. TIMELINE
// =====================================================

/**
 * @param {object} data - { title, subtitle?, events: [{ year, text }], sources? }
 */
function timeline(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  var events = data.events || [];
  var lineY = 2.8;
  var lineX = 1.0;
  var lineW = 8.0;

  // Horizontal line
  sl.addShape(deck.shapes.LINE, {
    x: lineX, y: lineY, w: lineW, h: 0,
    line: { color: COLORS.accent || "3B82F6", width: 2 },
  });

  var count = events.length;
  events.forEach(function (ev, i) {
    var stepX;
    if (count === 1) {
      stepX = lineX + lineW / 2;
    } else {
      stepX = lineX + i * (lineW / (count - 1));
    }

    // Card background behind event
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: stepX - 0.75, y: lineY + 0.2, w: 1.5, h: 1.2,
      fill: { color: COLORS.white || "FFFFFF" },
      shadow: { type: "outer", color: "1E293B", blur: 6, offset: 2, angle: 150, opacity: 0.08 },
      rectRadius: 0.1,
    });

    // Dot
    sl.addShape(deck.shapes.OVAL, {
      x: stepX - 0.12, y: lineY - 0.12, w: 0.24, h: 0.24,
      fill: { color: COLORS.accent || "3B82F6" },
    });

    // Year label above
    sl.addText(String(ev.year), {
      x: stepX - 0.6, y: lineY - 0.7, w: 1.2, h: 0.4,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true, align: "center", valign: "bottom",
    });

    // Text below (inside card)
    sl.addText(ev.text, {
      x: stepX - 0.7, y: lineY + 0.28, w: 1.4, h: 1.0,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textDark || "222222",
      align: "center", valign: "top", shrinkText: true,
    });
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 12. CLOSING SLIDE
// =====================================================

/**
 * @param {object} data - { title, subtitle?, contact?, cta? }
 */
function closingSlide(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  var bgColor = COLORS.primary || COLORS.accent || "1E293B";
  sl.background = { color: bgColor };
  var textOnBg = ensureContrast(COLORS.white || "FFFFFF", bgColor, 4.5);

  sl.addText(data.title, {
    x: 0.8, y: 1.4, w: 8.4, h: 1.2,
    fontSize: 36, fontFace: FONTS.heading, color: textOnBg,
    bold: true, align: "center", valign: "middle", shrinkText: true,
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.8, y: 2.7, w: 8.4, h: 0.6,
      fontSize: 16, fontFace: FONTS.body, color: textOnBg,
      align: "center", valign: "middle",
    });
  }

  if (data.cta) {
    var ctaBg = COLORS.accent || "3B82F6";
    var ctaText = ensureContrast(COLORS.white || "FFFFFF", ctaBg, 4.5);
    sl.addText(data.cta, {
      x: 3.0, y: 3.5, w: 4.0, h: 0.5,
      fontSize: 14, fontFace: FONTS.heading, color: ctaText,
      bold: true, align: "center", valign: "middle",
      shape: deck.shapes.ROUNDED_RECTANGLE,
      fill: { color: ctaBg },
      rectRadius: 0.1,
    });
  }

  if (data.contact) {
    sl.addText(data.contact, {
      x: 0.8, y: 4.2, w: 8.4, h: 0.5,
      fontSize: 12, fontFace: FONTS.body, color: textOnBg,
      align: "center", valign: "middle",
    });
  }
}

// =====================================================
// 13. STATS WITH CONTEXT
// =====================================================

/**
 * @param {object} data - {
 *   title, subtitle?,
 *   cards: [{ value, label }],
 *   context: { heading, items: [string] },
 *   sources?: [{ name, url }]
 * }
 */
function statsWithContext(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.3, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.8, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  const cards = data.cards || [];
  const cols = gridColumns(cards.length, { margin: 0.4, gap: 0.2 });

  cards.forEach(function (card, i) {
    const col = cols[i];
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: col.x, y: 1.05, w: col.w, h: 1.6,
      ...cardStyle(COLORS),
    });
    sl.addText(card.value, {
      x: col.x, y: 1.15, w: col.w, h: 0.7,
      fontSize: 26, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true, align: "center", valign: "middle",
    });
    sl.addText(card.label, {
      x: col.x, y: 1.9, w: col.w, h: 0.45,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "center", valign: "middle",
    });
  });

  // Bottom context card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
    x: 0.4, y: 2.9, w: 9.2, h: 2.1,
    ...cardStyle(COLORS),
  });

  const ctxHeading = (data.context && data.context.heading) ? data.context.heading : "주요 지표";
  sl.addText(ctxHeading, {
    x: 0.7, y: 3.0, w: 3, h: 0.35,
    fontSize: 14, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
    bold: true,
  });

  // Render context items as a single multi-run text block to avoid overflow
  const ctxItems = (data.context && data.context.items) ? data.context.items : [];
  const ctxRuns = [];
  ctxItems.slice(0, 6).forEach(function (item, i) {
    ctxRuns.push({ text: "\u2022  ", options: { color: COLORS.accent || "3B82F6", bold: true, fontSize: 11, fontFace: FONTS.body } });
    ctxRuns.push({
      text: String(item),
      options: { fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark || "222222", breakLine: i < Math.min(ctxItems.length, 6) - 1 },
    });
  });
  if (ctxRuns.length > 0) {
    sl.addText(ctxRuns, {
      x: 0.7, y: 3.4, w: 8.7, h: 1.55,
      align: "left", valign: "top", lineSpacing: 18, shrinkText: true,
    });
  }

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 5.1, w: 9, h: 0.3 });
  }
}

// =====================================================
// 14. DUAL BULLET CARDS
// =====================================================

/**
 * @param {object} data - {
 *   title, subtitle?,
 *   left: { heading, color?, items: [string] },
 *   right: { heading, color?, items: [string] },
 *   sources?: [{ name, url }]
 * }
 */
function dualBulletCards(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  var sides = [data.left, data.right];
  var defaultColors = [COLORS.accent || "3B82F6", COLORS.chartTeal || "20808D"];
  var xPositions = [0.4, 5.1];

  sides.forEach(function (side, ci) {
    var accentColor = (side && side.color) ? side.color : defaultColors[ci];
    var cardX = xPositions[ci];

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: cardX, y: 1.1, w: 4.5, h: 3.7,
      ...cardStyle(COLORS),
    });

    sl.addText((side && side.heading) ? side.heading : "", {
      x: cardX + 0.25, y: 1.25, w: 4.0, h: 0.4,
      fontSize: 15, fontFace: FONTS.heading, color: accentColor,
      bold: true, align: "left", valign: "middle",
    });

    sl.addShape(deck.shapes.RECTANGLE, {
      x: cardX + 0.25, y: 1.7, w: 4.0, h: 0.01,
      fill: { color: COLORS.divider || "D4D1CA" },
    });

    var items = (side && side.items) ? side.items : [];
    var itemRuns = [];
    items.slice(0, 6).forEach(function (item, i) {
      itemRuns.push({ text: "\u2022  ", options: { color: accentColor, bold: true, fontSize: 11, fontFace: FONTS.body } });
      itemRuns.push({
        text: String(item),
        options: { fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark || "222222", breakLine: i < Math.min(items.length, 6) - 1 },
      });
    });
    if (itemRuns.length > 0) {
      sl.addText(itemRuns, {
        x: cardX + 0.25, y: 1.85, w: 4.0, h: 2.85,
        align: "left", valign: "top", lineSpacing: 20, shrinkText: true,
      });
    }
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 5.0, w: 9, h: 0.3 });
  }
}

// =====================================================
// 15. BRAND CARDS
// =====================================================

/**
 * @param {object} data - {
 *   title, subtitle?,
 *   brands: [{ name, status, statusColor?, points: [string] }],
 *   sources?: [{ name, url }]
 * }
 */
function brandCards(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.6, w: 8.6, h: 0.3,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  var brands = data.brands || [];
  var numBrands = brands.length || 4;
  var cols = gridColumns(numBrands, { margin: 0.3, gap: 0.2 });

  brands.forEach(function (brand, i) {
    var col = cols[i];
    var statusColor = brand.statusColor || COLORS.accent || "3B82F6";

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: col.x, y: 1.0, w: col.w, h: 3.8,
      ...cardStyle(COLORS),
    });

    sl.addText(brand.name || "", {
      x: col.x + 0.1, y: 1.15, w: col.w - 0.2, h: 0.45,
      fontSize: 18, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
      bold: true, align: "center", valign: "middle",
    });

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: col.x + (col.w - 1.55) / 2, y: 1.7, w: 1.55, h: 0.35,
      fill: { color: statusColor }, rectRadius: 0.08,
    });
    sl.addText(brand.status || "", {
      x: col.x + (col.w - 1.55) / 2, y: 1.7, w: 1.55, h: 0.35,
      fontSize: 11, fontFace: FONTS.heading, color: COLORS.white || "FFFFFF",
      bold: true, align: "center", valign: "middle",
    });

    sl.addShape(deck.shapes.RECTANGLE, {
      x: col.x + 0.2, y: 2.25, w: col.w - 0.4, h: 0.01,
      fill: { color: COLORS.divider || "D4D1CA" },
    });

    var points = brand.points || [];
    var pointRuns = [];
    points.slice(0, 4).forEach(function (p, j) {
      pointRuns.push({ text: "\u2022  ", options: { color: statusColor, bold: true, fontSize: 10, fontFace: FONTS.body } });
      pointRuns.push({
        text: String(p),
        options: { fontSize: 10, fontFace: FONTS.body, color: COLORS.textDark || "222222", breakLine: j < Math.min(points.length, 4) - 1 },
      });
    });
    if (pointRuns.length > 0) {
      sl.addText(pointRuns, {
        x: col.x + 0.12, y: 2.4, w: col.w - 0.24, h: 2.3,
        align: "left", valign: "top", lineSpacing: 16, shrinkText: true,
      });
    }
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 5.0, w: 9, h: 0.3 });
  }
}

// =====================================================
// 16. DATA TABLE
// =====================================================

/**
 * @param {object} data - {
 *   title, subtitle?,
 *   headers: [string],
 *   rows: [[string]],
 *   caption?: string,
 *   sources?: [{ name, url }]
 * }
 */
function dataTable(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  var contentStartY = data.subtitle ? 1.3 : 1.1;
  var headers = data.headers || [];
  var rows = data.rows || [];
  var numCols = headers.length;
  var tableW = 9.0;
  var colW = numCols > 0 ? Array(numCols).fill(tableW / numCols) : [tableW];

  // Build header row
  var headerRow = headers.map(function (h) {
    return {
      text: String(h),
      options: {
        bold: true,
        color: COLORS.white || "FFFFFF",
        fill: { color: COLORS.accent || "3B82F6" },
        align: "center",
        fontSize: 11,
      },
    };
  });

  // Build data rows with alternating backgrounds
  var tableRows = [headerRow];
  rows.forEach(function (row, ri) {
    var bgColor = ri % 2 === 0 ? (COLORS.white || "FFFFFF") : (COLORS.bg || "F1F5F9");
    tableRows.push(row.map(function (cell) {
      return {
        text: String(cell),
        options: {
          fontSize: 10,
          align: "center",
          fill: { color: bgColor },
          color: COLORS.textDark || "222222",
        },
      };
    }));
  });

  sl.addTable(tableRows, {
    x: 0.5, y: contentStartY, w: tableW, colW: colW,
    rowH: 0.4,
    border: { type: "solid", color: COLORS.divider || "D4D1CA", pt: 0.5 },
    fontFace: FONTS.body, color: COLORS.textDark || "222222", valign: "middle",
  });

  var tableBottomY = contentStartY + (tableRows.length * 0.4) + 0.15;

  if (data.caption) {
    sl.addText(data.caption, {
      x: 0.5, y: tableBottomY, w: 9, h: 0.35,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      italic: true, align: "left", valign: "top",
    });
  }

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 5.0, w: 9, h: 0.3 });
  }
}

// =====================================================
// 17. CHART WITH CARDS
// =====================================================

/**
 * @param {object} data - {
 *   title, subtitle?,
 *   chart: { labels: [], datasets: [{ name, values: [] }] },
 *   cards: [{ heading, items: [string] }],
 *   sources?: [{ name, url }]
 * }
 */
function chartWithCards(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  var contentStartY = data.subtitle ? 1.3 : 1.1;

  var chartData = ((data.chart && data.chart.datasets) || []).map(function (dataset) {
    return {
      name: dataset.name,
      labels: data.chart.labels,
      values: dataset.values,
    };
  });

  var chartColors = [
    COLORS.accent || "3B82F6",
    COLORS.chartTeal || "20808D",
    COLORS.chartRust || "A84B2F",
    COLORS.chartGold || "FFC553",
  ];

  sl.addChart(deck.charts.BAR, chartData, {
    x: 0.5, y: contentStartY, w: 5, h: 3.3,
    showValue: true,
    dataLabelFontSize: 9,
    catAxisLabelFontSize: 10,
    valAxisLabelFontSize: 9,
    catAxisLabelFontFace: FONTS.body,
    valAxisLabelFontFace: FONTS.body,
    chartColors: chartColors,
    barDir: "col",
    barGrouping: "clustered",
    catGridLine: { style: "none" },
    valGridLine: { color: COLORS.divider || "D4D1CA", style: "dash" },
    showLegend: chartData.length > 1,
    legendFontSize: 9,
    legendFontFace: FONTS.body,
    valAxisHidden: false,
    chartArea: { fill: { color: COLORS.white || "FFFFFF" }, border: { color: COLORS.divider || "D4D1CA", pt: 0.5 }, roundedCorners: true },
    plotArea: { fill: { color: COLORS.white || "FFFFFF" } },
  });

  var sideCards = data.cards || [];
  var cardHeights = [1.55, 1.55];
  var cardYPositions = [contentStartY, contentStartY + 1.65];

  sideCards.slice(0, 2).forEach(function (card, ci) {
    var cardY = cardYPositions[ci];

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: 5.7, y: cardY, w: 3.8, h: cardHeights[ci],
      ...cardStyle(COLORS),
    });

    sl.addText((card && card.heading) ? card.heading : "", {
      x: 5.95, y: cardY + 0.1, w: 3.3, h: 0.35,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true, align: "left", valign: "middle",
    });

    var items = (card && card.items) ? card.items : [];
    items.forEach(function (item, j) {
      sl.addText([
        { text: "\u2022  ", options: { color: COLORS.accent || "3B82F6", bold: true } },
        { text: String(item), options: {} },
      ], {
        x: 5.95, y: cardY + 0.52 + j * 0.32, w: 3.3, h: 0.28,
        fontSize: 10, fontFace: FONTS.body, color: COLORS.textDark || "222222",
        align: "left", valign: "middle", shrinkText: true,
      });
    });
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 18. PROCESS FLOW
// =====================================================

/**
 * @param {object} data - {
 *   title, subtitle?,
 *   steps: [{ number, title, description }],
 *   sources?: [{ name, url }]
 * }
 */
function processFlow(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  var steps = data.steps || [];
  var numSteps = steps.length;
  var cols = gridColumns(numSteps, { margin: 0.5, gap: 0.3 });
  var boxY = 1.8;
  var boxH = 2.5;

  steps.forEach(function (step, i) {
    var col = cols[i];

    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: col.x, y: boxY, w: col.w, h: boxH,
      ...cardStyle(COLORS),
    });

    // Number circle
    sl.addShape(deck.shapes.OVAL, {
      x: col.x + (col.w - 0.5) / 2, y: boxY + 0.2, w: 0.5, h: 0.5,
      fill: { color: COLORS.accent || "3B82F6" },
    });
    sl.addText(String(step.number || i + 1), {
      x: col.x + (col.w - 0.5) / 2, y: boxY + 0.2, w: 0.5, h: 0.5,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.white || "FFFFFF",
      bold: true, align: "center", valign: "middle",
    });

    sl.addText(step.title || "", {
      x: col.x + 0.15, y: boxY + 0.85, w: col.w - 0.3, h: 0.45,
      fontSize: 13, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
      bold: true, align: "center", valign: "middle", shrinkText: true,
    });

    sl.addText(step.description || "", {
      x: col.x + 0.15, y: boxY + 1.38, w: col.w - 0.3, h: 0.95,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "center", valign: "top", shrinkText: true, lineSpacing: 14,
    });

    // Arrow between steps
    if (i < numSteps - 1) {
      sl.addText("\u2192", {
        x: col.x + col.w + 0.02, y: boxY + 0.9, w: 0.26, h: 0.4,
        fontSize: 20, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
        align: "center", valign: "middle",
      });
    }
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 4.85, w: 9, h: 0.3 });
  }
}

// =====================================================
// 19. QUOTE SLIDE
// =====================================================

/**
 * @param {object} data - {
 *   quote, attribution,
 *   stat?: { value, label },
 *   sources?: [{ name, url }]
 * }
 */
function quoteSlide(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  // Large opening quote mark
  sl.addText("\u201C", {
    x: 0.5, y: 0.6, w: 1.2, h: 1.2,
    fontSize: 80, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
    align: "left", valign: "middle",
  });

  var quoteW = data.stat ? 6.5 : 8.5;

  sl.addText(data.quote || "", {
    x: 1.5, y: 1.2, w: quoteW, h: 2.2,
    fontSize: 22, fontFace: FONTS.body, color: COLORS.textDark || "222222",
    italic: true, align: "left", valign: "top", shrinkText: true, lineSpacing: 30,
  });

  sl.addText(("\u2014 ") + (data.attribution || ""), {
    x: 1.5, y: 3.5, w: quoteW, h: 0.45,
    fontSize: 14, fontFace: FONTS.body, color: COLORS.textMid || "555555",
    align: "left", valign: "middle",
  });

  if (data.stat) {
    sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
      x: 7.8, y: 1.5, w: 1.8, h: 1.6,
      ...cardStyle(COLORS),
    });
    sl.addText(data.stat.value || "", {
      x: 7.8, y: 1.6, w: 1.8, h: 0.7,
      fontSize: 28, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
      bold: true, align: "center", valign: "middle",
    });
    sl.addText(data.stat.label || "", {
      x: 7.8, y: 2.35, w: 1.8, h: 0.55,
      fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "center", valign: "top", shrinkText: true,
    });
  }

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 5.1, w: 9, h: 0.3 });
  }
}

// =====================================================
// 20. MIXED DATA CARD
// =====================================================

/**
 * @param {object} data - {
 *   title, subtitle?,
 *   rows: [{ name, data, sub }],
 *   sources?: [{ name, url }]
 * }
 */
function mixedDataCard(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  sl.addText(data.title, {
    x: 0.7, y: 0.35, w: 8.6, h: 0.55,
    fontSize: 24, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.85, w: 8.6, h: 0.35,
      fontSize: 12, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  // Single tall card
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, {
    x: 0.4, y: 1.0, w: 9.2, h: 3.8,
    ...cardStyle(COLORS),
  });

  sl.addText(data.title, {
    x: 0.65, y: 1.1, w: 4, h: 0.4,
    fontSize: 15, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
    bold: true,
  });

  var rows = data.rows || [];
  rows.forEach(function (row, i) {
    var rowY = 1.6 + i * 0.58;

    sl.addText(row.name || "", {
      x: 0.65, y: rowY, w: 2.2, h: 0.26,
      fontSize: 11, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
      bold: true,
    });

    sl.addText(row.data || "", {
      x: 2.9, y: rowY, w: 6.4, h: 0.26,
      fontSize: 10.5, fontFace: FONTS.body, color: COLORS.accent || "3B82F6",
      bold: true,
    });

    if (row.sub) {
      sl.addText(row.sub, {
        x: 2.9, y: rowY + 0.24, w: 6.4, h: 0.22,
        fontSize: 9, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      });
    }

    // Subtle divider between rows (except last)
    if (i < rows.length - 1) {
      sl.addShape(deck.shapes.RECTANGLE, {
        x: 0.65, y: rowY + 0.52, w: 8.7, h: 0.005,
        fill: { color: COLORS.divider || "D4D1CA" },
      });
    }
  });

  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 5.0, w: 9, h: 0.3 });
  }
}

// =====================================================
// 21. COMPOSITE (multi-zone flexible layout)
// =====================================================

const ARRANGEMENTS = {
  "top-bottom": [
    { x: 0.5, y: 1.0, w: 9.0, h: 1.8 },
    { x: 0.5, y: 3.0, w: 9.0, h: 1.8 },
  ],
  "left-right": [
    { x: 0.5, y: 1.0, w: 4.3, h: 3.7 },
    { x: 5.2, y: 1.0, w: 4.3, h: 3.7 },
  ],
  "top-split-bottom": [
    { x: 0.5, y: 1.0, w: 9.0, h: 1.5 },
    { x: 0.5, y: 2.7, w: 4.3, h: 2.1 },
    { x: 5.2, y: 2.7, w: 4.3, h: 2.1 },
  ],
  "grid-2x2": [
    { x: 0.5, y: 1.0, w: 4.3, h: 1.7 },
    { x: 5.2, y: 1.0, w: 4.3, h: 1.7 },
    { x: 0.5, y: 2.9, w: 4.3, h: 1.7 },
    { x: 5.2, y: 2.9, w: 4.3, h: 1.7 },
  ],
  "top-bottom-bottom": [
    { x: 0.5, y: 1.0, w: 9.0, h: 1.2 },
    { x: 0.5, y: 2.4, w: 9.0, h: 1.2 },
    { x: 0.5, y: 3.8, w: 9.0, h: 1.0 },
  ],
};

function renderZone(deck, sl, zoneType, zoneData, rect, ds) {
  const { COLORS, FONTS } = ds;
  const x = rect.x;
  const y = rect.y;
  const w = rect.w;
  const h = rect.h;

  // Card background for the zone
  sl.addShape(deck.shapes.ROUNDED_RECTANGLE, Object.assign({ x: x, y: y, w: w, h: h }, cardStyle(COLORS)));

  switch (zoneType) {
    case "kpiRow": {
      const cards = zoneData.cards || [];
      const gap = 0.15;
      const cardW = (w - 0.4 - gap * (cards.length - 1)) / cards.length;
      cards.forEach(function(card, i) {
        const cx = x + 0.2 + i * (cardW + gap);
        sl.addText(String(card.value), {
          x: cx, y: y + 0.1, w: cardW, h: h * 0.55,
          fontSize: 24, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
          bold: true, align: "center", valign: "middle", shrinkText: true,
        });
        sl.addText(String(card.label), {
          x: cx, y: y + h * 0.55, w: cardW, h: h * 0.35,
          fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
          align: "center", valign: "top", shrinkText: true,
        });
      });
      break;
    }
    case "bulletCard": {
      const color = zoneData.color || COLORS.accent || "3B82F6";
      sl.addText(zoneData.heading || "", {
        x: x + 0.2, y: y + 0.1, w: w - 0.4, h: 0.35,
        fontSize: 13, fontFace: FONTS.heading, color: color,
        bold: true, align: "left", valign: "middle",
      });
      const runs = [];
      (zoneData.items || []).forEach(function(item) {
        runs.push({ text: "\u2022  ", options: { color: color, bold: true, fontSize: 11, fontFace: FONTS.body } });
        runs.push({ text: String(item), options: { fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark || "222222", breakLine: true } });
      });
      if (runs.length > 0) {
        sl.addText(runs, {
          x: x + 0.2, y: y + 0.5, w: w - 0.4, h: h - 0.6,
          valign: "top", shrinkText: true,
        });
      }
      break;
    }
    case "chartBar": {
      const chartColors = [COLORS.accent || "3B82F6", COLORS.chartTeal || "20808D", COLORS.chartRust || "A84B2F"];
      const chartData = (zoneData.datasets || []).map(function(d) {
        return { name: d.name, labels: zoneData.labels, values: d.values };
      });
      if (chartData.length > 0) {
        sl.addChart(deck.charts.BAR, chartData, {
          x: x + 0.1, y: y + 0.1, w: w - 0.2, h: h - 0.2,
          showValue: true, valueFontSize: 8, chartColors: chartColors,
          catAxisLabelFontSize: 9, valAxisLabelFontSize: 8,
          catGridLine: { style: "none" }, valGridLine: { color: COLORS.divider || "D4D1CA", style: "dash" },
          showLegend: chartData.length > 1, legendFontSize: 8,
        });
      }
      break;
    }
    case "chartLine": {
      const chartColors = [COLORS.accent || "3B82F6", COLORS.chartTeal || "20808D"];
      const chartData = (zoneData.datasets || []).map(function(d) {
        return { name: d.name, labels: zoneData.labels, values: d.values };
      });
      if (chartData.length > 0) {
        sl.addChart(deck.charts.LINE, chartData, {
          x: x + 0.1, y: y + 0.1, w: w - 0.2, h: h - 0.2,
          lineSmooth: true, showMarker: true, lineDataSymbolSize: 5,
          chartColors: chartColors,
          catAxisLabelFontSize: 9, valAxisLabelFontSize: 8,
          catGridLine: { style: "none" }, valGridLine: { color: COLORS.divider || "D4D1CA", style: "dash" },
          showLegend: chartData.length > 1, legendFontSize: 8,
        });
      }
      break;
    }
    case "dataTable": {
      const headers = zoneData.headers || [];
      const rows = zoneData.rows || [];
      const headerRow = headers.map(function(hdr) {
        return { text: hdr, options: { bold: true, color: COLORS.white || "FFFFFF", fill: { color: COLORS.accent || "3B82F6" }, fontSize: 10, align: "center" } };
      });
      const dataRows = rows.map(function(row) {
        return row.map(function(cell) {
          return { text: String(cell), options: { fontSize: 10, align: "center" } };
        });
      });
      const allRows = [headerRow].concat(dataRows);
      const colW = headers.map(function() { return (w - 0.4) / headers.length; });
      sl.addTable(allRows, {
        x: x + 0.2, y: y + 0.15, w: w - 0.4,
        colW: colW,
        border: { type: "solid", color: COLORS.divider || "D4D1CA", pt: 0.5 },
        fontFace: FONTS.body, color: COLORS.textDark || "222222", valign: "middle",
      });
      break;
    }
    case "textBlock": {
      sl.addText(zoneData.heading || "", {
        x: x + 0.2, y: y + 0.1, w: w - 0.4, h: 0.35,
        fontSize: 13, fontFace: FONTS.heading, color: COLORS.accent || "3B82F6",
        bold: true, align: "left",
      });
      sl.addText(String(zoneData.text || ""), {
        x: x + 0.2, y: y + 0.5, w: w - 0.4, h: h - 0.6,
        fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark || "222222",
        align: "left", valign: "top", shrinkText: true,
      });
      break;
    }
    case "quoteBlock": {
      sl.addText("\u201C", {
        x: x + 0.1, y: y, w: 0.5, h: 0.5,
        fontSize: 40, color: COLORS.accent || "3B82F6", fontFace: FONTS.heading,
      });
      sl.addText(String(zoneData.quote || ""), {
        x: x + 0.3, y: y + 0.3, w: w - 0.6, h: h - 0.7,
        fontSize: 13, fontFace: FONTS.body, color: COLORS.textDark || "222222",
        italic: true, align: "left", valign: "top", shrinkText: true,
      });
      if (zoneData.attribution) {
        sl.addText("\u2014 " + zoneData.attribution, {
          x: x + 0.3, y: y + h - 0.4, w: w - 0.6, h: 0.3,
          fontSize: 10, fontFace: FONTS.body, color: COLORS.textMid || "555555",
          align: "right",
        });
      }
      break;
    }
    default:
      // Unknown zone type — render as textBlock fallback
      sl.addText(String(zoneData.heading || zoneData.text || JSON.stringify(zoneData).substring(0, 200)), {
        x: x + 0.2, y: y + 0.2, w: w - 0.4, h: h - 0.4,
        fontSize: 11, fontFace: FONTS.body, color: COLORS.textDark || "222222",
        valign: "top", shrinkText: true,
      });
  }
}

/**
 * @param {object} data - { title, subtitle?, arrangement, zones: [{ type, data }], sources? }
 * arrangement: "top-bottom" | "left-right" | "top-split-bottom" | "grid-2x2" | "top-bottom-bottom"
 * zone types: "kpiRow" | "bulletCard" | "chartBar" | "chartLine" | "dataTable" | "textBlock" | "quoteBlock"
 */
function composite(deck, data, ds) {
  const { COLORS, FONTS } = ds;
  const sl = deck.addSlide();
  sl.background = { color: COLORS.bg || "F1F5F9" };

  // Title
  sl.addText(data.title || "", {
    x: 0.7, y: 0.2, w: 8.6, h: 0.45,
    fontSize: 22, fontFace: FONTS.heading, color: COLORS.textDark || "222222",
    bold: true, align: "left",
  });

  // Subtitle
  if (data.subtitle) {
    sl.addText(data.subtitle, {
      x: 0.7, y: 0.6, w: 8.6, h: 0.3,
      fontSize: 11, fontFace: FONTS.body, color: COLORS.textMid || "555555",
      align: "left",
    });
  }

  // Get arrangement rects
  const arrangement = data.arrangement || "top-bottom";
  const rects = ARRANGEMENTS[arrangement] || ARRANGEMENTS["top-bottom"];
  const zones = data.zones || [];

  // Render each zone
  zones.forEach(function(zone, i) {
    if (i >= rects.length) return; // skip extra zones beyond arrangement capacity
    renderZone(deck, sl, zone.type, zone.data || {}, rects[i], ds);
  });

  // Sources
  const src = sourceText(data.sources, COLORS, FONTS);
  if (src.length > 0) {
    sl.addText(src, { x: 0.5, y: 5.0, w: 9, h: 0.3 });
  }
}

// =====================================================
// MODULE EXPORTS
// =====================================================

module.exports = {
  titleSlide,
  tableOfContents,
  sectionDivider,
  kpiCards,
  twoColumn,
  chartBar,
  chartLine,
  chartPie,
  iconGrid,
  comparison,
  timeline,
  closingSlide,
  // NEW
  statsWithContext,
  dualBulletCards,
  brandCards,
  dataTable,
  chartWithCards,
  processFlow,
  quoteSlide,
  mixedDataCard,
  composite,
};
