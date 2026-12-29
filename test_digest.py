import sys
from datetime import datetime, timezone

import pytest

import digest
from digest import Story, group, parse, plain_link, recent, when

RSS = b"""<rss><channel><title>Feed</title>
<item><title>Rain &amp;amp; wind</title><link>https://a.example/1</link><description>&lt;b&gt;Heavy&lt;/b&gt; rain</description></item>
<item><title>Bad link</title><link>javascript:alert(1)</link></item></channel></rss>"""
ATOM = b"""<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Hello</title>
<link rel="edit" href="https://b.example/edit"/><link href="https://b.example/1"/><summary>Text</summary></entry></feed>"""


def story(title, source="a", link=None):
    return Story(title, link or f"https://{source}.example/{title}", "", source)


def test_rss_and_atom():
    assert parse(RSS, "a") == [Story("Rain & wind", "https://a.example/1", "Heavy rain", "a")]
    assert parse(ATOM, "b")[0].link == "https://b.example/1"


def test_harmful_xml_is_refused():
    bomb = b'<!DOCTYPE x [<!ENTITY a "aaaa"><!ENTITY b "&a;&a;">]><rss><item><title>&b;</title></item></rss>'
    with pytest.raises(ValueError):
        parse(bomb, "x")


def test_same_event_is_grouped_and_widely_covered_comes_first():
    groups = group([story("Chess club opens in Multan"), story("Flood hits northern valley towns", "a"),
                    story("Northern valley towns hit by flood", "b")])
    assert [len(g) for g in groups] == [2, 1]


def test_one_link_is_counted_once():
    assert len(group([story("Same title here", link="https://x"), story("Same title here", link="https://x")])[0]) == 1


@pytest.mark.parametrize("text", ["Sat, 26 Dec 2026 05:00:00 +0500", "2026-12-26T00:00:00Z", " 2026-12-26T05:00:00+05:00 ",
                                  "2026-12-26T00:00:00"])
def test_both_kinds_of_date(text):
    assert when(text) == datetime(2026, 12, 26, tzinfo=timezone.utc)


def test_date_that_makes_no_sense_is_ignored():
    assert [when(t) for t in (None, "", "yesterday", "Sat, 99 Dec 2026 05:00:00 +0500")] == [None] * 4


def test_only_recent_stories():
    feed = b"""<rss><item><title>Old</title><link>https://a.example/1</link><pubDate>Thu, 24 Dec 2026 00:00:00 GMT</pubDate></item>
    <item><title>New</title><link>https://a.example/2</link><pubDate>Fri, 25 Dec 2026 20:00:00 GMT</pubDate></item>
    <item><title>Undated</title><link>https://a.example/3</link></item></rss>"""
    kept = recent(parse(feed, "a"), 24, datetime(2026, 12, 26, tzinfo=timezone.utc))
    assert [s.title for s in kept] == ["New", "Undated"]


@pytest.mark.parametrize("link, plain", [
    ("https://A.example/news?utm_source=rss&id=7&fbclid=x#top", "https://a.example/news?id=7"),
    ("https://a.example/news?utm_medium=feed", "https://a.example/news"),
    ("https://a.example/s?q=a%20b&empty=", "https://a.example/s?q=a+b&empty="),
])
def test_tracking_codes_are_removed(link, plain):
    assert plain_link(link) == plain


def test_feeds_can_come_from_a_file(tmp_path, monkeypatch, capsys):
    (tmp_path / "feeds.txt").write_text("# my feeds\nhttps://a.example/rss\n\n  https://b.example/rss  \n")
    asked = []
    monkeypatch.setattr(digest, "fetch", lambda url: asked.append(url) or [story("Rain in Lahore", url[8])])
    monkeypatch.setattr(digest, "summarise", lambda stories: f"{len(stories)} reports")
    monkeypatch.setattr(sys, "argv", ["digest.py", f"@{tmp_path / 'feeds.txt'}"])
    digest.main()
    assert asked == ["https://a.example/rss", "https://b.example/rss"]
    assert "2 reports" in capsys.readouterr().out


def test_the_digest_is_saved_but_never_replaces_a_file(tmp_path, monkeypatch):
    monkeypatch.setattr(digest, "fetch", lambda url: [story("Rain in Lahore"), story("Chess final tonight")])
    monkeypatch.setattr(digest, "summarise", lambda stories: "\u0628\u0627\u0631\u0634")
    output = tmp_path / "today.md"
    monkeypatch.setattr(sys, "argv", ["digest.py", "https://a.example/rss", "--save", str(output)])
    digest.main()
    assert output.read_text(encoding="utf-8").count("\u0628\u0627\u0631\u0634") == 2
    with pytest.raises(ValueError, match="already exists"):
        digest.main()


def test_headlines_only_needs_no_model(monkeypatch, capsys):
    monkeypatch.setattr(digest, "fetch", lambda url: [story("Rain in Lahore", url[8])])
    monkeypatch.setattr(digest, "summarise", lambda stories: pytest.fail("the model should not be called"))
    monkeypatch.setattr(sys, "argv", ["digest.py", "https://a.example/rss", "https://b.example/rss", "--list"])
    digest.main()
    out = capsys.readouterr().out
    assert out.count("## Rain in Lahore") == 1 and out.count("\n- ") == 2


def test_about_keeps_whole_words_only():
    stories = [story("Cricket final tonight"), story("Crickets are noisy"), story("Lahore  weather")]
    assert [s.title for s in digest.about(stories, "cricket, LAHORE")] == ["Cricket final tonight", "Lahore  weather"]
    with pytest.raises(ValueError, match="at least one word"):
        digest.about(stories, " , ")


def test_new_leaves_out_what_was_shown_before(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    today = [story("Rain in Lahore")]
    monkeypatch.setattr(digest, "fetch", lambda url: list(today))
    monkeypatch.setattr(sys, "argv", ["digest.py", "https://a.example/rss", "--list", "--new"])
    digest.main()
    today.append(story("Chess final tonight"))
    capsys.readouterr()
    digest.main()
    out = capsys.readouterr().out
    assert "Chess" in out and "Rain" not in out
    with pytest.raises(ValueError, match="No stories"):
        digest.main()


def test_topics_can_be_left_out():
    stories = [story("Football final"), story("Footballers strike"), story("Rain in Lahore")]
    assert [s.title for s in digest.without(stories, "football, snow")] == ["Footballers strike", "Rain in Lahore"]
    with pytest.raises(ValueError, match="at least one word"):
        digest.without(stories, " , ")


def test_only_events_with_enough_sources(monkeypatch, capsys):
    feeds = {"a": [story("Big storm hits Karachi", "a"), story("Local cat rescued", "a")], "b": [story("Storm hits Karachi", "b")]}
    monkeypatch.setattr(digest, "fetch", lambda url: feeds[url])
    monkeypatch.setattr(sys, "argv", ["digest.py", "a", "b", "--list", "--sources", "2"])
    digest.main()
    out = capsys.readouterr().out
    assert "Big storm" in out and "cat" not in out
    monkeypatch.setattr(sys, "argv", ["digest.py", "a", "b", "--list", "--sources", "3"])
    with pytest.raises(ValueError, match="reported by 3 sources"):
        digest.main()


def test_the_number_of_events_can_be_chosen(monkeypatch, capsys):
    monkeypatch.setattr(digest, "fetch", lambda url: [story(t) for t in ("Rain today", "New bridge", "Bread prices")])
    monkeypatch.setattr(sys, "argv", ["digest.py", "a", "--list", "--top", "2"])
    digest.main()
    assert capsys.readouterr().out.count("## ") == 2
    monkeypatch.setattr(sys, "argv", ["digest.py", "a", "--top", "0"])
    with pytest.raises(ValueError, match="1 or more"):
        digest.main()


def test_json_feeds():
    feed = b"""{"version": "https://jsonfeed.org/version/1.1", "items": [
        {"title": "Hello", "url": "https://c.example/1?utm_source=x", "content_html": "<p>Some <b>text</b></p>", "date_published": "2026-01-05T10:00:00Z"},
        {"title": "Bad", "url": "javascript:alert(1)"}, {"title": 5, "url": "https://c.example/2"}]}"""
    assert digest.parse_json(feed, "c") == [Story("Hello", "https://c.example/1", "Some text", "c", datetime(2026, 1, 5, 10, tzinfo=timezone.utc))]
    assert digest.parse_json(b'{"items": null}', "c") == []


def test_age_in_words():
    now = datetime(2026, 1, 10, 12, tzinfo=timezone.utc)
    ages = [digest.age(datetime(2026, 1, *t, tzinfo=timezone.utc), now) for t in ((10, 11, 59, 30), (10, 11, 59), (10, 9), (9, 11), (1, 12), (11, 0))]
    assert ages == ["just now", "1 minute ago", "3 hours ago", "1 day ago", "9 days ago", "just now"]
    assert digest.age(None, now) == ""


def test_feeds_from_another_reader(tmp_path):
    file = tmp_path / "f.opml"
    file.write_text('<opml version="2.0"><body><outline text="News"><outline type="rss" xmlUrl="https://a.example/rss"/>'
                    '<outline xmlUrl="https://b.example/rss "/></outline><outline xmlUrl="https://a.example/rss"/></body></opml>')
    assert digest.read_opml(file) == ["https://a.example/rss", "https://b.example/rss"]
    for text, message in (("<opml/>", "no feeds"), ("hello", "not an OPML")):
        file.write_text(text)
        with pytest.raises(ValueError, match=message):
            digest.read_opml(file)


def test_the_title_of_a_picture_is_not_the_headline():
    feed = b"""<rss xmlns:media="http://search.yahoo.com/mrss/"><channel><item><media:title>Photo: Reuters</media:title>
<title>Rain in Lahore</title><media:description>Streets under water</media:description><link>https://a.example/1</link></item></channel></rss>"""
    assert parse(feed, "a") == [Story("Rain in Lahore", "https://a.example/1", "Streets under water", "a")]


def test_web_page_escapes_what_feeds_say(tmp_path, monkeypatch):
    stories = [story("<script>x</script> & more", "a", "https://a.example/?a=1&b=2"), story("Quiet day in Multan", "b")]
    monkeypatch.setattr(digest, "fetch", lambda url: stories)
    monkeypatch.setattr(sys, "argv", ["digest.py", "https://a.example", "--list", "--save", str(tmp_path / "d.html")])
    digest.main()
    page = (tmp_path / "d.html").read_text(encoding="utf-8")
    assert page.count("<!DOCTYPE html>") == 1 and page.count("<h2>") == 2
    assert "<script>" not in page and 'href="https://a.example/?a=1&amp;b=2"' in page
