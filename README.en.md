# University News Crossposter

See what happens to one announcement across Telegram, MAX and VK. Review the formatted text, expanded URLs and attachment choices before publishing.

[**Try the editor →**](https://chidori31.github.io/university-news-crossposter/#en) · [Download the offline editor](https://github.com/chidori31/university-news-crossposter/raw/refs/heads/main/docs/index.html) · [Example report](examples/workshop.html) · [Русская версия](README.md)

[![The editor shows formatted text, a full link for VK and a warning about media](docs/screenshots/editor-en.png)](https://chidori31.github.io/university-news-crossposter/#en)

## Try your own text

1. Paste a draft into **My text** or choose **Open TXT**. Highlight words to format them or add a link.
2. Set the number of attachments. No files are needed. The Telegram caption counter includes the markup and HTML escapes the client would send.
3. Copy HTML for Telegram and MAX or plain text for VK. Download JSON for both versions, link destinations, attachment count and the three decisions.

**To resume later**, choose **Save TXT**. The UTF-8 file `news-draft.txt` includes your editable text, markup and link addresses. Open it again with **Open TXT** and set the attachment count. If **My text** already contains a draft, the editor asks before replacing it. **Keep draft** leaves your edits in the tab.

The same file works in the CLI. Place the file in the repository root and preview the post with one photo.

```sh
python -m app.preview news-draft.txt --attachments 1 --json
```

[The editor](docs/index.html) runs in one browser tab without Python, tokens, analytics or autosave. Switch between the sample, your own text and either language without losing edits. Save your result before reloading. **Save offline editor** downloads a clean copy without your draft. Use the Python command for inputs over 20,000 characters. The editor never follows pasted links or publishes content.

**[1,024 characters](https://chidori31.github.io/chidori31/news/#draft-limit) or [1,025 characters](https://chidori31.github.io/chidori31/news/#draft-separate).** Compare two drafts with the same photo. One extra character moves the text from the Telegram caption into a separate message. This browser example shows how the editor would split the draft. It sends nothing.

[Sample text](examples/workshop.txt) · [Python output](docs/screenshots/review.png)

## Catch crossed formatting tags

Paste `<b><i>Meet</b> at 9</i>` into the [editor](https://chidori31.github.io/university-news-crossposter/#en). The preview looks readable but the tags close in the wrong order. **Select tag** highlights `</b>` at column 11. Change the draft to `<i><b>Meet</b> at 9</i>` to keep the whole phrase italic and the first word bold.

The editor disables **Copy HTML** while this error is present. You can still save TXT, export the review as JSON or copy the VK text. The toolbar leaves the draft unchanged if a selection splits a tag or link. Select the text inside a pair of tags or include both tags.

```sh
python -m app.preview news-draft.txt --check-markup --json
```

With `--check-markup`, a formatting error reports the source line and column, exits with code 2 and writes no report. Without the flag the JSON format is unchanged. The offline HTML report locates the problem in the serialized HTML. This check covers `b` and `i` pairs. HTTP(S) link labels are flattened to plain text. The check never contacts a platform or verifies delivery.

## Review a local draft

Run from the repository root with Python 3.12. The CLI uses the standard library only. The CLI report and sample file are in Russian.

```sh
python -m app.preview --demo --attachments 1 --html review.html
python -m app.preview examples/workshop.txt --json
```

Open `review.html` offline. The HTML pane shows the link label. The VK version expands the URL in parentheses. Expand the disclosure under the HTML pane to inspect the serialized markup.

Pass a UTF-8 file or `-` for stdin. `--attachments` describes a count and does not read media files. Existing reports are never overwritten. The CLI imports no settings, database, scheduler or HTTP clients. Reports contain your text and URLs.

### Read the JSON

`news-review/v1` contains `html`, `plain`, the attachment count and the three decisions below.

| Field | Immediate publishing behavior |
| --- | --- |
| `telegram` | `text`, `caption` or `separate`. With media, this client uses a caption up to 1024 characters of formatted HTML and sends longer text separately. |
| `max` | `text` or `with_media`. Live delivery still needs verification with a configured MAX bot. |
| `vk` | `text` or `blocked`. Immediate publishing to VK is disabled when media is selected. |

These decisions describe the local adapters. The preview makes no requests to external platforms and cannot establish whether a bot has access or the message will be accepted.

### Try the local editor

Install `requirements.txt` in a fresh virtual environment. Run `python -m uvicorn app.main:app --host 127.0.0.1` and open [the editor](http://127.0.0.1:8000/create). **Сравнить форматы** opens the same comparison in a new tab using only the draft text and file count. Media stays in the editor.

Keep the application on loopback. The editor has no sign-in yet. Starting the web app processes scheduled entries in `app.db`. Use the offline CLI when reviewing a draft independently of the queue.

### Verify locally

```sh
python -m unittest discover -s tests -p test_review.py
python -m unittest discover -s tests
```

The full suite needs the pinned web dependencies. ASGI tests run in memory without a scheduler or live posting. See [formatting](app/services/formatter.py), [attachment rules](app/services/content_rules.py) and [the review renderer](app/services/review.py).

The optional browser tests compare downloaded JSON with Python’s `review()`. They reopen a saved TXT in the editor and CLI, cancel a replacement and simulate a file read finishing out of order. They also check language switching, inserting links and manual copying. Use Node.js 22+ and Python 3.12 from the repository root.

```sh
npm install --no-save --package-lock=false playwright@1.66.1
npx playwright install chromium
node --test tests/editor.browser.mjs
```

Set `PLAYWRIGHT_BROWSER` to `firefox` or `webkit` after installing the corresponding engine to run the same checks there.
