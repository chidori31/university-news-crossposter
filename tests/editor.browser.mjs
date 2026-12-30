// Optional integration test. Start in the repository root with Playwright available.
import { strict as assert } from 'node:assert'
import { spawnSync } from 'node:child_process'
import { readFile } from 'node:fs/promises'
import { createRequire } from 'node:module'
import test from 'node:test'
const engines = createRequire(import.meta.url)('playwright')
const engine = process.env.PLAYWRIGHT_BROWSER || 'chromium'
assert(['chromium', 'firefox', 'webkit'].includes(engine))
const pageURL = new URL('../docs/index.html', import.meta.url).href
const sample = (await readFile(new URL('../examples/workshop.txt', import.meta.url), 'utf8'))
  .replace(/\r\n/g, '\n').trimEnd()

function expected(cases) {
  const oracle = String.raw`
from dataclasses import asdict
import json, sys
from app.services.review import review

cases = json.load(sys.stdin)
print(json.dumps([{"format": "news-review/v1", **asdict(review(text, count))}
                  for text, count in cases]))
`
  const p = spawnSync(process.env.PYTHON || 'python', ['-X', 'utf8', '-c', oracle], {
    input: JSON.stringify(cases), encoding: 'utf8'
  })
  assert.equal(p.status, 0, p.stderr || String(p.error))
  return JSON.parse(p.stdout)
}

async function download(page) {
  const pending = page.waitForEvent('download')
  await page.locator('#download').click()
  const file = await pending
  assert.equal(file.suggestedFilename(), 'news-review.json')
  return JSON.parse(await readFile(await file.path(), 'utf8'))
}

async function editor(t, hash = '') {
  const browser = await engines[engine].launch({
    channel: engine === 'chromium' ? process.env.PLAYWRIGHT_CHANNEL || undefined : undefined
  })
  const page = await browser.newPage({viewport: {width: 390, height: 800}})
  const failures = []
  page.setDefaultTimeout(5000)
  page.on('pageerror', error => failures.push(error.message))
  page.on('console', message => {
    if (message.type() === 'error') failures.push(message.text())
  })
  await page.route(/^https?:/, route => {
    failures.push(route.request().url())
    return route.abort()
  })
  t.after(async () => {
    await browser.close()
    assert.deepEqual(failures, [])
  })
  await page.goto(pageURL + hash)
  return page
}

test('the actual browser export matches the Python review', async t => {
  const page = await editor(t)
  const cases = [
    [sample, 1],
    ['2 < 5 и 9 > 1\n\n<b>Курс</b> <i>в 17:00</i>', 0],
    ['<a href="https://example.org/?x=1&copy=2">Афиша</a>', 3],
    ["<a href='https://example.org/?a=b&amp;q=42'>A &amp; B</a>", 0],
    ['<a href="https://example.org/">  </a> __SAFE_LINK_0__', 2],
    ['<a href="https://example.org/?q=&quot;у">Открыть &lt;курс&gt;</a>', 0],
    ['<A HREF="http://example.org"><B>first</B>\nsecond</A>', 2],
    ['<small>keep the words</small> &lt;b&gt; &amp;lt; &#128640; &copy; &copycat;', 0],
    ['<img src="https://example.org/no-fetch"> <a href="file:note">note</a>', 1],
    ['&#11; &#13; &#x7f; &#0; &semi; &#x80; &#xffff; &#x110000;', 0],
    ['Я'.repeat(1024), 1], ['Я'.repeat(1025), 1],
    ['🌱'.repeat(1024), 2], ['🌱'.repeat(1025), 2],
    ['<b>' + 'x'.repeat(1017) + '</b>', 1],
    ['&'.repeat(205), 1], ['x'.repeat(1025), 0],
    ['&#' + '1'.repeat(5000) + ';', 1]
  ]
  const results = expected(cases)
  assert.equal(await page.locator('#draft').inputValue(), sample)
  for (const [i, [text, count]] of cases.entries()) {
    if (i > 0) {
      await page.locator('#draft').fill(text)
      await page.locator('#attachments').fill(String(count))
    }
    const result = await download(page)
    assert.deepEqual(result, results[i], 'compare case ' + i)
    assert.equal(await page.locator('#plain').textContent(), result.plain)
    assert.equal(await page.locator('#source').textContent(), result.html)
    assert.equal(await page.locator('#visual a, #visual img, #visual [href], #visual [src]').count(), 0)
    if (result.telegram === 'caption') assert.equal(await page.locator('#tg').textContent(), 'Подпись')
    if (result.telegram === 'separate') assert.equal(await page.locator('#tg').textContent(), 'Отдельно')
  }
})

test('personal draft survives sample and language changes, only valid drafts export', async t => {
  const page = await editor(t, '#en')
  assert.equal(await page.locator('html').getAttribute('lang'), 'en')
  await page.locator('#personal').click()
  for (const value of ['', '  \n  ', 'a'.repeat(20001)]) {
    await page.locator('#draft').fill(value)
    for (const button of ['#download', '#copyHtml', '#copyText']) {
      assert(await page.locator(button).isDisabled())
    }
    assert.equal(await page.locator('#source').textContent(), '')
  }
  await page.locator('#draft').fill('Лекция 🌍')
  for (const value of ['', '0.5', '-1', '1000']) {
    await page.locator('#attachments').fill(value)
    assert(await page.locator('#download').isDisabled())
  }
  await page.locator('#attachments').fill('2')
  await page.locator('#more').click()
  await page.locator('#example').click()
  await page.locator('#language').click()
  await page.locator('html[lang=ru]').waitFor()
  assert.equal(await page.locator('#draft').inputValue(), sample)
  await page.locator('#personal').click()
  await page.locator('#less').click()
  assert.deepEqual(await download(page), expected([['Лекция 🌍', 2]])[0])
  assert.equal(new URL(page.url()).hash, '#ru')
  assert.equal(await page.locator('body').evaluate(() => localStorage.length + sessionStorage.length), 0)
})

test('toolbar and manual copy fallback work offline', async t => {
  const page = await editor(t)
  await page.evaluate(() => Object.defineProperty(navigator, 'clipboard', {value: undefined}))
  const draft = page.locator('#draft')
  await draft.fill('Лекция 19:00')
  await draft.evaluate(el => el.setSelectionRange(0, 6))
  await page.locator('#bold').click()
  assert.equal(await draft.inputValue(), '<b>Лекция</b> 19:00')
  await page.locator('#italic').click()
  assert.equal(await page.locator('#visual strong em').textContent(), 'Лекция')
  await draft.evaluate(el => el.setSelectionRange(el.value.length - 5, el.value.length))
  await page.locator('#link').click()
  await page.locator('#address').fill('example.org')
  await page.locator('#insert').click()
  assert(await page.locator('#urlError').isVisible())
  await page.locator('#address').fill('https://example.org/?a=1&b=2')
  await page.locator('#address').press('Enter')
  assert.equal(await page.locator('#visual span').textContent(), '19:00')
  const result = await download(page)
  assert.equal(result.plain, 'Лекция 19:00 (https://example.org/?a=1&b=2)')
  for (const [id, value] of [['#copyHtml', result.html], ['#copyText', result.plain]]) {
    await page.locator(id).click()
    assert.equal(await page.evaluate(() => getSelection().toString()), value)
  }
})

async function openText(page, buffer) {
  const chooser = page.waitForEvent('filechooser')
  await page.locator('#openTxt').click()
  await (await chooser).setFiles({name: 'notes.txt', mimeType: 'text/plain', buffer})
}

test('TXT keeps editable markup and line breaks through a reload', async t => {
  const page = await editor(t)
  const draft = page.locator('#draft')
  const text = '  <i>Открытый урок 🌱</i>\n\n<a href="https://example.org/a?x=1&b=2">Вход</a>\n'
  await draft.fill(text)
  const file = page.waitForEvent('download')
  await page.locator('#saveTxt').click()
  const saved = await file
  assert.equal(saved.suggestedFilename(), 'news-draft.txt')
  const buffer = await readFile(await saved.path())
  assert.equal(buffer.toString('utf8'), text)
  const cli = spawnSync(process.env.PYTHON || 'python',
    ['-m', 'app.preview', await saved.path(), '--json'], {encoding: 'utf8'})
  assert.equal(cli.status, 0, cli.stderr)
  await page.reload()
  assert.equal(await draft.inputValue(), sample)
  await openText(page, buffer)
  await page.locator('#personal[aria-pressed=true]').waitFor()
  assert.equal(await draft.inputValue(), text)
  assert.equal(await page.locator('#attachments').inputValue(), '0')
  assert.deepEqual(await download(page), JSON.parse(cli.stdout))
  await page.locator('#example').click()
  assert.equal(await draft.inputValue(), sample)
})

test('TXT protects edits during invalid imports, cancellation and tab changes', async t => {
  const page = await editor(t, '#en')
  await page.locator('#personal').click()
  const draft = page.locator('#draft')
  await draft.fill('Keep this')
  await page.locator('#attachments').fill('3')
  for (const bytes of [Buffer.from([0xff]), Buffer.alloc(80004), Buffer.from('Я'.repeat(20001))]) {
    await openText(page, bytes)
    await page.locator('#txtStatus').waitFor()
    assert.equal(await draft.inputValue(), 'Keep this')
    assert.equal(await page.locator('#attachments').inputValue(), '3')
    assert(await page.locator('#replaceTxt').isHidden())
  }
  const next = Buffer.from('\ufeffClass\r\n<i>12:00</i>\r')
  await page.locator('#example').click()
  await openText(page, next)
  await page.locator('#keepTxt').click()
  await page.locator('#personal').click()
  assert.equal(await draft.inputValue(), 'Keep this')
  assert.equal(await page.locator('#attachments').inputValue(), '3')
  await openText(page, next)
  await page.locator('#replaceTxt').waitFor()
  await draft.fill('Edited since import')
  assert(await page.locator('#replaceTxt').isHidden())
  await openText(page, next)
  await page.locator('#replaceTxt').click()
  assert.equal(await draft.inputValue(), 'Class\n<i>12:00</i>\n')
  assert.equal(await page.locator('#attachments').inputValue(), '0')
})

test('a late TXT read cannot overwrite a newer edit or a second file', async t => {
  const page = await editor(t)
  await page.locator('#personal').click()
  await page.evaluate(() => {
    const read = File.prototype.arrayBuffer
    File.prototype.arrayBuffer = function () {
      if (this.name !== 'slow.txt') return read.call(this)
      return new Promise(resolve => {
        window.finishRead = () => resolve(new TextEncoder().encode('Stale').buffer)
      })
    }
  })
  const slow = () => page.locator('#txtFile').setInputFiles({
    name: 'slow.txt', mimeType: 'text/plain', buffer: Buffer.from('Stale')
  })
  const draft = page.locator('#draft')
  await slow()
  await draft.fill('Keep this edit')
  await page.evaluate(() => window.finishRead())
  assert(await page.locator('#replaceTxt').isHidden())
  assert.equal(await draft.inputValue(), 'Keep this edit')
  await draft.fill('')
  await slow()
  await openText(page, Buffer.from('New file'))
  await page.locator('#txtStatus').waitFor()
  await page.evaluate(() => window.finishRead())
  assert.equal(await draft.inputValue(), 'New file')
  assert(await page.locator('#replaceTxt').isHidden())
})

test('formatting never cuts a tag or hides an existing link', async t => {
  const page = await editor(t, '#en')
  const draft = page.locator('#draft')
  const select = (a, b) => draft.evaluate((d, [a, b]) => d.setSelectionRange(a, b), [a, b])
  const text = '<b>Meet</b> at 9'
  await draft.fill(text)
  for (const [a, b] of [[3, text.length], [1, 2], [0, 7], [8, 8]]) {
    await select(a, b)
    await page.locator('#italic').press('Enter')
    assert.equal(await draft.inputValue(), text)
    assert.match(await page.locator('#markupNote').textContent(), /Select text/)
    assert.equal(await page.locator('#copyHtml').isEnabled(), true)
  }
  await select(0, text.length)
  await page.locator('#italic').press('Enter')
  assert.equal(await draft.inputValue(), '<i>' + text + '</i>')
  assert.equal(await page.locator('#markupNote').textContent(), '')

  const link = '<a href="https://example.org/a">Join</a>'
  await draft.fill(link)
  const pos = link.indexOf('Join')
  await select(pos, pos + 4)
  await page.locator('#bold').click()
  assert.equal(await draft.inputValue(), link)
  await select(0, link.length)
  await page.locator('#link').click()
  await page.locator('#address').fill('https://example.org/b')
  await page.locator('#insert').click()
  assert.equal(await draft.inputValue(), link)
  assert.ok(await page.locator('#urlError').isVisible())
  await page.locator('#cancel').click()
  await select(0, link.length)
  await page.locator('#bold').click()
  assert.equal(await draft.inputValue(), '<b>' + link + '</b>')
  assert.equal((await download(page)).plain, 'Join (https://example.org/a)')
})

test('finds the tag in the draft and keeps the original available', async t => {
  const page = await editor(t)
  const draft = page.locator('#draft')
  await page.locator('#personal').click()
  const bad = 'Лекция\n🚀 <B>люди<I>X</b>'
  await draft.fill(bad)
  const note = page.locator('#markupNote')
  assert.equal(await note.textContent(), 'Строка 2, знак 14. Перед </b> закройте </i>.')
  assert.equal(await draft.getAttribute('aria-invalid'), 'true')
  assert.equal(await page.locator('#copyHtml').isEnabled(), false)
  assert.equal(await page.locator('#copyText').isEnabled(), true)
  assert.equal(await page.locator('#saveTxt').isEnabled(), true)
  assert.deepEqual(await download(page), expected([[bad, 0]])[0])
  await page.locator('#language').click()
  await page.locator('html[lang=en]').waitFor()
  assert.equal(await note.textContent(), 'Line 2, column 14. Close </i> before </b>.')
  await page.locator('#locate').press('Enter')
  assert.equal(await draft.evaluate(d => document.activeElement === d), true)
  assert.equal(await draft.evaluate(d => d.value.slice(d.selectionStart, d.selectionEnd)), '</b>')
  await page.keyboard.insertText('</I></b>')
  assert.equal(await note.textContent(), '')
  assert.ok(await page.locator('#locate').isHidden())
  assert.ok(await page.locator('#copyHtml').isEnabled())
  assert.equal(await draft.getAttribute('aria-invalid'), 'false')
  for (const [input, message] of [
    ['</i>', 'Unexpected </i>.'],
    ['<B>', 'Missing </b>.'],
    ['<i><b>1</i>', 'Close </b> before </i>.']
  ]) {
    await draft.fill(input)
    assert.ok((await note.textContent()).endsWith(message))
  }
  for (const input of [
    '<b>&lt;i&gt;</B>', '<İ> <ı>',
    '<a href="https://example.org/"><i>Label</a>',
    '<b>'.repeat(2000) + 'X' + '</b>'.repeat(2000)
  ]) {
    await draft.fill(input)
    assert.equal(await note.textContent(), '')
    assert.ok(await page.locator('#copyHtml').isEnabled())
  }
})

test('select tag scrolls a long draft to the selected line', async t => {
  const page = await editor(t)
  const draft = page.locator('#draft')
  for (const pos of [0, 97, 197]) {
    const lines = Array.from({length: 200}, (_, i) => 'Line ' + i + (pos === i ? ' 🚨</i>' : ''))
    const text = lines.join('\n')
    await draft.fill(text)
    await draft.evaluate((d, last) => { d.scrollTop = last ? 0 : d.scrollHeight }, pos === 197)
    await page.locator('#locate').press('Enter')
    const visible = await draft.evaluate((d, line) => {
      const css = getComputedStyle(d)
      const row = parseFloat(css.lineHeight)
      const top = parseFloat(css.paddingTop) + row * line - d.scrollTop
      return top >= -1 && top + row <= d.clientHeight + 1
    }, pos)
    assert.ok(visible, 'Selected tag should be visible on line ' + (pos + 1))
    assert.equal(await draft.inputValue(), text)
    assert.equal(await draft.evaluate(d => d.value.slice(d.selectionStart, d.selectionEnd)), '</i>')
  }
})
