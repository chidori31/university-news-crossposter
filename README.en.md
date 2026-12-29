# University News Crossposter

See what happens to one announcement across Telegram, MAX and VK. Review the formatted text, expanded URLs and attachment choices before publishing.

[Download the offline example](https://github.com/chidori31/university-news-crossposter/raw/refs/heads/main/examples/workshop.html) · [Sample draft](examples/workshop.txt) · [Русская версия](README.md)

**[1,024 characters](https://chidori31.github.io/chidori31/news/#draft-limit) or [1,025 characters](https://chidori31.github.io/chidori31/news/#draft-separate).** Compare two drafts with the same photo. One extra character moves the text from the Telegram caption into a separate message. This browser example shows how the editor would split the draft. It sends nothing.

![An offline review shows the HTML and plain text versions of the same draft. The VK card flags a media attachment.](docs/screenshots/review.png)

## Review a local draft

Run from the repository root with Python 3.12. The CLI uses the standard library only. The interface and example are in Russian.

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
