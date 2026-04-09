#!/usr/bin/env node
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const components = require(path.join(__dirname, "slide_components.js"));

async function main() {
  const jsonPath = process.argv[2];
  if (!jsonPath) {
    console.error("Usage: node assembler.js <slides.json>");
    process.exit(1);
  }

  const spec = JSON.parse(fs.readFileSync(jsonPath, "utf-8"));
  const ds = spec.designSystem;
  const slides = spec.slides;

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
