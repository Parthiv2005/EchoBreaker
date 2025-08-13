# bias_aware_backend/app/feeds_config.py

NEWS_FEEDS = {
    "ndtv": {
        "bias": "center-right",
        "feeds": {
            'top_stories': 'https://feeds.feedburner.com/ndtvnews-top-stories',
            'latest_stories': 'https://feeds.feedburner.com/ndtvnews-latest',
            'trending': 'https://feeds.feedburner.com/ndtvnews-trending-news',
            'india': 'https://feeds.feedburner.com/ndtvnews-india-news',
            'business': 'https://feeds.feedburner.com/ndtvprofit-latest',
            'sports': 'https://feeds.feedburner.com/ndtvsports-latest',
            'world': 'https://feeds.feedburner.com/ndtvnews-world-news',
            'tech': 'https://feeds.feedburner.com/gadgets360-latest',
            'movies': 'https://feeds.feedburner.com/ndtvmovies-latest',
            'cricket': 'https://feeds.feedburner.com/ndtvsports-cricket',
            'health': 'https://feeds.feedburner.com/ndtvcooks-latest',
            'south': 'https://feeds.feedburner.com/ndtvnews-south',
            'offbeat': 'https://feeds.feedburner.com/ndtvnews-offbeat-news',
            'videos': 'https://feeds.feedburner.com/ndtv/latest-videos',
            'auto': 'https://feeds.feedburner.com/ndtvnews-auto',
            'people': 'https://feeds.feedburner.com/ndtvnews-people',
            'cities': 'https://feeds.feedburner.com/ndtvnews-cities-news',
            'indians_abroad': 'https://feeds.feedburner.com/ndtvnews-indians-abroad',
            'hindi': 'https://feeds.feedburner.com/ndtvkhabar-latest'
        }
    },
    "thehindu": {
        "bias": "center-left",
        "feeds": {
            'top_stories': 'https://www.thehindu.com/news/feeder/default.rss',
            'latest_stories': 'https://www.thehindu.com/feeder/default.rss',
            'trending': 'https://www.thehindu.com/feeder/default.rss',
            'india': 'https://www.thehindu.com/news/national/feeder/default.rss',
            'business': 'https://www.thehindu.com/business/feeder/default.rss',
            'sports': 'https://www.thehindu.com/sport/feeder/default.rss',
            'world': 'https://www.thehindu.com/news/international/feeder/default.rss',
            'movies': 'https://www.thehindu.com/entertainment/movies/feeder/default.rss',
            'cricket': 'https://www.thehindu.com/sport/cricket/feeder/default.rss',
            'health': 'https://www.thehindu.com/life-and-style/feeder/default.rss',
            'cities': 'https://www.thehindu.com/news/cities/feeder/default.rss',
        }
    },
    "toi": {
        "bias": "center-right",
        "feeds": {
            'top_stories': 'https://timesofindia.indiatimes.com/rssfeedstopstories.cms',
            'latest_stories': 'https://timesofindia.indiatimes.com/rssfeedmostrecent.cms',
            'trending': 'https://timesofindia.indiatimes.com/rssfeedmostrecent.cms',
            'india': 'https://timesofindia.indiatimes.com/rssfeeds/-2128936835.cms',
            'business': 'https://timesofindia.indiatimes.com/rssfeeds/1898055.cms',
            'sports': 'https://timesofindia.indiatimes.com/rssfeeds/4719148.cms',
            'world': 'https://timesofindia.indiatimes.com/rssfeeds/296589292.cms',
            'tech': 'https://timesofindia.indiatimes.com/rssfeeds/66949542.cms',
            'cricket': 'https://timesofindia.indiatimes.com/rssfeeds/54829575.cms',
            'health': 'https://timesofindia.indiatimes.com/rssfeeds/2886704.cms',
            'auto': 'https://timesofindia.indiatimes.com/rssfeeds/74317216.cms',
            'indians_abroad': 'https://timesofindia.indiatimes.com/rssfeeds/7098551.cms',
            'science': 'https://timesofindia.indiatimes.com/rssfeeds/-2128672765.cms'
        }
    },
    "indianexpress": {
        "bias": "center",
        "feeds": {
            'top_stories': 'https://indianexpress.com/section/express-exclusive/feed/',
            'latest_stories': 'https://indianexpress.com/section/news-today/feed/',
            'trending': 'https://indianexpress.com/section/trending/feed/',
            'india': 'https://indianexpress.com/section/india/feed/',
            'business': 'https://indianexpress.com/section/business/feed/',
            'sports': 'https://indianexpress.com/section/sports/feed/',
            'world': 'https://indianexpress.com/section/world/feed/',
            'tech': 'https://indianexpress.com/section/technology/feed/',
            'movies': 'https://indianexpress.com/section/entertainment/feed/',
            'cricket': 'https://indianexpress.com/section/sports/cricket/feed/',
            'health': 'https://indianexpress.com/section/lifestyle/health/feed/',
            'auto': 'https://indianexpress.com/section/auto-travel/feed/',
            'cities': 'https://indianexpress.com/section/cities/feed/',
        }
    },
    "zeebharat": {
        "bias": "center-right",
        "feeds": {
            'nation': 'https://zeenews.india.com/rss/india-national-news.xml',
            'world': 'https://zeenews.india.com/rss/world-news.xml',
            'states': 'https://zeenews.india.com/rss/india-news.xml',
            'asia': 'https://zeenews.india.com/rss/asia-news.xml',
            'business': 'https://zeenews.india.com/rss/business.xml',
            'sports': 'https://zeenews.india.com/rss/sports-news.xml',
            'science_environment': 'https://zeenews.india.com/rss/science-environment-news.xml',
            'entertainment': 'https://zeenews.india.com/rss/entertainment-news.xml',
            'health': 'https://zeenews.india.com/rss/health-news.xml',
            'blogs': 'https://zeenews.india.com/rss/blog-news.xml',
            'technology': 'https://zeenews.india.com/rss/technology-news.xml'
        }
    },
    "aajtak": {
        "bias": "center-right",
        "feeds": {
            'news': 'https://www.tak.live/rss/news-tak',
            'sports': 'https://www.tak.live/rss/sports-tak',
            'crime': 'https://www.tak.live/rss/crime-tak',
            'bharat': 'https://www.tak.live/rss/bharat-tak',
            'business': 'https://www.tak.live/rss/biz-tak',
            'up': 'https://www.tak.live/rss/up-tak',
            'bihar': 'https://www.tak.live/rss/bihar-tak',
            'life': 'https://www.tak.live/rss/life-tak',
            'sahitya': 'https://www.tak.live/rss/sahitya-tak',
            'fitness': 'https://www.tak.live/rss/fit-tak',
            'mumbai': 'https://www.tak.live/rss/mumbai-tak',
            'mp': 'https://www.tak.live/rss/mp-tak',
            'astro': 'https://www.tak.live/rss/astro-tak',
            'delhi': 'https://www.tak.live/rss/dilli-tak',
            'rajasthan': 'https://www.tak.live/rss/rajasthan-tak',
            'gujarat': 'https://www.tak.live/rss/gujarat-tak',
            'punjab': 'https://www.tak.live/rss/punjab-tak',
            'haryana': 'https://www.tak.live/rss/haryana-tak',
            'uttarakhand': 'https://www.tak.live/rss/uttarakhand-tak',
            'karnataka': 'https://www.tak.live/rss/karnataka-tak',
            'short_videos': 'https://www.tak.live/rss/short-videos'
        }
    },
    "abp": {
        "bias": "center-left",
        "feeds": {
            # 'home': 'https://www.abplive.com/home/feed',
            # 'india': 'https://www.abplive.com/news/india/feed',
            # 'world': 'https://www.abplive.com/news/world/feed',
            # 'states': 'https://www.abplive.com/states/feed',
            # 'sports': 'https://www.abplive.com/sports/feed',
            # 'bollywood': 'https://www.abplive.com/entertainment/bollywood/feed',
            # 'television': 'https://www.abplive.com/entertainment/television/feed',
            # 'tamil_cinema': 'https://www.abplive.com/entertainment/tamil-cinema/feed',
            # 'astro': 'https://www.abplive.com/astro/feed',
            # 'religion': 'https://www.abplive.com/lifestyle/religion/feed',
            # 'business': 'https://www.abplive.com/business/feed',
            # 'gadgets': 'https://www.abplive.com/technology/gadgets/feed',
            # 'lifestyle': 'https://www.abplive.com/lifestyle/feed',
            # 'health_lifestyle': 'https://www.abplive.com/lifestyle/health/feed',
            # 'technology': 'https://www.abplive.com/technology/feed',
            # 'education': 'https://www.abplive.com/education/feed',
            # 'jobs': 'https://www.abplive.com/education/jobs/feed',
            # 'coronavirus': 'https://www.abplive.com/latest-news/coronavirus/feed',
            # 'agriculture': 'https://www.abplive.com/agriculture/feed',
            # 'gk': 'https://www.abplive.com/gk/feed',
            # 'utility_news': 'https://www.abplive.com/utility-news/feed',
            # 'web_stories': 'https://www.abplive.com/web-stories/feed',
            # 'blog': 'https://www.abplive.com/blog/feed',
            # 'short_video': 'https://www.abplive.com/short-video/feed',
            # 'photo_gallery': 'https://www.abplive.com/photo-gallery/feed',
            # 'fact_check': 'https://www.abplive.com/fact-check/feed',
            # 'health': 'https://www.abplive.com/health/feed',
            # 'trending': 'https://www.abplive.com/trending/feed',
            # 'election': 'https://www.abplive.com/elections/feed',
            # 'ipl': 'https://www.abplive.com/sports/ipl/feed'
        }
    },
    "bbc": {
        "bias": "left",
        "feeds": {
            'top_stories': 'https://feeds.bbci.co.uk/news/rss.xml',
            'politics':'https://feeds.bbci.co.uk/news/politics/rss.xml',
            'business': 'https://feeds.bbci.co.uk/news/business/rss.xml',
            'world': 'https://feeds.bbci.co.uk/news/world/rss.xml',
            'tech': 'https://feeds.bbci.co.uk/news/technology/rss.xml',
            'movies': 'https://feeds.bbci.co.uk/news/entertainment_and_arts/rss.xml',
            'health': 'https://feeds.bbci.co.uk/news/health/rss.xml',
            'science': 'https://feeds.bbci.co.uk/news/science_and_environment/rss.xml',
            'education': 'https://feeds.bbci.co.uk/news/health/rss.xml'
        }
    },
    "news18": {
        "bias": "center-right",
        "feeds": {
            "india": "https://www.news18.com/commonfeeds/v1/eng/rss/india.xml",
            "politics": "https://www.news18.com/commonfeeds/v1/eng/rss/politics.xml",
            "elections": "https://www.news18.com/commonfeeds/v1/eng/rss/elections.xml",
            "opinion": "https://www.news18.com/commonfeeds/v1/eng/rss/opinion.xml",
            "viral": "https://www.news18.com/commonfeeds/v1/eng/rss/viral.xml",
            "technology": "https://www.news18.com/commonfeeds/v1/eng/rss/tech.xml",
            "world": "https://www.news18.com/commonfeeds/v1/eng/rss/world.xml",
            "business": "https://www.news18.com/commonfeeds/v1/eng/rss/business.xml",
            "cricket": "https://www.news18.com/commonfeeds/v1/eng/rss/cricket.xml",
            "entertainment": "https://www.news18.com/commonfeeds/v1/eng/rss/entertainment.xml",
        }
    },
    
    
    "indiatoday": {
        "bias": "center-right",
        "feeds": {
            "home": "https://www.indiatoday.in/rss/home",
            "india": "https://www.indiatoday.in/rss/1206578",
            "world": "https://www.indiatoday.in/rss/1206584",
            "movies": "https://www.indiatoday.in/rss/1206579",
            "television": "https://www.indiatoday.in/rss/1206599",
            "lifestyle": "https://www.indiatoday.in/rss/1206602",
            "sports": "https://www.indiatoday.in/rss/1206581",
            "business": "https://www.indiatoday.in/rss/1206588",
            "technology": "https://www.indiatoday.in/rss/1206593",
            "education": "https://www.indiatoday.in/rss/1206604",
            "fact_check": "https://www.indiatoday.in/rss/fact-check",
            "trending": "https://www.indiatoday.in/rss/1206582",
            "specials": "https://www.indiatoday.in/rss/1206614",
            "mail_today": "https://www.indiatoday.in/rss/1206598"
        }
    },
    
    "nytimes": {
        "bias": "center-left",
        "feeds": {
            "homepage": "https://rss.nytimes.com/services/xml/rss/nyt/HomePage.xml",
            "world": "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
            "u_s": "https://rss.nytimes.com/services/xml/rss/nyt/US.xml",
            "business_day": "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml",
            "technology": "https://rss.nytimes.com/services/xml/rss/nyt/Technology.xml",
            "sports": "https://rss.nytimes.com/services/xml/rss/nyt/Sports.xml",
            "science": "https://rss.nytimes.com/services/xml/rss/nyt/Science.xml",
            "health": "https://rss.nytimes.com/services/xml/rss/nyt/Health.xml",
            "arts": "https://rss.nytimes.com/services/xml/rss/nyt/Arts.xml",
            "books": "https://rss.nytimes.com/services/xml/rss/nyt/Books.xml",
            "movies": "https://rss.nytimes.com/services/xml/rss/nyt/Movies.xml",
            "music": "https://rss.nytimes.com/services/xml/rss/nyt/Music.xml",
            "television": "https://rss.nytimes.com/services/xml/rss/nyt/Television.xml",
            "theater": "https://rss.nytimes.com/services/xml/rss/nyt/Theater.xml",
            "sunday_review": "https://rss.nytimes.com/services/xml/rss/nyt/Sunday-Review.xml",
            "fashion_style": "https://rss.nytimes.com/services/xml/rss/nyt/Fashion.xml",
            "dining_wine": "https://rss.nytimes.com/services/xml/rss/nyt/Dining.xml",
            "t_magazine": "https://rss.nytimes.com/services/xml/rss/nyt/TMagazine.xml",
            "travel": "https://rss.nytimes.com/services/xml/rss/nyt/Travel.xml",
            "jobs": "https://rss.nytimes.com/services/xml/rss/nyt/Jobs.xml",
            "real_estate": "https://rss.nytimes.com/services/xml/rss/nyt/RealEstate.xml",
            "automobiles": "https://rss.nytimes.com/services/xml/rss/nyt/Automobiles.xml",
            "obituaries": "https://rss.nytimes.com/services/xml/rss/nyt/Obituaries.xml",
            "the_upshot": "https://rss.nytimes.com/services/xml/rss/nyt/Upshot.xml",
            "lens": "https://rss.nytimes.com/services/xml/rss/nyt/Lens.xml",
            "your_money": "https://rss.nytimes.com/services/xml/rss/nyt/YourMoney.xml",
            "most_emailed": "https://rss.nytimes.com/services/xml/rss/nyt/MostEmailed.xml",
            "most_shared": "https://rss.nytimes.com/services/xml/rss/nyt/MostShared.xml",
            "most_viewed": "https://rss.nytimes.com/services/xml/rss/nyt/MostViewed.xml"
        }
    },
    "cbn_world": {
        "bias": "right",
        "feeds": {
            'world': 'http://www1.cbn.com/cbnnews/world/feed'
        }
    },
    "defence_blog": {
        "bias": "center",
        "feeds": {
            'main': 'https://defence-blog.com/feed/'
        }
    },
    "e_international_relations": {
        "bias": "center",
        "feeds": {
            'main': 'https://www.e-ir.info/feed/'
        }
    },
    "global_issues": {
        "bias": "center",
        "feeds": {
            'main': 'https://www.globalissues.org/news/feed'
        }
    },
    "global_news_ca": {
        "bias": "center",
        "feeds": {
            'world': 'https://globalnews.ca/world/feed/'
        }
    },
    "ifp_news": {
        "bias": "state-run", # Iranian state-affiliated media
        "feeds": {
            'main': 'https://ifpnews.com/feed/'
        }
    },
    "new_europe": {
        "bias": "center",
        "feeds": {
            'world': 'https://www.neweurope.eu/category/world/feed/'
        }
    },
    "rand_corporation": {
        "bias": "center",
        "feeds": {
            'international_affairs': 'https://www.rand.org/topics/international-affairs.xml'
        }
    },
    "raw_story": {
        "bias": "left",
        "feeds": {
            'world': 'https://www.rawstory.com/category/world/feed/'
        }
    },
    "scmp": {
        "bias": "center-left", # South China Morning Post
        "feeds": {
            'main': 'https://www.scmp.com/rss/91/feed'
        }
    },
    "seattle_times": {
        "bias": "center-left",
        "feeds": {
            'world': 'https://www.seattletimes.com/nation-world/world/feed/'
        }
    },
    "the_cipher_brief": {
        "bias": "center",
        "feeds": {
            'main': 'https://www.thecipherbrief.com/feed'
        }
    },
    "the_sun": {
        "bias": "right",
        "feeds": {
            'world_news': 'https://www.thesun.co.uk/news/worldnews/feed/'
        }
    },
    "time": {
        "bias": "center-left",
        "feeds": {
            'main': 'https://time.com/feed/'
        }
    },
    "war_on_the_rocks": {
        "bias": "center",
        "feeds": {
            'main': 'https://warontherocks.com/feed/'
        }
    },
    "nationalheraldindia": {
        "bias": "unknown (manual input needed)",
        "feeds": {
            "https_www_nationalheraldindia_com_stories": "https://www.nationalheraldindia.com/stories.rss",
            "https_www_nationalheraldindia_com_stories_section_india": "https://www.nationalheraldindia.com/stories.rss?section=india",
            "https_www_nationalheraldindia_com_stories_section_opinion": "https://www.nationalheraldindia.com/stories.rss?section=opinion",
            "https_www_nationalheraldindia_com_stories_section_politics": "https://www.nationalheraldindia.com/stories.rss?section=politics",
            "https_www_nationalheraldindia_com_stories_section_national": "https://www.nationalheraldindia.com/stories.rss?section=national",
            "https_www_nationalheraldindia_com_stories_section_international": "https://www.nationalheraldindia.com/stories.rss?section=international",
            "https_www_nationalheraldindia_com_stories_section_entertainment": "https://www.nationalheraldindia.com/stories.rss?section=entertainment",
            "https_www_nationalheraldindia_com_stories_section_images": "https://www.nationalheraldindia.com/stories.rss?section=images",
            "https_www_nationalheraldindia_com_stories_section": "https://www.nationalheraldindia.com/stories.rss?section=news",
            "https_www_nationalheraldindia_com_stories_section_cafe": "https://www.nationalheraldindia.com/stories.rss?section=cafe",
            "https_www_nationalheraldindia_com_stories_section_people": "https://www.nationalheraldindia.com/stories.rss?section=people",
            "https_www_nationalheraldindia_com_stories_section_book_extract": "https://www.nationalheraldindia.com/stories.rss?section=book-extract",
            "https_www_nationalheraldindia_com_stories_section_films": "https://www.nationalheraldindia.com/stories.rss?section=films",
            "https_www_nationalheraldindia_com_stories_section_reviews_recommendations": "https://www.nationalheraldindia.com/stories.rss?section=reviews-recommendations",
            "https_www_nationalheraldindia_com_stories_section_corruption": "https://www.nationalheraldindia.com/stories.rss?section=corruption",
            "https_www_nationalheraldindia_com_stories_section_environment": "https://www.nationalheraldindia.com/stories.rss?section=environment",
            "https_www_nationalheraldindia_com_stories_section_art": "https://www.nationalheraldindia.com/stories.rss?section=art",
            "https_www_nationalheraldindia_com_stories_section_editorial": "https://www.nationalheraldindia.com/stories.rss?section=editorial",
            "https_www_nationalheraldindia_com_stories_section_flick_past": "https://www.nationalheraldindia.com/stories.rss?section=flick-past",
            "https_www_nationalheraldindia_com_stories_section_regional": "https://www.nationalheraldindia.com/stories.rss?section=regional",
            "https_www_nationalheraldindia_com_stories_section_videos": "https://www.nationalheraldindia.com/stories.rss?section=videos",
            "https_www_nationalheraldindia_com_stories_section_economy": "https://www.nationalheraldindia.com/stories.rss?section=economy",
            "https_www_nationalheraldindia_com_section_eye_on": "https://www.nationalheraldindia.com/section/eye-on-rss",
            "https_www_nationalheraldindia_com_stories_section_eye_on": "https://www.nationalheraldindia.com/stories.rss?section=eye-on-rss",
            "https_www_nationalheraldindia_com_stories_section_crime": "https://www.nationalheraldindia.com/stories.rss?section=crime",
            "https_www_nationalheraldindia_com_stories_section_investigation": "https://www.nationalheraldindia.com/stories.rss?section=investigation",
            "https_www_nationalheraldindia_com_stories_section_sports": "https://www.nationalheraldindia.com/stories.rss?section=sports",
            "https_www_nationalheraldindia_com_stories_section_science_tech": "https://www.nationalheraldindia.com/stories.rss?section=science-tech",
            "https_www_nationalheraldindia_com_stories_section_interview": "https://www.nationalheraldindia.com/stories.rss?section=interview",
            "https_www_nationalheraldindia_com_stories_section_ear_to_the_ground": "https://www.nationalheraldindia.com/stories.rss?section=ear-to-the-ground",
            "https_www_nationalheraldindia_com_stories_section_young_india": "https://www.nationalheraldindia.com/stories.rss?section=young-india",
            "https_www_nationalheraldindia_com_stories_section_voices": "https://www.nationalheraldindia.com/stories.rss?section=voices",
            "https_www_nationalheraldindia_com_stories_section_dissent": "https://www.nationalheraldindia.com/stories.rss?section=dissent",
            "https_www_nationalheraldindia_com_stories_section_archives": "https://www.nationalheraldindia.com/stories.rss?section=archives",
            "https_www_nationalheraldindia_com_stories_section_campus": "https://www.nationalheraldindia.com/stories.rss?section=campus",
            "https_www_nationalheraldindia_com_stories_section_education": "https://www.nationalheraldindia.com/stories.rss?section=education",
            "https_www_nationalheraldindia_com_stories_section_inclusion": "https://www.nationalheraldindia.com/stories.rss?section=inclusion",
            "https_www_nationalheraldindia_com_stories_section_gender": "https://www.nationalheraldindia.com/stories.rss?section=gender",
            "https_www_nationalheraldindia_com_stories_section_minorities": "https://www.nationalheraldindia.com/stories.rss?section=minorities",
            "https_www_nationalheraldindia_com_stories_section_demonetisation": "https://www.nationalheraldindia.com/stories.rss?section=demonetisation",
            "https_www_nationalheraldindia_com_stories_section_democracy": "https://www.nationalheraldindia.com/stories.rss?section=democracy",
            "https_www_nationalheraldindia_com_stories_section_institution": "https://www.nationalheraldindia.com/stories.rss?section=institution",
            "https_www_nationalheraldindia_com_stories_section_governance": "https://www.nationalheraldindia.com/stories.rss?section=governance",
            "https_www_nationalheraldindia_com_stories_section_social_watch": "https://www.nationalheraldindia.com/stories.rss?section=social-watch",
            "https_www_nationalheraldindia_com_stories_section_facebook": "https://www.nationalheraldindia.com/stories.rss?section=facebook",
            "https_www_nationalheraldindia_com_stories_section_media": "https://www.nationalheraldindia.com/stories.rss?section=media",
            "https_www_nationalheraldindia_com_stories_section_twitter": "https://www.nationalheraldindia.com/stories.rss?section=twitter",
            "https_www_nationalheraldindia_com_stories_section_music": "https://www.nationalheraldindia.com/stories.rss?section=music",
            "https_www_nationalheraldindia_com_stories_section_corporate": "https://www.nationalheraldindia.com/stories.rss?section=corporate",
            "https_www_nationalheraldindia_com_stories_section_obituary": "https://www.nationalheraldindia.com/stories.rss?section=obituary",
            "https_www_nationalheraldindia_com_stories_section_culture": "https://www.nationalheraldindia.com/stories.rss?section=culture",
            "https_www_nationalheraldindia_com_stories_section_lok_sabha_elections_2019": "https://www.nationalheraldindia.com/stories.rss?section=lok-sabha-elections-2019",
            "section_feeds": "https://www.nationalheraldindia.com/section-rss"
        }
    },
    "firstpost": {
        "bias": "unknown (manual input needed)",
        "feeds": {
            "health": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/health.xml",
            "india": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/india.xml",
            "world": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/world.xml",
            "politics": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/politics.xml",
            "entertainment": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/entertainment.xml",
            "business": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/business.xml",
            "tech": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/tech.xml",
            "sports": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/sports.xml",
            "opinion": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/opinion.xml",
            "living": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/living.xml",
            "education": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/education.xml",
            "explainers": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/explainers.xml",
            "photos": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/photos.xml",
            "art_culture": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/art-and-culture.xml",
            "first_cricket": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/firstcricket.xml",
            "web_stories": "https://www.firstpost.com/commonfeeds/v1/mfp/rss/web-stories.xml"
        }
    },
    "onmanorama": {
        "bias": "unknown (manual input needed)",
        "feeds": {
            "kerala": "https://www.onmanorama.com/kerala.feeds.onmrss.xml",
            "india": "https://www.onmanorama.com/news/india.feeds.onmrss.xml",
            "world": "https://www.onmanorama.com/news/world.feeds.onmrss.xml",
            "business": "https://www.onmanorama.com/news/business.feeds.onmrss.xml",
            "general": "https://www.onmanorama.com/rss.html"
        }
    },
    "etnownews" : {
    "bias": "unknown",  # manual input needed
    "feeds": {
        "latest": "https://www.etnownews.com/feeds/gns-etn-latest.xml",
        "news": "https://www.etnownews.com/feeds/gns-etn-news.xml",
        "markets": "https://www.etnownews.com/feeds/gns-etn-markets.xml",
        "companies": "https://www.etnownews.com/feeds/gns-etn-companies.xml",
        "personal_finance": "https://www.etnownews.com/feeds/gns-etn-personal-finance.xml",
        "mutual_funds": "https://www.etnownews.com/feeds/gns-etn-mutual-funds.xml",
        "cryptocurrency": "https://www.etnownews.com/feeds/gns-etn-cryptocurrency.xml",
        "videos": "https://www.etnownews.com/feeds/gns-etn-videos.xml",
        "exams_results": "https://www.etnownews.com/feeds/gns-etn-exams-results.xml",
        "infrastructure": "https://www.etnownews.com/feeds/gns-etn-infrastructure.xml",
        "et_now_luxe": "https://www.etnownews.com/feeds/gns-etn-et-now-luxe.xml",
        "technology": "https://www.etnownews.com/feeds/gns-etn-technology.xml",
        "entertainment": "https://www.etnownews.com/feeds/gns-etn-entertainment.xml",
        "success_stories": "https://www.etnownews.com/feeds/gns-etn-success-stories.xml",
        "economy": "https://www.etnownews.com/feeds/gns-etn-economy.xml",
        "auto": "https://www.etnownews.com/feeds/gns-etn-auto.xml",
        "real_estate": "https://www.etnownews.com/feeds/gns-etn-real-estate.xml",
        "jobs": "https://www.etnownews.com/feeds/gns-etn-jobs.xml",
        "income_tax": "https://www.etnownews.com/feeds/gns-etn-income-tax.xml",
        "elections": "https://www.etnownews.com/feeds/gns-etn-elections.xml",
        "budget": "https://www.etnownews.com/feeds/gns-etn-budget.xml",
        "sports": "https://www.etnownews.com/feeds/gns-etn-sports.xml",
        "general": "https://www.etnownews.com/info/rssfeed"
    }
}






}

