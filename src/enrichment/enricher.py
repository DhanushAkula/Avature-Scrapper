import json
import requests
import concurrent.futures
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

def discover_endpoint(site):
    """
    Combines basic and deep discovery to find the Avature SearchJobs endpoint.
    """
    domain = site.get("original_domain") or site.get("candidate")
    if not domain:
        return site

    if site.get("job_listing_endpoint"):
        return site

    print(f"Enriching {domain}...")
    session = requests.Session()
    session.headers.update({
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36'
    })
    
    # Use canonical_url if available, else construct from domain
    start_url = site.get("canonical_url") or f"https://{domain}"
    
    # 1. Try Common Candidate Endpoints (Fast)
    candidates = [
        f"https://{domain}/careers/SearchJobs",
        f"https://{domain}/SearchJobs",
        f"https://{domain}/en_US/careers/SearchJobs",
        urljoin(start_url, "/careers/SearchJobs"),
        urljoin(start_url, "/SearchJobs"),
    ]
    
    for url in candidates:
        try:
            resp = session.get(url, timeout=10)
            if resp.status_code == 200:
                if "article.article--result" in resp.text or "JobDetail" in resp.text or "SearchJobs" in url:
                    site["job_listing_endpoint"] = url
                    site["scraping_strategy"] = "HTML-List"
                    print(f"  [FOUND] {url}")
                    return site
        except:
            continue

    # 2. Deep Discovery (Crawl landing page for links)
    try:
        resp = session.get(start_url, timeout=15)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            links = soup.find_all('a', href=True)
            for link in links:
                text = link.get_text().lower()
                href = link['href']
                
                if "search" in text and "job" in text:
                    target = urljoin(start_url, href)
                    try:
                        t_resp = session.get(target, timeout=10)
                        if t_resp.status_code == 200 and ("article.article--result" in t_resp.text or "SearchJobs" in target):
                            site["job_listing_endpoint"] = target
                            site["scraping_strategy"] = "HTML-List"
                            print(f"  [DEEP FOUND] {target}")
                            return site
                    except:
                        continue
    except Exception as e:
        print(f"  [ERROR] Deep discovery failed for {domain}: {e}")

    return site


