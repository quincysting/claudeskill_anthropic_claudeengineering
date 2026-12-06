# Contributing

Corrections are the most useful contribution, especially where a product change has made a card
out of date.

## Rules for card content

- Cite the official page. Every claim in *Recommended design*, *Build it*, *Verify* and
  *Pitfalls* must rest on an Anthropic page listed in the card's `official_refs`, by its source id
  (`cc:hooks`, `api:build-with-claude/prompt-caching`, ...). Never write a docs link by hand. After
  adding an id, refresh the shipped catalog:
  `python tools/catalog.py select --catalog tools/data/catalog_all.json --cards plugin/skills/agent-builder-playbook/scenarios --references plugin/skills/agent-builder-playbook/references --out plugin/skills/agent-builder-playbook/references/sources.json`.
  If the page is too new to be in `tools/data/catalog_all.json`, say so in the pull request.
- Label practice. Advice from books, talks or your own experience goes only under *From practice*,
  with its source, and must not contradict the docs. A new book needs a row in
  `references/books.md`; the cards gate fails without one.
- Write it yourself. Do not copy a run of 10 or more words from any source. Short quotes from
  the official docs are fine when the exact wording matters, such as a setting name or an error
  message.
- Never invent a setting key, hook event, flag or limit. If the docs do not show it, leave it out.
- Update `verified_on` in the card's front matter when you re-check it.

## Checks to run

From the repository root, with Python 3.9 or later and nothing to install:

```bash
python -m unittest discover -s tests
python tools/build_index.py --scenarios plugin/skills/agent-builder-playbook/scenarios --readme README.md
python tools/gates.py cards --scenarios plugin/skills/agent-builder-playbook/scenarios \
  --sources plugin/skills/agent-builder-playbook/references/sources.json
python tools/gates.py index --scenarios plugin/skills/agent-builder-playbook/scenarios --readme README.md
python tools/gates.py links --sources plugin/skills/agent-builder-playbook/references/sources.json
```

`gates.py links` needs the network and updates each source's `last_verified` date in
`sources.json`, so commit that change with your pull request.

Run `build_index.py` after you change a card's title, summary or audience; the index gate fails
until you do. The originality gate (`gates.py originality`) needs the source texts locally, so the
maintainer runs it before each release.

If you change the skill's behaviour, run the evals too:

```bash
claude plugin eval plugin --runs 3 --no-publish --scaffold --allow-tools Write Edit
```

## Pull requests

Keep each pull request to one card or one script where you can, say which official page shows
the change, and paste the output of the checks above.
