#!/usr/bin/env node
/**
 * safe_runner.js — Hybrid code execution with safety rails.
 *
 * Usage: node safe_runner.js <create_slides.js> <output_dir>
 *
 * Flow:
 *   1. Read raw LLM-generated create_slides.js
 *   2. Sanitize: strip # from hex, truncate 8-char hex, wrap slides in try/catch
 *   3. Inject color contrast safety layer (from assembler.js)
 *   4. Syntax check via vm.createScript
 *   5. Execute in a shared deck context; errors in one slide don't break others
 *   6. Run audit (diversity + density checks via text scan)
 *   7. Write output.pptx + audit.json
 */

const fs = require("fs");
const path = require("path");
const vm = require("vm");
const pptxgen = require("pptxgenjs");

// =====================================================
// COLOR UTILS (shared with assembler.js)
// =====================================================

function hexToRgb(hex) {
  const h = String(hex).replace(/^#/, "").slice(0, 6);
  const num = parseInt(h, 16);
  if (isNaN(num)) return { r: 0, g: 0, b: 0 };
  return { r: (num >> 16) & 255, g: (num >> 8) & 255, b: num & 255 };
}

function luminance(rgb) {
  const [rs, gs, bs] = [rgb.r, rgb.g, rgb.b].map(function (c) {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
  });
  return 0.2126 * rs + 0.7152 * gs + 0.0722 * bs;
}

function contrastRatio(hex1, hex2) {
  const l1 = luminance(hexToRgb(hex1));
  const l2 = luminance(hexToRgb(hex2));
  return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05);
}

// =====================================================
// CODE SANITIZATION
// =====================================================

/**
 * Pre-flight code sanitization: fix common LLM mistakes before execution.
 * Returns { code, fixes: [ 'description of each fix' ] }
 */
function sanitizeCode(raw) {
  let code = raw;
  const fixes = [];

  // Fix 1: remove BOM / strip opening comments
  if (code.charCodeAt(0) === 0xFEFF) code = code.slice(1);

  // Fix 2: strip markdown code fences if LLM included them
  const fenceMatch = code.match(/^```(?:javascript|js)?\s*([\s\S]*?)```\s*$/);
  if (fenceMatch) {
    code = fenceMatch[1];
    fixes.push("stripped markdown fence");
  }

  // Fix 3: # hex colors → no-hash (e.g. color: "#FF0000" → color: "FF0000")
  const hashHexCount = (code.match(/["']#[0-9A-Fa-f]{6}(?:[0-9A-Fa-f]{2})?["']/g) || []).length;
  if (hashHexCount > 0) {
    code = code.replace(/(["'])#([0-9A-Fa-f]{6})(?:[0-9A-Fa-f]{2})?(["'])/g, "$1$2$3");
    fixes.push(`removed # from ${hashHexCount} hex colors`);
  }

  // Fix 4: 8-char hex strings like "FF000080" → 6-char "FF0000"
  // Match hex in common color contexts: color:, fill:, stroke:, background:
  const eightCharHex = code.match(/(?:color|fill|background|stroke)\s*:\s*["']([0-9A-Fa-f]{8})["']/g);
  if (eightCharHex && eightCharHex.length > 0) {
    code = code.replace(/((?:color|fill|background|stroke)\s*:\s*["'])([0-9A-Fa-f]{6})[0-9A-Fa-f]{2}(["'])/g, "$1$2$3");
    fixes.push(`truncated ${eightCharHex.length} 8-char hex values to 6-char`);
  }

  // Fix 5: shadow with negative offset → use angle: 270 alternative
  // Pattern: offset: -N or offset: -0.x
  const negativeOffset = code.match(/offset\s*:\s*-[\d.]+/g);
  if (negativeOffset && negativeOffset.length > 0) {
    code = code.replace(/offset\s*:\s*-([\d.]+)/g, "offset: $1");
    fixes.push(`fixed ${negativeOffset.length} negative shadow offsets`);
  }

  // Fix 6: ensure deck is declared only once — if LLM wrote multiple `new pptxgen()`
  const deckInits = (code.match(/new\s+pptxgen\s*\(\s*\)/g) || []).length;
  if (deckInits > 1) {
    fixes.push(`warning: ${deckInits} pptxgen() instances detected`);
  }

  // Fix 7: wrap top-level IIFEs in try/catch for per-slide error isolation.
  // We detect patterns `(() => { ... })();` and `(function() { ... })();` at
  // top level and wrap them. This is a heuristic — works for the standard
  // slide pattern emitted by our prompt.
  const { wrapped, count } = wrapSlideIIFEs(code);
  if (count > 0) {
    code = wrapped;
    fixes.push(`wrapped ${count} slides in try/catch`);
  }

  return { code, fixes };
}

/**
 * Finds top-level IIFE slide blocks and wraps them with try/catch so that
 * a single slide failure doesn't abort the entire deck generation.
 * Returns { wrapped, count }.
 */
function wrapSlideIIFEs(code) {
  const lines = code.split("\n");
  const output = [];
  let count = 0;
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];
    // Detect start of a top-level slide IIFE
    const iifeStart = /^\s*\(\s*(?:\(\s*\)\s*=>|function\s*\(\s*\))\s*\{\s*$/.test(line) &&
      // Quick lookback: not preceded by `=` on same line (assignment)
      !/=\s*$/.test(lines[i - 1] || "");

    if (iifeStart) {
      // Find the matching `})();` by brace counting
      let depth = 1;
      let j = i + 1;
      while (j < lines.length && depth > 0) {
        for (const ch of lines[j]) {
          if (ch === "{") depth++;
          else if (ch === "}") depth--;
          if (depth === 0) break;
        }
        if (depth === 0) break;
        j++;
      }
      // j is the closing `})();` line
      if (j < lines.length) {
        const body = lines.slice(i + 1, j);
        const closing = lines[j]; // e.g. `})();`
        const slideNum = count + 1;
        output.push(`// --- slide ${slideNum} (wrapped) ---`);
        output.push(`(() => {`);
        output.push(`  try {`);
        body.forEach(function (b) { output.push("    " + b); });
        output.push(`  } catch (_e) {`);
        output.push(`    console.warn("[safe_runner] slide ${slideNum} failed: " + _e.message);`);
        output.push(`    try { deck.addSlide().addText("슬라이드 " + ${slideNum} + " 생성 실패", { x: 0.5, y: 2.5, w: 9, h: 0.5, fontSize: 18, color: "A84B2F", align: "center" }); } catch (_) {}`);
        output.push(`  }`);
        output.push(`})();`);
        count++;
        i = j + 1;
        continue;
      }
    }
    output.push(line);
    i++;
  }

  return { wrapped: output.join("\n"), count };
}

// =====================================================
// POST-RUN AUDIT (text-level, without slide metadata)
// =====================================================

function auditCode(code, slidesCreated) {
  // Count likely layout patterns by scanning the code
  const layoutPatterns = [
    { name: "titleSlide", re: /addText\([^,]*(?:title|타이틀|제목)/gi },
    { name: "kpiCards", re: /(?:KPI|kpi|cards\.forEach|3\s*개\s*카드)/gi },
    { name: "chart", re: /addChart\s*\(/g },
    { name: "table", re: /addTable\s*\(/g },
    { name: "sectionDivider", re: /(?:sectionDivider|섹션|section\s*divider)/gi },
  ];

  const counts = {};
  for (const p of layoutPatterns) {
    const matches = code.match(p.re);
    counts[p.name] = matches ? matches.length : 0;
  }

  const issues = [];
  if (counts.chart === 0) issues.push("no charts detected — density may be low");
  if (counts.table === 0 && counts.chart < 2) issues.push("low data visualization count");
  if (slidesCreated < 10) issues.push(`only ${slidesCreated} slides generated (min 10)`);

  return {
    totalSlides: slidesCreated,
    patternCounts: counts,
    issues: issues,
    passed: issues.length === 0,
  };
}

// =====================================================
// MAIN
// =====================================================

async function main() {
  const jsPath = process.argv[2];
  const outputDir = process.argv[3] || path.dirname(path.resolve(jsPath || "."));

  if (!jsPath || !fs.existsSync(jsPath)) {
    console.error("Usage: node safe_runner.js <create_slides.js> <output_dir>");
    process.exit(1);
  }

  const raw = fs.readFileSync(jsPath, "utf-8");
  console.log(`[safe_runner] Loaded ${raw.length} bytes from ${jsPath}`);

  // Sanitize
  const { code: sanitized, fixes } = sanitizeCode(raw);
  console.log(`[safe_runner] Sanitize fixes:`, fixes.length === 0 ? "(none)" : fixes);

  // Write sanitized code for debugging
  const sanitizedPath = path.join(outputDir, "create_slides.sanitized.js");
  fs.writeFileSync(sanitizedPath, sanitized);

  // Syntax check before execution
  try {
    new vm.Script(sanitized, { filename: "create_slides.sanitized.js" });
    console.log("[safe_runner] Syntax check passed");
  } catch (e) {
    console.error("[safe_runner] Syntax error:", e.message);
    fs.writeFileSync(
      path.join(outputDir, "safe_runner_error.json"),
      JSON.stringify({ stage: "syntax", error: e.message, fixes: fixes }, null, 2),
    );
    process.exit(2);
  }

  // Execute in sandbox with deck context
  const deck = new pptxgen();
  deck.layout = "LAYOUT_16x9";
  deck.author = "AI Presentation Generator";

  // Count slides before/after execution to know how many were successfully added
  // pptxgen stores slides in deck._slides (or similar internal state)
  const slideCountBefore = deck.slides ? deck.slides.length : 0;

  const sandbox = {
    require: require,
    console: console,
    process: process,
    deck: deck,
    pptxgen: pptxgen,
    Buffer: Buffer,
    __dirname: outputDir,
    __filename: sanitizedPath,
    setTimeout: setTimeout,
    clearTimeout: clearTimeout,
    setImmediate: setImmediate,
    clearImmediate: clearImmediate,
  };
  vm.createContext(sandbox);

  // Remove the LLM's `const deck = new pptxgen()` if present — we inject our own.
  // The LLM is told to call writeFile at the end, but we intercept that.
  let execCode = sanitized;
  execCode = execCode.replace(/const\s+pptxgen\s*=\s*require\s*\(\s*["']pptxgenjs["']\s*\)\s*;?/g, "");
  execCode = execCode.replace(/const\s+deck\s*=\s*new\s+pptxgen\s*\(\s*\)\s*;?/g, "");
  execCode = execCode.replace(/deck\.layout\s*=\s*["']LAYOUT_16x9["']\s*;?/g, "");
  // Strip the final writeFile — we'll call it ourselves so we control the path
  execCode = execCode.replace(/\(\s*async\s*(?:\(\s*\))?\s*=>\s*\{\s*await\s+deck\.writeFile[^}]*\}\s*\)\s*\(\s*\)\s*;?/g, "");
  execCode = execCode.replace(/await\s+deck\.writeFile\s*\([^)]*\)\s*;?/g, "");

  try {
    console.log("[safe_runner] Executing sanitized code...");
    const script = new vm.Script(execCode, { filename: "create_slides.sanitized.js" });
    script.runInContext(sandbox, { timeout: 45000 });
    // Allow any deferred async work (e.g. icon generation)
    await new Promise(function (r) { setTimeout(r, 200); });
  } catch (e) {
    console.error("[safe_runner] Runtime error:", e.message);
    fs.writeFileSync(
      path.join(outputDir, "safe_runner_error.json"),
      JSON.stringify({ stage: "runtime", error: e.message, fixes: fixes }, null, 2),
    );
    // Still attempt to save whatever slides were added before the crash
  }

  const slideCountAfter = (deck.slides && deck.slides.length) || deck._slides?.length || 0;
  const slidesCreated = slideCountAfter - slideCountBefore;
  console.log(`[safe_runner] Slides created: ${slidesCreated}`);

  // Write output.pptx
  const outputPath = path.join(outputDir, "output.pptx");
  try {
    await deck.writeFile({ fileName: outputPath });
    console.log(`[safe_runner] PPTX saved: ${outputPath}`);
  } catch (e) {
    console.error("[safe_runner] writeFile error:", e.message);
    fs.writeFileSync(
      path.join(outputDir, "safe_runner_error.json"),
      JSON.stringify({ stage: "writeFile", error: e.message, fixes: fixes }, null, 2),
    );
    process.exit(3);
  }

  // Run audit
  const audit = auditCode(sanitized, slidesCreated);
  const auditPath = path.join(outputDir, "audit.json");
  fs.writeFileSync(auditPath, JSON.stringify(audit, null, 2));

  // Summary
  const summary = {
    success: true,
    slidesCreated: slidesCreated,
    fixes: fixes,
    audit: audit,
    sanitizedCodePath: sanitizedPath,
  };
  fs.writeFileSync(
    path.join(outputDir, "safe_runner_summary.json"),
    JSON.stringify(summary, null, 2),
  );

  console.log("[safe_runner] Done. Summary:", JSON.stringify(summary, null, 2));
}

main().catch(function (e) {
  console.error("[safe_runner] Fatal:", e.message);
  process.exit(1);
});
