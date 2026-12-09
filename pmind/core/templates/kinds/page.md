---
kind: page
dest: artifact
floor: config
review_from: 400
stress: none
facts: warn
checks_off: []
---

# Kind: page

A rendered page: an artifact, a hub page, a shared HTML or markdown file. `core/scripts/ship.py` reads the front matter above; an `.html` file is kind page with no front matter.

- Dest `artifact`: bare lines when PERSONAL.md § Writing taste sets Bare lines: yes; on HTML nothing is rewritten in place, the prose is read through deslop.py `html_text`
- Floor `config`: config `writing.floorPercent`
- One fresh review agent from 400 words
