#!/usr/bin/env node
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const components = require(path.join(__dirname, "slide_components.js"));

// =====================================================
// COLOR CONTRAST SAFETY LAYER
// =====================================================

/** Parse 6-char hex to {r, g, b} */
function hexToRgb(hex) {
  const h = String(hex).replace(/^#/, "").slice(0, 6);
  const num = parseInt(h, 16);
  if (isNaN(num)) return { r: 0, g: 0, b: 0 };
  return { r: (num >> 16) & 255, g: (num >> 8) & 255, b: num & 255 };
}

/** Relative luminance (WCAG 2.1) */
function luminance(rgb) {
  const [rs, gs, bs] = [rgb.r, rgb.g, rgb.b].map(function (c) {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
}

/** Contrast ratio between two hex colors (1:1 to 21:1) */
function contrastRatio(hex1, hex2) {
  const l1 = luminance(hexToRgb(hex1));
  const l2 = luminance(hexToRgb(hex2));
  const lighter = Math.max(l1, l2);
  const darker = Math.min(l1, l2);
  return (lighter + 0.05) / (darker + 0.05);
}

/** Is this color "dark"? (luminance < 0.35) */
function isDark(hex) {
  return luminance(hexToRgb(hex)) < 0.35;
}

/** Sanitize hex: strip #, truncate to 6 chars, validate */
function sanitizeHex(hex) {
  if (!hex || typeof hex !== "string") return null;
  const clean = hex.replace(/^#/, "").slice(0, 6);
  if (!/^[0-9A-Fa-f]{6}$/.test(clean)) return null;
  return clean;
}

/** Validate and fix designSystem colors for safe contrast */
function sanitizeDesignSystem(ds) {
  if (!ds || !ds.COLORS) return ds;
  const C = ds.COLORS;

  // Sanitize all hex values (strip #, fix 8-char, validate)
  Object.keys(C).forEach(function (key) {
    if (typeof C[key] === "string") {
      const clean = sanitizeHex(C[key]);
      if (clean) C[key] = clean;
    }
  });

  // Ensure essential colors exist
  if (!C.white) C.white = "FFFFFF";
  if (!C.textDark) C.textDark = "222222";
  if (!C.textMid) C.textMid = "555555";
  if (!C.textLight) C.textLight = "888888";
  if (!C.bg) C.bg = "F1F5F9";
  if (!C.divider) C.divider = "D4D1CA";

  // RULE 1: textDark must be readable on bg (min 4.5:1)
  if (contrastRatio(C.textDark, C.bg) < 4.5) {
    console.warn("[contrast] textDark/bg contrast too low, forcing textDark=222222");
    C.textDark = "222222";
  }

  // RULE 2: textDark must be readable on white cards
  if (contrastRatio(C.textDark, C.white) < 4.5) {
    console.warn("[contrast] textDark/white contrast too low, forcing textDark=222222");
    C.textDark = "222222";
  }

  // RULE 3: accent must be visible on bg (min 3:1 for large text)
  if (C.accent && contrastRatio(C.accent, C.bg) < 3) {
    console.warn("[contrast] accent/bg contrast too low, darkening accent");
    // Darken accent by reducing each channel by 30%
    const rgb = hexToRgb(C.accent);
    const darken = function (v) { return Math.max(0, Math.round(v * 0.6)); };
    C.accent = [darken(rgb.r), darken(rgb.g), darken(rgb.b)]
      .map(function (v) { return v.toString(16).padStart(2, "0"); }).join("");
  }

  // RULE 4: accent must be visible on white cards (min 3:1)
  if (C.accent && contrastRatio(C.accent, C.white) < 3) {
    console.warn("[contrast] accent/white contrast too low, darkening accent");
    const rgb = hexToRgb(C.accent);
    const darken = function (v) { return Math.max(0, Math.round(v * 0.6)); };
    C.accent = [darken(rgb.r), darken(rgb.g), darken(rgb.b)]
      .map(function (v) { return v.toString(16).padStart(2, "0"); }).join("");
  }

  // RULE 5: white text must be readable on primary (for title/closing slides)
  if (C.primary && contrastRatio(C.white, C.primary) < 4.5) {
    console.warn("[contrast] white/primary contrast too low, darkening primary");
    const rgb = hexToRgb(C.primary);
    const darken = function (v) { return Math.max(0, Math.round(v * 0.5)); };
    C.primary = [darken(rgb.r), darken(rgb.g), darken(rgb.b)]
      .map(function (v) { return v.toString(16).padStart(2, "0"); }).join("");
  }

  // RULE 6: white text must be readable on accent (for section dividers)
  if (C.accent && contrastRatio(C.white, C.accent) < 3) {
    console.warn("[contrast] white/accent contrast too low for dividers, darkening accent");
    const rgb = hexToRgb(C.accent);
    const darken = function (v) { return Math.max(0, Math.round(v * 0.5)); };
    C.accent = [darken(rgb.r), darken(rgb.g), darken(rgb.b)]
      .map(function (v) { return v.toString(16).padStart(2, "0"); }).join("");
  }

  // RULE 7: Ensure bg is actually light (luminance > 0.5), else reset
  if (isDark(C.bg)) {
    console.warn("[contrast] bg is too dark, resetting to F1F5F9");
    C.bg = "F1F5F9";
  }

  // Provide chart colors if missing
  if (!C.chartTeal) C.chartTeal = "20808D";
  if (!C.chartRust) C.chartRust = "A84B2F";
  if (!C.chartGold) C.chartGold = "FFC553";

  console.log("[contrast] Validated designSystem colors:", JSON.stringify(C));
  return ds;
}

// =====================================================
// LAYOUT DIVERSITY + DENSITY AUDIT
// =====================================================

/**
 * Report layout diversity + content density issues.
 * Returns a structured result so caller can persist/feed it back to LLM.
 */
function auditSlides(slides) {
  const counts = {};
  const issues = [];
  const perSlideIssues = {}; // slide_num → [issue strings]
  let prevLayout = null;
  let repeatRun = 1;
  let maxRepeat = 1;
  let worstLayout = null;

  function addIssue(slideNum, msg) {
    issues.push("Slide " + slideNum + ": " + msg);
    if (!perSlideIssues[slideNum]) perSlideIssues[slideNum] = [];
    perSlideIssues[slideNum].push(msg);
  }

  slides.forEach(function (slide, i) {
    const slideNum = i + 1;
    const layout = slide.layout;
    counts[layout] = (counts[layout] || 0) + 1;

    // Track consecutive repeats
    if (layout === prevLayout) {
      repeatRun += 1;
      if (repeatRun > maxRepeat) {
        maxRepeat = repeatRun;
        worstLayout = layout;
      }
      if (repeatRun >= 2) {
        addIssue(slideNum, "layout '" + layout + "' repeats " + repeatRun + "x in a row — change to different layout");
      }
    } else {
      repeatRun = 1;
    }
    prevLayout = layout;

    // Content density checks per layout type
    const d = slide.data || {};
    if (layout === "kpiCards" && (!d.cards || d.cards.length < 3)) {
      addIssue(slideNum, "kpiCards has only " + (d.cards ? d.cards.length : 0) + " cards (min 3 required) — add more KPI cards");
    }
    if (layout === "twoColumn") {
      const leftCount = (d.left && d.left.items) ? d.left.items.length : 0;
      const rightCount = (d.right && d.right.items) ? d.right.items.length : 0;
      if (leftCount < 3 || rightCount < 3) {
        addIssue(slideNum, "twoColumn sparse (" + leftCount + "/" + rightCount + " items, min 3 each) — add more bullet points");
      }
    }
    if (layout === "iconGrid" && (!d.items || d.items.length < 4)) {
      addIssue(slideNum, "iconGrid has only " + (d.items ? d.items.length : 0) + " items (min 4 required) — add more items");
    }
    if (layout === "dataTable" && (!d.rows || d.rows.length < 3)) {
      addIssue(slideNum, "dataTable has only " + (d.rows ? d.rows.length : 0) + " rows (min 3 required) — add more rows");
    }
    if (layout === "comparison") {
      const leftCount = (d.left && d.left.items) ? d.left.items.length : 0;
      const rightCount = (d.right && d.right.items) ? d.right.items.length : 0;
      if (leftCount < 3 || rightCount < 3) {
        addIssue(slideNum, "comparison sparse (" + leftCount + "/" + rightCount + " items, min 3 each) — add more points");
      }
    }
    if (layout === "chartBar" || layout === "chartLine") {
      const datasets = (d.chart && d.chart.datasets) || [];
      const labels = (d.chart && d.chart.labels) || [];
      if (labels.length < 3 || datasets.length === 0) {
        addIssue(slideNum, layout + " has insufficient data (" + labels.length + " labels, " + datasets.length + " datasets) — need at least 3 data points");
      }
      if (!d.insight) {
        addIssue(slideNum, layout + " missing 'insight' field — add chart interpretation");
      }
    }
    // Subtitle required on content slides
    if (["kpiCards","twoColumn","chartBar","chartLine","iconGrid","comparison","dataTable","statsWithContext","dualBulletCards","brandCards","chartWithCards","processFlow","mixedDataCard"].indexOf(layout) >= 0) {
      if (!d.subtitle) {
        addIssue(slideNum, layout + " missing subtitle — add descriptive subtitle");
      }
    }
  });

  // Layout usage diversity
  const uniqueLayouts = Object.keys(counts).length;
  const totalSlides = slides.length;
  const diversityRatio = uniqueLayouts / totalSlides;

  console.log("[audit] Total slides: " + totalSlides + ", unique layouts: " + uniqueLayouts + " (" + Math.round(diversityRatio * 100) + "% diverse)");
  console.log("[audit] Layout counts:", JSON.stringify(counts));

  const diversityWarning = diversityRatio < 0.4;
  if (diversityWarning) {
    console.warn("[audit] LOW diversity: only " + uniqueLayouts + " layouts for " + totalSlides + " slides");
  }
  if (maxRepeat >= 3) {
    console.warn("[audit] WORST repeat: '" + worstLayout + "' used " + maxRepeat + "x in a row");
  }
  if (issues.length > 0) {
    console.warn("[audit] " + issues.length + " quality issues:");
    issues.slice(0, 10).forEach(function (msg) { console.warn("  - " + msg); });
  }

  return {
    totalSlides: totalSlides,
    uniqueLayouts: uniqueLayouts,
    diversityRatio: diversityRatio,
    diversityWarning: diversityWarning,
    maxRepeat: maxRepeat,
    worstRepeatLayout: worstLayout,
    layoutCounts: counts,
    issues: issues,
    perSlideIssues: perSlideIssues,
    passed: issues.length === 0 && !diversityWarning && maxRepeat < 3,
  };
}

async function main() {
  const jsonPath = process.argv[2];
  if (!jsonPath) {
    console.error("Usage: node assembler.js <slides.json>");
    process.exit(1);
  }

  const spec = JSON.parse(fs.readFileSync(jsonPath, "utf-8"));
  const ds = sanitizeDesignSystem(spec.designSystem);
  const slides = spec.slides;
  const auditResult = auditSlides(slides);

  // Persist audit result next to the output so main.py can load it
  const auditPath = path.join(path.dirname(path.resolve(jsonPath)), "audit.json");
  try {
    fs.writeFileSync(auditPath, JSON.stringify(auditResult, null, 2));
  } catch (e) {
    console.warn("[audit] Could not write audit.json: " + e.message);
  }

  const deck = new pptxgen();
  deck.layout = "LAYOUT_16x9";
  deck.author = "AI Presentation Generator";

  let errors = [];
  slides.forEach((slide, i) => {
    const fn = components[slide.layout];
    if (!fn) {
      console.error(`[slide ${i + 1}] Unknown layout: ${slide.layout}`);
      errors.push(`Slide ${i + 1}: unknown layout '${slide.layout}'`);
      return;
    }
    try {
      fn(deck, slide.data, ds);
    } catch (e) {
      console.error(`[slide ${i + 1}] Error in ${slide.layout}: ${e.message}`);
      errors.push(`Slide ${i + 1} (${slide.layout}): ${e.message}`);
    }
  });

  if (errors.length > 0) {
    console.warn(`\nWarnings: ${errors.length} slide(s) had issues`);
  }

  const outputDir = path.dirname(path.resolve(jsonPath));
  const outputPath = path.join(outputDir, "output.pptx");
  await deck.writeFile({ fileName: outputPath });
  console.log(`PPTX saved: ${outputPath} (${slides.length} slides)`);
}

main().catch(e => {
  console.error("Fatal:", e.message);
  process.exit(1);
});
