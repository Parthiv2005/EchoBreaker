import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse, urljoin
import json
import re

def get_source_name(url):
    """Extracts a clean source name from a URL (e.g., 'indiatoday')."""
    hostname = urlparse(url).hostname
    if hostname:
        parts = hostname.replace('www.', '').split('.')
        if len(parts) > 1:
            return parts[-2] # Often the main name, e.g., 'indiatoday' from 'indiatoday.in'
    return "unknown_source"

def clean_category_name(text):
    """Cleans the link text to create a good dictionary key."""
    # Convert to lowercase
    text = text.lower()
    # Remove common words like 'rss', 'feed', 'news'
    text = re.sub(r'\b(rss|feed|news|tak)\b', '', text)
    # Replace special characters and spaces with a single underscore
    text = re.sub(r'[^a-z0-9_]+', '_', text)
    # Remove leading/trailing underscores
    text = text.strip('_')
    return text if text else "general"

def find_rss_feeds(start_url):
    """
    Crawls a given URL to find all RSS feeds and formats them
    into a dictionary structure.
    """
    try:
        response = requests.get(start_url, timeout=10)
        response.raise_for_status() # Raise an exception for bad status codes (4xx or 5xx)
    except requests.RequestException as e:
        print(f"Error fetching URL {start_url}: {e}")
        return None

    soup = BeautifulSoup(response.text, 'html.parser')
    source_name = get_source_name(start_url)
    
    feed_dict = {}

    # Find all anchor tags <a>
    links = soup.find_all('a')
    
    print(f"Found {len(links)} links on the page. Scanning for RSS feeds...")

    for link in links:
        href = link.get('href')
        if href and ('.rss' in href or '.xml' in href or '/feed' in href):
            # Resolve relative URLs (e.g., '/rss/sports.xml') to absolute URLs
            absolute_url = urljoin(start_url, href)
            
            # Use the link's text as the primary source for the category name
            link_text = link.get_text(strip=True)
            if not link_text:
                # Fallback to parsing the URL path if text is empty
                link_text = urlparse(absolute_url).path

            category = clean_category_name(link_text)
            
            if category not in feed_dict: # Avoid duplicate categories
                feed_dict[category] = absolute_url
                print(f"  -> Found Category: '{category}' -> URL: {absolute_url}")

    if not feed_dict:
        print("No RSS feeds found on the page.")
        return None

    # Structure the final output to match your config file format
    output_structure = {
        source_name: {
            "bias": "unknown (manual input needed)",
            "feeds": feed_dict
        }
    }
    
    return output_structure

if __name__ == "__main__":
    # The URL you provided as an example
    target_url = "https://www.nytimes.com/rss"
    
    print(f"Starting RSS feed discovery for: {target_url}\n")
    
    result = find_rss_feeds(target_url)
    
    if result:
        # Print the result in a nicely formatted JSON string, similar to your Python dict
        print("\n--- Generated Python Dictionary ---")
        # Using json.dumps for pretty printing the dictionary
        print(json.dumps(result, indent=4))
        print("\nNOTE: Please manually verify the categories and update the 'bias' field.")