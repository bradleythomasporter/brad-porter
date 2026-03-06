from flask import Flask, jsonify, render_template
import feedparser
import time

app = Flask(__name__)

FEEDS = [
    {
        "name": "Reuters Business",
        "url": "https://feeds.reuters.com/reuters/businessNews",
    },
    {
        "name": "Financial Times",
        "url": "https://www.ft.com/rss/home/uk",
    },
    {
        "name": "WSJ Markets",
        "url": "https://feeds.a.dj.com/rss/RSSMarketsMain.xml",
    },
    {
        "name": "Bloomberg Markets",
        "url": "https://feeds.bloomberg.com/markets/news.rss",
    },
    {
        "name": "CNBC Finance",
        "url": "https://www.cnbc.com/id/10000664/device/rss/rss.html",
    },
]

KEYWORDS = [
    "investment bank", "investment banking", "M&A", "merger", "acquisition",
    "IPO", "equity offering", "bond offering", "underwriter", "underwriting",
    "Goldman Sachs", "JPMorgan", "Morgan Stanley", "Citigroup", "Bank of America",
    "Barclays", "Deutsche Bank", "UBS", "Credit Suisse", "Lazard", "Evercore",
    "deal", "advisory", "capital markets", "leveraged buyout", "LBO", "private equity",
    "debt financing", "syndicated loan", "roadshow", "valuation",
]


def is_relevant(entry):
    text = (entry.get("title", "") + " " + entry.get("summary", "")).lower()
    return any(kw.lower() in text for kw in KEYWORDS)


def parse_date(entry):
    t = entry.get("published_parsed") or entry.get("updated_parsed")
    if t:
        return time.mktime(t)
    return 0


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/headlines")
def headlines():
    articles = []
    for feed in FEEDS:
        try:
            parsed = feedparser.parse(feed["url"])
            for entry in parsed.entries[:20]:
                if is_relevant(entry):
                    articles.append({
                        "title": entry.get("title", "No title"),
                        "link": entry.get("link", "#"),
                        "source": feed["name"],
                        "summary": entry.get("summary", "")[:300],
                        "published": entry.get("published", ""),
                        "timestamp": parse_date(entry),
                    })
        except Exception:
            pass

    articles.sort(key=lambda x: x["timestamp"], reverse=True)
    return jsonify(articles[:50])


if __name__ == "__main__":
    app.run(debug=True, port=5000)
