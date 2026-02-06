import json
import requests
from bs4 import BeautifulSoup
import concurrent.futures
import time
import random
import re
from urllib.parse import urljoin
import subprocess

# List of diverse User-Agents to rotate
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/115.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0"
]

def fetch_html(url):
    """Fetch HTML using requests key rotation logic for User-Agent."""
    
    # Try each user agent until one works
    for i, ua in enumerate(USER_AGENTS):
        try:
            headers = {
                "User-Agent": ua
            }
            # Short timeout per attempt to keep total time reasonable
            response = requests.get(url, headers=headers, timeout=15)
            
            if response.status_code == 200:
                return response.text
            else:
                # Log but continue to next UA
                # print(f"UA {i+1} failed with status code {response.status_code} for {url}")
                continue
        except Exception as e:
            # print(f"UA {i+1} exception: {e} for {url}")
            continue
            
    print(f"All User-Agents failed for: {url}")
    return None

def get_job_description(url, domain):
    """
    Fetches the detail page and extracts the description.
    Strategy: Look for .article__content__view__field__value blocks and pick the longest one.
    """
    html = fetch_html(url)
    if not html:
        return "Failed to load description page."
    
    if "406 Not Acceptable" in html:
        return "Access Blocked (406) on Detail Page"

    soup = BeautifulSoup(html, 'html.parser')
    
    # Remove script and style elements
    for script in soup(["script", "style"]):
        script.extract()
        
    # Standard Avature Template Selector
    # .article--details contains the fields.
    # .article__content__view__field__value contains the values.
    # One of these values is the description (usually the longest).
    
    field_values = soup.select('.article__content__view__field__value')
    
    if not field_values:
        # Fallback: maybe it's a different template?
        # Try raw text of the main content area if possible
        main_content = soup.select_one('.main__content')
        if main_content:
            return main_content.get_text("\n", strip=True)[:500] + "..."
        return "Description not found (Selector mismatch)"

    longest_text = ""
    for val in field_values:
        text = val.get_text("\n", strip=True)
        if len(text) > len(longest_text):
            longest_text = text
            
    if len(longest_text) < 50: # Arbitrary threshold
        return "Description content inconsistent/too short"
        
    return longest_text

def scrape_site(site_config):
    """
    Scrapes jobs from a single Avature site based on its config.
    Returns a list of job dictionaries.
    """
    jobs = []
    domain = site_config.get("original_domain")
    start_url = site_config.get("job_listing_endpoint")
    scraping_strategy = site_config.get("scraping_strategy")
    
    if not start_url or scraping_strategy != "HTML-List":
        return []

    print(f"[{domain}] Starting scrape at {start_url}")
    
    current_url = start_url
    page_count = 0
    max_pages = 2 # Keeping it small for demo speed, but enough to prove it works
    
    while current_url and page_count < max_pages:
        try:
            # Minimal delay to avoid flooding
            time.sleep(random.uniform(1.0, 2.0))
            
            html_content = fetch_html(current_url)
            
            if not html_content or "406 Not Acceptable" in html_content:
                print(f"[{domain}] Failed to fetch list {current_url} (Empty or 406)")
                break
            
            soup = BeautifulSoup(html_content, 'html.parser')
            
            # Selector strategy 
            job_cards = soup.select('article.article--result')
            
            if not job_cards:
                 # Try finding "No jobs found" message to distinguish from error
                 if "0 results" in soup.get_text():
                     print(f"[{domain}] No jobs active.")
                 else:
                     print(f"[{domain}] No job cards found on page {page_count+1}")
                 break
            
            for card in job_cards:
                try:
                    title_elem = card.select_one('h3.article__header__text__title a')
                    if not title_elem:
                        continue
                        
                    title = title_elem.get_text(strip=True)
                    # Handle relative URLs correctly
                    raw_href = title_elem['href']
                    job_link = urljoin(current_url, raw_href)
                    
                    # Metadata
                    subtitle_elem = card.select_one('.article__header__text__subtitle')
                    location = "Unknown"
                    posted_date = "Unknown"
                    
                    if subtitle_elem:
                        # Attempt to parse specific classes first
                        # Note: Avature classes like .list-item-department exist, lookup loosely
                         for span in subtitle_elem.find_all('span'):
                             cls = span.get('class', [])
                             txt = span.get_text(strip=True)
                             if any('location' in c for c in cls):
                                 location = txt
                             elif any('posted' in c for c in cls):
                                 posted_date = txt.replace("Posted ", "")
                             elif "list-item-ref" in cls:
                                 pass # Reference number
                             # Fallback if location is still unknown, guess? No, keep it safe.

                    # Fetch Description
                    # Note: We fetch sequentially here. 
                    description = get_job_description(job_link, domain)
                    
                    jobs.append({
                        "title": title,
                        "company": domain.split('.')[0], 
                        "job_url": job_link,
                        "location": location,
                        "posted_date": posted_date,
                        "source_domain": domain,
                        "source_url": start_url,
                        "description": description
                    })
                    
                except Exception as e:
                    # print(f"[{domain}] Error parsing job card: {e}")
                    continue

            # Pagination
            next_link = soup.select_one('a.paginationNextLink')
            if next_link and 'href' in next_link.attrs:
                current_url = urljoin(current_url, next_link['href'])
                page_count += 1
            else:
                current_url = None
                
        except Exception as e:
            print(f"[{domain}] Error on page {page_count}: {e}")
            break
            
    print(f"[{domain}] Scraped {len(jobs)} jobs.")
    return jobs


