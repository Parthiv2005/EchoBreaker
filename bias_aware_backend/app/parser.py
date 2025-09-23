import feedparser
import asyncio

async def scrape_article_content(session, url):
    # Your async scraping function
    pass

async def parse_feed(url, session, source_name=""):
    feed = feedparser.parse(url)
    articles = []

    for entry in feed.entries:
        if source_name == "freepressjournal":
            # Use RSS feed fields directly
            title = entry.get("title", "")
            summary = entry.get("summary", "")
            link = entry.get("link", "")
            thumbnail = entry.get("media_thumbnail", [{}])[0].get("url", None)
            articles.append({
                "title": title,
                "summary": summary,
                "link": link,
                "thumbnail": thumbnail
            })
        else:
            # Fallback to scraping for other sites
            scraped_title, full_text, thumbnail = await scrape_article_content(session, entry.link)
            if scraped_title:
                articles.append({
                    "title": scraped_title,
                    "summary": full_text,
                    "link": entry.link,
                    "thumbnail": thumbnail
                })

    return articles
