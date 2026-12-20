// Rendert HTML-Dateien zu PNG (1920x1080). Aufruf: node render.cjs <html> <png> [transparent] ...
const { chromium } = require('playwright')
;(async () => {
  const args = process.argv.slice(2)
  const browser = await chromium.launch()
  const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } })
  for (let i = 0; i < args.length; i += 3) {
    const [html, png, transparent] = args.slice(i, i + 3)
    await page.goto('file://' + html)
    await page.waitForTimeout(150)
    await page.screenshot({ path: png, omitBackground: transparent === '1' })
  }
  await browser.close()
})()
