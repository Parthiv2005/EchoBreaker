import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
import json
import re

def get_source_name(url):
    """Extracts a clean source name from a URL (e.g., 'indiatoday')."""
    hostname = urlparse(url).hostname
    if hostname:
        # Handles domains like 'www.business-standard.com' -> 'business-standard'
        parts = hostname.replace('www.', '').split('.')
        # This logic correctly handles domains like 'business-standard.com'
        if len(parts) > 1:
            return parts[-2]
    return "unknown_source"

def clean_category_name(text):
    """Cleans the link text to create a good dictionary key."""
    # Convert to lowercase
    text = text.lower()
    # Remove common words like 'rss', 'feed', 'news', 'tak'
    text = re.sub(r'\b(rss|feed|news|tak)\b', '', text)
    # Replace special characters and spaces with a single underscore
    text = re.sub(r'[^a-z0-9_]+', '_', text)
    # Remove leading/trailing underscores
    text = text.strip('_')
    # Return 'general' if the cleaning results in an empty string
    return text if text else "general"

def find_rss_feeds(start_url):
    """
    Crawls a given URL to find all RSS feeds and formats them
    into a dictionary structure for a single source.
    """
    print(f"-> Starting discovery for: {start_url}")

    # Define more realistic headers to mimic a real browser request
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Pragma': 'no-cache',
        'Cache-Control': 'no-cache',
    }

    try:
        # Use a Session object to persist headers and cookies, which looks more like a real browser
        session = requests.Session()
        session.headers.update(headers)

        # Use the session to make the GET request
        response = session.get(start_url, timeout=10)
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)
    except requests.RequestException as e:
        print(f"   [!] Error fetching URL {start_url}: {e}")
        return None

    soup = BeautifulSoup(response.text, 'html.parser')
    source_name = get_source_name(start_url)

    feed_dict = {}

    # Find all anchor tags <a> with an href attribute
    links = soup.find_all('a', href=True)

    print(f"   -> Found {len(links)} links. Scanning for RSS feeds...")

    for link in links:
        href = link.get('href')
        # Improved check for RSS/XML links
        if href and ('.rss' in href or '.xml' in href or '/feed' in href.lower() or 'rss' in href.lower()):
            # Resolve relative URLs to absolute URLs
            absolute_url = urljoin(start_url, href)

            # Use the link's text as the primary source for the category name
            link_text = link.get_text(strip=True)
            if not link_text:
                # Fallback to parsing the URL path if text is empty
                link_text = urlparse(absolute_url).path

            category = clean_category_name(link_text)

            # Avoid adding duplicate and empty categories
            if category and category not in feed_dict:
                feed_dict[category] = absolute_url
                print(f"      -> Found Category: '{category}' -> URL: {absolute_url}")

    if not feed_dict:
        print(f"   [!] No unique RSS feeds found on {start_url}.")
        return None

    # Structure the final output for this single source
    output_structure = {
        source_name: {
            "bias": "unknown (manual input needed)",
            "feeds": feed_dict
        }
    }

    return output_structure

if __name__ == "__main__":
    # --- Define the list of URLs to scan ---
    target_urls = [
      #  "https://www.onmanorama.com/rss.html",
       # "https://www.firstpost.com/rss/",
        #"https://www.nationalheraldindia.com/section-rss",
        "https://www.etnownews.com/info/rssfeed",
        #"https://www.nytimes.com/rss"
    ]

    # This dictionary will hold the combined results from all URLs
    all_sources_config = {}

    print("--- Starting RSS Feed Discovery for Multiple Sources ---\n")

    # Loop through each URL in the list
    for url in target_urls:
        # Call the function for the current URL
        source_result = find_rss_feeds(url)

        # If the function returned a result, update the main dictionary
        if source_result:
            all_sources_config.update(source_result)

        print("-" * 50) # Separator for readability

    # After checking all URLs, print the final combined dictionary
    if all_sources_config:
        print("\n--- ✅ SUCCESS: Generated Combined Python Dictionary ---")
        # Using json.dumps for pretty printing the final dictionary
        print(json.dumps(all_sources_config, indent=4))
        print("\nNOTE: Please manually verify the categories and update the 'bias' field for each source.")
    else:
        print("\n--- ❌ FAILURE: No RSS feeds could be found across any of the provided URLs. ---")
