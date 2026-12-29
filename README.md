# News Digest

Reads your favourite RSS feeds, groups stories about the same event and sums them up.

Runs on your own computer with a free local model. No API key, no paid service.

## Set up

Install [Ollama](https://ollama.com) and Python 3.11 or newer, then:

```
ollama create local-ai -f Modelfile
pip install -r requirements.txt
```

If your computer is slow, set the environment variable `OLLAMA_TIMEOUT` to the number of seconds to wait
for a reply. Without it, that is 300.

## Use it

```
python digest.py https://example.com/feed.xml https://example.org/rss --hours 24
python digest.py https://example.com/feed.xml --list          # headlines only, no model needed
python digest.py https://example.com/feed.xml --about "cricket, Lahore"
python digest.py https://example.com/feed.xml --not "football, horoscope"
python digest.py https://example.com/feed.xml --new           # only what you have not seen yet
```

Add `--save today.md` to keep the digest in a new file, or `--save today.html` for a web page.

`--sources 2` keeps only events that at least two of your feeds report.

`--top 3` shows only the three biggest events. Without it you get ten.

`--hours` is optional. It leaves out older stories. A story without a date is kept.

To use the same feeds every day, put them in a file, one on each line, and run
`python digest.py @feeds.txt`. Lines that start with `#` are notes. In PowerShell, write `"@feeds.txt"`.

To bring your feeds from another reader, export them there as OPML and add `--opml feeds.opml`.

## How it works

1. RSS, Atom and JSON feeds are downloaded and read safely.
2. Stories with similar titles are grouped by code.
3. Events covered by the most sources come first.
4. The model sums up each group in two sentences, with links to every source.

## Limits

- It reads only the short text in the feed, not the full article. Follow the links for detail.
- Grouping compares words, so very differently worded headlines stay apart.
- A summary can be wrong. The linked articles are the real source.
- The automated tests (`pytest`) use a stand-in for the model. Answer quality with a real model
  has not been measured.
