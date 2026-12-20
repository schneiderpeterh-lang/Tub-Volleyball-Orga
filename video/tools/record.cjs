// Nimmt die Szenen eines Videos mit Playwright auf (Demo-App + Test-Datenbank).
// Aufruf: node video/tools/record.cjs <szenen.json> <build-ordner> [szenen-id ...]
// Erwartet <build-ordner>/durations.json mit der Sprechdauer je Szene (Sekunden).
const { chromium } = require('playwright')
const fs = require('fs')
const path = require('path')

const APP = process.env.DEMO_APP_URL || 'http://localhost:8501/'
const PASSWORT = 'Demo-Passwort-2027'
const KONTEN = { julia: 'julia@demo.tub', trainer: 'trainer@demo.tub', admin: 'admin@demo.tub', orga: 'orga@demo.tub' }

const [scenesFile, buildDir, ...only] = process.argv.slice(2)
const video = JSON.parse(fs.readFileSync(scenesFile, 'utf8'))
const durations = JSON.parse(fs.readFileSync(path.join(buildDir, 'durations.json'), 'utf8'))
const HANDY = video.geraet === 'handy'
const VIEW = HANDY ? { width: 390, height: 844 } : { width: 1440, height: 810 }
const SCALE = HANDY ? 2 : 1
const contextOptions = {
  viewport: VIEW,
  deviceScaleFactor: SCALE,
  isMobile: HANDY,
  hasTouch: HANDY,
  locale: 'de-DE',
  timezoneId: 'Europe/Berlin',
  userAgent: HANDY
    ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
    : undefined,
}

// Sichtbarer Mauszeiger (PC) bzw. Tipp-Kreis (Handy) für die Aufnahme
const OVERLAY = `(() => {
  const handy = ${HANDY};
  const css = document.createElement('style');
  css.textContent = '.rec-cursor{position:fixed;z-index:2147483647;pointer-events:none;width:22px;height:22px;margin:-3px 0 0 -3px;transition:left .45s cubic-bezier(.4,0,.2,1),top .45s cubic-bezier(.4,0,.2,1)}' +
    '.rec-tap{position:fixed;z-index:2147483647;pointer-events:none;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:rgba(130,54,140,.35);border:3px solid rgba(130,54,140,.9);animation:rectap .6s ease-out forwards}' +
    '@keyframes rectap{from{transform:scale(.4);opacity:1}to{transform:scale(1.4);opacity:0}}' +
    '[data-testid="stStatusWidget"],[data-testid="stDecoration"]{visibility:hidden!important}';
  const add = () => {
    document.head.appendChild(css);
    if (!handy) {
      const c = document.createElement('div');
      c.className = 'rec-cursor';
      c.innerHTML = '<svg width="22" height="22" viewBox="0 0 22 22"><path d="M3 2l14 9-6 1.5L8 19z" fill="#111" stroke="#fff" stroke-width="1.5"/></svg>';
      c.style.left = '720px'; c.style.top = '420px';
      document.body.appendChild(c);
      window.__recCursor = c;
    }
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', add); else add();
  window.addEventListener('pointerdown', (e) => {
    const t = document.createElement('div'); t.className = 'rec-tap';
    t.style.left = e.clientX + 'px'; t.style.top = e.clientY + 'px';
    document.body.appendChild(t); setTimeout(() => t.remove(), 700);
  }, true);
  window.addEventListener('mousemove', (e) => {
    if (window.__recCursor) { window.__recCursor.style.left = e.clientX + 'px'; window.__recCursor.style.top = e.clientY + 'px'; }
  }, true);
})()`

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function settle(page, extra = 400) {
  await sleep(250)
  try {
    await page.waitForFunction(() => {
      const app = document.querySelector('[data-testid="stApp"]')
      return app && app.getAttribute('data-test-script-state') !== 'running'
    }, null, { timeout: 15000 })
  } catch {}
  await sleep(extra)
}

async function login(browser, who) {
  const ctx = await browser.newContext(contextOptions)
  const page = await ctx.newPage()
  await page.goto(APP)
  await settle(page, 800)
  await page.getByLabel('E-Mail', { exact: true }).first().fill(KONTEN[who])
  await page.getByLabel('Passwort', { exact: true }).first().fill(PASSWORT)
  await page.getByRole('button', { name: 'Einloggen' }).click()
  await settle(page, 1500)
  for (let i = 0; i < 20 && !(await ctx.cookies()).some((c) => c.name === 'tub_session'); i++) await sleep(300)
  const state = await ctx.storageState()
  await ctx.close()
  return state
}

// Mauszeiger sanft zum Element bewegen (nur PC)
async function moveTo(page, loc) {
  await loc.scrollIntoViewIfNeeded()
  const box = await loc.boundingBox()
  if (!box) return
  const x = box.x + Math.min(box.width / 2, 60)
  const y = box.y + box.height / 2
  if (!HANDY) {
    await page.mouse.move(x, y, { steps: 18 })
    await sleep(350)
  }
  return { x, y }
}

async function clickLoc(page, loc) {
  await moveTo(page, loc)
  await loc.click()
}

function widget(page, testid, label, nth = 0) {
  return page.locator(`[data-testid="${testid}"]`).filter({ has: page.getByText(label, { exact: true }) }).filter({ visible: true }).nth(nth)
}

async function smoothShow(page, text, align = 0.25) {
  const loc = page.getByText(text, { exact: false }).filter({ visible: true }).first()
  await loc.waitFor({ state: 'attached', timeout: 15000 })
  await loc.evaluate(async (el, align) => {
    const scroller = (() => {
      for (let p = el.parentElement; p; p = p.parentElement) {
        const s = getComputedStyle(p)
        if (/(auto|scroll)/.test(s.overflowY) && p.scrollHeight > p.clientHeight + 5) return p
      }
      return document.scrollingElement
    })()
    const r = el.getBoundingClientRect()
    const sr = scroller === document.scrollingElement ? { top: 0, height: innerHeight } : scroller.getBoundingClientRect()
    const target = scroller.scrollTop + (r.top - sr.top) - sr.height * align
    scroller.scrollTo({ top: Math.max(0, target), behavior: 'smooth' })
    await new Promise((res) => setTimeout(res, 900))
  }, align)
  await sleep(300)
}

async function run(page, a) {
  const n = a.nth ?? 0
  switch (a.do) {
    case 'wait':
      return sleep(a.ms)
    case 'show':
      return smoothShow(page, a.text, a.align ?? 0.25)
    case 'hover': {
      const loc = a.selector
        ? page.locator(a.selector).filter({ visible: true }).first()
        : page.getByText(a.text, { exact: false }).filter({ visible: true }).first()
      await moveTo(page, loc)
      return
    }
    case 'tab':
      await clickLoc(page, page.getByRole('tab', { name: a.name }))
      return settle(page)
    case 'button':
      await clickLoc(page, page.getByRole('button', { name: a.name }).filter({ visible: true }).nth(n))
      return settle(page, 700)
    case 'expander':
      await clickLoc(page, page.locator('summary').filter({ hasText: a.text }).first())
      return settle(page, 600)
    case 'check':
      await clickLoc(page, page.getByText(a.text, { exact: false }).filter({ visible: true }).first())
      return sleep(500)
    case 'fill': {
      const loc = page.getByLabel(a.label, { exact: true }).filter({ visible: true }).nth(n)
      await clickLoc(page, loc)
      await loc.fill('')
      await loc.pressSequentially(a.value, { delay: 55 })
      return sleep(350)
    }
    case 'number': {
      const loc = page.getByLabel(a.label, { exact: true }).filter({ visible: true }).nth(n)
      await clickLoc(page, loc)
      await loc.fill(String(a.value))
      return sleep(400)
    }
    case 'select': {
      const box = widget(page, 'stSelectbox', a.label, n)
      await clickLoc(page, box.locator('[role="combobox"]').first())
      await sleep(500)
      await clickLoc(page, page.getByRole('option', { name: a.option, exact: true }).first())
      return settle(page, 400)
    }
    case 'multiselect': {
      const box = widget(page, 'stMultiSelect', a.label, n)
      await clickLoc(page, box.locator('[role="combobox"]').first())
      await sleep(500)
      await clickLoc(page, page.getByRole('option', { name: a.option, exact: true }).first())
      await sleep(300)
      await page.keyboard.press('Escape')
      return settle(page, 400)
    }
    case 'upload':
      await page.locator('input[type="file"]').first().setInputFiles(path.resolve(a.file))
      return settle(page, 800)
    case 'nav': {
      if (HANDY) {
        const opener = page.locator('[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"] button').first()
        await clickLoc(page, opener)
        await sleep(700)
      }
      await clickLoc(page, page.locator('[data-testid="stSidebarNav"] a').filter({ hasText: a.page }).first())
      return settle(page, 800)
    }
    default:
      throw new Error('Unbekannte Aktion: ' + a.do)
  }
}

;(async () => {
  const browser = await chromium.launch()
  const states = {}
  const meta = fs.existsSync(path.join(buildDir, 'recordings.json'))
    ? JSON.parse(fs.readFileSync(path.join(buildDir, 'recordings.json'), 'utf8'))
    : {}
  const recDir = path.join(buildDir, 'rec')
  fs.mkdirSync(recDir, { recursive: true })

  for (const s of video.szenen) {
    if (s.karte) continue
    if (only.length && !only.includes(s.id)) continue
    if (s.als && !states[s.als]) states[s.als] = await login(browser, s.als)

    const tmp = path.join(recDir, 'tmp-' + s.id)
    fs.rmSync(tmp, { recursive: true, force: true })
    const ctx = await browser.newContext({
      ...contextOptions,
      storageState: s.als ? states[s.als] : undefined,
      // Playwright nimmt in CSS-Pixeln auf (deviceScaleFactor zählt nicht), daher Größe = Viewport
      recordVideo: { dir: tmp, size: { width: VIEW.width, height: VIEW.height } },
    })
    await ctx.addInitScript(OVERLAY)
    const page = await ctx.newPage()
    const t0 = Date.now()
    await page.goto(APP + (s.start || ''))
    await settle(page, 1200)
    if (s.als) await page.getByText('Ausloggen').first().waitFor({ state: 'attached', timeout: 15000 })
    const tReady = Date.now()
    console.log(`▶ ${s.id} ${s.titel}`)
    for (const a of s.aktionen || []) {
      try {
        await run(page, a)
      } catch (e) {
        console.error(`  ✗ ${s.id}: ${JSON.stringify(a)} – ${e.message.split('\n')[0]}`)
        await page.screenshot({ path: path.join(buildDir, `fehler-${s.id}.png`) })
        throw e
      }
    }
    // mindestens so lange aufnehmen, wie der Sprechtext dauert
    const want = ((durations[s.id] ?? 5) + 1.0) * 1000
    const elapsed = Date.now() - tReady
    if (elapsed < want) await sleep(want - elapsed)
    const tEnd = Date.now()
    const vid = page.video()
    await ctx.close()
    const out = path.join(recDir, s.id + '.webm')
    await vid.saveAs(out)
    fs.rmSync(tmp, { recursive: true, force: true })
    meta[s.id] = { file: out, trimStart: (tReady - t0) / 1000, length: (tEnd - tReady) / 1000 }
    console.log(`  ✓ ${((tEnd - tReady) / 1000).toFixed(1)} s`)
  }
  fs.writeFileSync(path.join(buildDir, 'recordings.json'), JSON.stringify(meta, null, 2))
  await browser.close()
})().catch((e) => {
  console.error(e)
  process.exit(1)
})
