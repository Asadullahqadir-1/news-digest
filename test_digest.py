import pytest

from digest import Story, group, parse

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
