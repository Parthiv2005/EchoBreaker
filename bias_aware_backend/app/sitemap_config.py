# A list of sitemap URLs for the dedicated sitemap parser.
# This is a more efficient way to discover new articles than crawling.
SITEMAP_SEEDS = [
    {
        "source": "ndtv",
        "url": "https://www.ndtv.com/sitemap/google-news-sitemap",
        "bias": "center-right",
        "category": "general"
    },
    {
        "source": "toi",
        "url": "https://timesofindia.indiatimes.com/staticsitemap/toi/news/sitemap-today.xml",
        "bias": "center-right",
        "category": "general"
    },
    {
        "source": "indianexpress",
        "url": "https://indianexpress.com/news-sitemap.xml",
        "bias": "center",
        "category": "general"
    },
    {
        "source": "zeebharat",
        "url": "https://zeenews.india.com/sitemap.xml",
        "bias": "center-right",
        "category": "general"
    },
    # Add more sitemap URLs here as you find them
]