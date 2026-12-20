// Nimmt die Szenen eines Videos mit Playwright auf (PHP-App mit Demo-Datenbank).
// Aufruf: node video/tools/record.cjs <szenen.json> <build-ordner> [szenen-id ...]
// Erwartet <build-ordner>/durations.json mit der Sprechdauer je Szene (Sekunden).
const { chromium } = require('playwright')
const fs = require('fs')
const path = require('path')

const APP = (process.env.DEMO_APP_URL || 'http://127.0.0.1:8080/').replace(/\/?$/, '/')
const PASSWORT = 'Demo-Passwort-2027'
const KONTEN = { julia: 'julia@demo.tub', trainer: 'trainer@demo.tub', admin: 'admin@demo.tub', orga: 'orga@demo.tub' }

const [scenesFile, buildDir, ...only] = process.argv.slice(2)
const video = JSON.parse(fs.readFileSync(scenesFile, 'utf8'))
const durations = JSON.parse(fs.readFileSync(path.join(buildDir, 'durations.json'), 'utf8'))
const HANDY = video.geraet === 'handy'
const VIEW = HANDY ? { width: 390, height: 844 } : { width: 1440, height: 810 }
const contextOptions = {
  viewport: VIEW,
  deviceScaleFactor: 1,
  isMobile: HANDY,
  hasTouch: HANDY,
  locale: 'de-DE',
  timezoneId: 'Europe/Berlin',
  userAgent: HANDY
    ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1'
    : undefined,
}
const seite = (p) => APP + 'index.php?p=' + p

// Sichtbarer Mauszeiger (PC) bzw. Tipp-Kreis (Handy). Die Zeigerposition überlebt Seitenwechsel.
const OVERLAY = `(() => {
  const handy = ${HANDY};
  const css = document.createElement('style');
  css.textContent = '.rec-cursor{position:fixed;z-index:2147483647;pointer-events:none;width:22px;height:22px;margin:-3px 0 0 -3px;transition:left .45s cubic-bezier(.4,0,.2,1),top .45s cubic-bezier(.4,0,.2,1)}' +
    '.rec-tap{position:fixed;z-index:2147483647;pointer-events:none;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;background:rgba(130,54,140,.35);border:3px solid rgba(130,54,140,.9);animation:rectap .6s ease-out forwards}' +
    '@keyframes rectap{from{transform:scale(.4);opacity:1}to{transform:scale(1.4);opacity:0}}';
  const add = () => {
    document.head.appendChild(css);
    if (!handy) {
      const c = document.createElement('div');
      c.className = 'rec-cursor';
      c.innerHTML = '<svg width="22" height="22" viewBox="0 0 22 22"><path d="M3 2l14 9-6 1.5L8 19z" fill="#111" stroke="#fff" stroke-width="1.5"/></svg>';
      const pos = JSON.parse(sessionStorage.getItem('recCursor') || '[720,420]');
      c.style.transition = 'none';
      c.style.left = pos[0] + 'px'; c.style.top = pos[1] + 'px';
      document.body.appendChild(c);
      requestAnimationFrame(() => { c.style.transition = ''; });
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
    sessionStorage.setItem('recCursor', JSON.stringify([e.clientX, e.clientY]));
    if (window.__recCursor) { window.__recCursor.style.left = e.clientX + 'px'; window.__recCursor.style.top = e.clientY + 'px'; }
  }, true);
})()`

const sleep = (ms) => new Promise((r) => setTimeout(r, ms))

async function settle(page, extra = 500) {
  await sleep(150)
  try {
    await page.waitForLoadState('load', { timeout: 15000 })
  } catch {}
  await sleep(extra)
}

async function login(browser, who) {
  const ctx = await browser.newContext(contextOptions)
  const page = await ctx.newPage()
  await page.goto(seite('login'))
  await page.fill('#email', KONTEN[who])
  await page.fill('#passwort', PASSWORT)
  await Promise.all([page.waitForURL(/p=uebersicht/), page.click('button[type=submit]')])
  const state = await ctx.storageState()
  await ctx.close()
  return state
}

// Mauszeiger sanft zum Element bewegen (nur PC)
async function moveTo(page, loc) {
  await loc.scrollIntoViewIfNeeded()
  await sleep(150)
  const box = await loc.boundingBox()
  if (!box) return
  const x = box.x + Math.min(box.width / 2, 80)
  const y = box.y + box.height / 2
  if (!HANDY) {
    await page.mouse.move(x, y, { steps: 18 })
    await sleep(350)
  }
}

async function clickLoc(page, loc, navigates = true) {
  await moveTo(page, loc)
  await loc.click()
  if (navigates) await settle(page)
}

const sichtbar = (loc) => loc.filter({ visible: true }).first()

// Sanft scrollen, bis der Text an der gewünschten Stelle steht (align: 0 = oben, 0.5 = Mitte)
async function smoothShow(page, text, align = 0.25) {
  const loc = sichtbar(page.getByText(text, { exact: false }))
  await loc.waitFor({ state: 'visible', timeout: 15000 })
  await loc.evaluate(async (el, align) => {
    const r = el.getBoundingClientRect()
    const target = scrollY + r.top - innerHeight * align
    scrollTo({ top: Math.max(0, target), behavior: 'smooth' })
    await new Promise((res) => setTimeout(res, 900))
  }, align)
  await sleep(300)
}

function label(page, text) {
  // Auswahl-Chips, Rollen-Schalter: das <label> mit genau diesem Text
  return sichtbar(page.locator('label').filter({ has: page.getByText(text, { exact: true }) }))
}

async function run(page, a) {
  switch (a.do) {
    case 'wait':
      return sleep(a.ms)
    case 'show':
      return smoothShow(page, a.text, a.align ?? 0.25)
    case 'scroll':
      await page.evaluate(async (y) => { scrollTo({ top: y, behavior: 'smooth' }); await new Promise((r) => setTimeout(r, 900)) }, a.y)
      return sleep(300)
    case 'hover':
      return moveTo(page, sichtbar(a.selector ? page.locator(a.selector) : page.getByText(a.text, { exact: false })))
    case 'nav':
      return clickLoc(page, sichtbar(page.locator('.bottom-nav a').filter({ hasText: a.label })))
    case 'link':
      return clickLoc(page, sichtbar(page.getByRole('link', { name: a.name, exact: a.exact ?? false })))
    case 'button':
      return clickLoc(page, sichtbar(page.getByRole('button', { name: a.name, exact: a.exact ?? false })), a.navigates ?? true)
    case 'tap':
      return clickLoc(page, sichtbar(page.locator(a.selector)), a.navigates ?? true)
    case 'open':
      // <details> aufklappen (z. B. Export-Menü, „Passwort vergessen?“)
      return clickLoc(page, sichtbar(page.locator('summary').filter({ hasText: a.text })), false)
    case 'choose':
      return clickLoc(page, label(page, a.text), false)
    case 'check':
      return clickLoc(page, sichtbar(page.locator('label.check').filter({ hasText: a.text })), false)
    case 'fill': {
      const loc = sichtbar(page.getByLabel(a.label, { exact: false }))
      await clickLoc(page, loc, false)
      await loc.fill('')
      await loc.pressSequentially(String(a.value), { delay: 55 })
      return sleep(350)
    }
    case 'set': {
      // Zahl, Datum, Uhrzeit: Feld anklicken und Wert direkt setzen
      const loc = sichtbar(page.getByLabel(a.label, { exact: false }))
      await clickLoc(page, loc, false)
      // "heute+18" = Datum in 18 Tagen, damit die Szene nie in der Vergangenheit liegt
      const m = /^heute\+(\d+)$/.exec(String(a.value))
      const wert = m ? new Date(Date.now() + Number(m[1]) * 86400000).toISOString().slice(0, 10) : String(a.value)
      await loc.fill(wert)
      return sleep(450)
    }
    case 'select': {
      const loc = sichtbar(page.getByLabel(a.label, { exact: false }))
      await clickLoc(page, loc, false)
      await loc.selectOption({ label: a.option })
      return sleep(500)
    }
    case 'upload': {
      const loc = page.locator('input[type="file"]').first()
      await moveTo(page, loc)
      await loc.setInputFiles(path.resolve(a.file))
      return sleep(700)
    }
    default:
      throw new Error('Unbekannte Aktion: ' + a.do)
  }
}

;(async () => {
  // LANG sorgt für deutsche Datums- und Zeitfelder (TT.MM.JJJJ, 24 Stunden)
  const browser = await chromium.launch({ args: ['--lang=de-DE'], env: { ...process.env, LANG: 'de_DE.UTF-8', LANGUAGE: 'de' } })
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
      recordVideo: { dir: tmp, size: VIEW },
    })
    await ctx.addInitScript(OVERLAY)
    const page = await ctx.newPage()
    // Rückfragen („wirklich …?“) nach kurzer Pause bestätigen
    page.on('dialog', (d) => setTimeout(() => d.accept().catch(() => {}), 900))
    const t0 = Date.now()
    await page.goto(seite(s.start || 'login'))
    await settle(page, 900)
    if (s.als) await page.locator('.bottom-nav').waitFor({ state: 'attached', timeout: 15000 })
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
