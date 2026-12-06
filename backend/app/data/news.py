import asyncio
import urllib.parse
import xml.etree.ElementTree as ET
import httpx
from typing import List, Dict, Any, Optional
import trafilatura

INDIAN_NEWS_RSS_FEEDS = [
    {"source": "Economic Times - Markets", "url": "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms"},
    {"source": "Economic Times - Economy", "url": "https://economictimes.indiatimes.com/news/economy/rssfeeds/1373380680.cms"},
    {"source": "Moneycontrol - Business", "url": "https://www.moneycontrol.com/rss/MCtopnews.xml"},
    {"source": "Business Standard", "url": "https://www.business-standard.com/rss/home_page_top_stories.rss"}
]


class NewsArticle:
    def __init__(self, data: Dict[str, Any]):
        self.headline = data.get("headline", "")
        self.title = self.headline
        self.source = data.get("source", "Market Source")
        self.date = data.get("date", "Recent")
        self.url = data.get("url", "")
        self.summary = data.get("summary", "")

    def __getitem__(self, key: str) -> Any:
        return getattr(self, key, "")

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key, default)


class NewsManager:
    def __init__(self):
        pass

    async def get_recent_news(self, query: Optional[str] = None, limit: int = 10) -> List[NewsArticle]:
        raw = await self.fetch_recent_news(query=query, limit=limit)
        return [NewsArticle(item) for item in raw]

    async def fetch_recent_news(self, query: Optional[str] = None, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Fetches latest news from Indian RSS feeds concurrently and deduplicates headlines.
        If query provided (e.g. company name/ticker), queries Google News RSS for India.
        """
        if query and query.strip():
            return await self._fetch_google_news_rss(query.strip(), limit)

        async def _fetch_feed(client: httpx.AsyncClient, feed: Dict[str, str]) -> List[Dict[str, Any]]:
            feed_articles: List[Dict[str, Any]] = []
            try:
                r = await client.get(feed["url"], headers={"User-Agent": "Mozilla/5.0"})
                if r.status_code == 200:
                    root = ET.fromstring(r.text)
                    for item in root.findall(".//item")[:max(4, limit)]:
                        title = item.findtext("title") or ""
                        link = item.findtext("link") or ""
                        pub_date = item.findtext("pubDate") or ""
                        desc = item.findtext("description") or ""
                        if title:
                            feed_articles.append({
                                "headline": title.strip(),
                                "source": feed["source"],
                                "date": pub_date[:16] if pub_date else "Recent",
                                "url": link.strip(),
                                "summary": desc[:200]
                            })
            except Exception:
                pass
            return feed_articles

        articles: List[Dict[str, Any]] = []
        seen_headlines = set()
        async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
            results = await asyncio.gather(*(_fetch_feed(client, feed) for feed in INDIAN_NEWS_RSS_FEEDS), return_exceptions=True)
            for batch in results:
                if isinstance(batch, list):
                    for art in batch:
                        norm = art["headline"].lower()
                        if norm not in seen_headlines:
                            seen_headlines.add(norm)
                            articles.append(art)

        return articles[:limit]

    async def _fetch_google_news_rss(self, query: str, limit: int = 5) -> List[Dict[str, Any]]:
        encoded_query = urllib.parse.quote_plus(f"{query} India stock market")
        url = f"https://news.google.com/rss/search?q={encoded_query}&hl=en-IN&gl=IN&ceid=IN:en"
        articles: List[Dict[str, Any]] = []
        seen = set()
        try:
            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                r = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
                if r.status_code == 200:
                    root = ET.fromstring(r.text)
                    for item in root.findall(".//item")[:limit]:
                        title = item.findtext("title") or ""
                        link = item.findtext("link") or ""
                        pub_date = item.findtext("pubDate") or ""
                        source_el = item.find("source")
                        source = source_el.text if source_el is not None and source_el.text else "Google News"
                        norm = title.strip().lower()
                        if norm and norm not in seen:
                            seen.add(norm)
                            articles.append({
                                "headline": title.strip(),
                                "source": source,
                                "date": pub_date[:16] if pub_date else "Recent",
                                "url": link.strip(),
                                "summary": title.strip()
                            })
        except Exception:
            pass

        return articles[:limit]

    async def fetch_article_text(self, url: str) -> Optional[str]:
        """Extracts clean article body using async httpx + off-thread trafilatura."""
        try:
            async with httpx.AsyncClient(timeout=10.0, follow_redirects=True) as client:
                resp = await client.get(url, headers={"User-Agent": "Mozilla/5.0"})
                if resp.status_code >= 400:
                    return None
                html_text = resp.text
            return await asyncio.to_thread(trafilatura.extract, html_text)
        except Exception:
            return None


news_manager = NewsManager()
