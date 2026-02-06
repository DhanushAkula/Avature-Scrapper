import argparse
import requests
from urllib.parse import urlparse
import json
import concurrent.futures
import re
from typing import Dict, List, Optional

def extract_subdomains(file_path: str) -> List[str]:
    """Parse Urls.txt and return a list of unique unique base domains (e.g., abbvie.avature.net)."""
    unique_domains = set()
    try:
        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                # Remove line numbers if present (e.g., "1: http://...")
                if re.match(r'^\d+:', line):
                    line = line.split(':', 1)[1].strip()
                
                parsed = urlparse(line)
                if parsed.netloc:
                   # Clean up port numbers or other noise if necessary, though netloc usually handles it
                   # We specifically want xxx.avature.net
                   if 'avature.net' in parsed.netloc:
                        unique_domains.add(parsed.netloc)
    except FileNotFoundError:
        print(f"Error: {file_path} not found.")
        return []
    
    return sorted(list(unique_domains))

def check_site(domain: str) -> Dict:
    """
    Checks a single domain to see if it's a live Avature site and finds the job endpoint.
    Returns a dictionary with site details.
    """
    result = {
        "original_domain": domain,
        "valid_avature": False,
        "canonical_url": f"https://{domain}",
        "job_listing_endpoint": None,
        "scraping_strategy": None,
        "notes": []
    }

    # 1. Check Root / Career Page Reachability
    try:
        # Try https first
        base_url = f"https://{domain}"
        
        # Determine likely career Path
        # Common Avature paths: /careers, /, /talent
        test_paths = ["/careers", "/", "/talent"]
        
        working_url = None
        
        session = requests.Session()
        # User-Agent is important as some sites block generic python requests
        session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.114 Safari/537.36'
        })
        
        # Step 1: Find the main entry point
        for path in test_paths:
            try:
                test_url = f"{base_url}{path}"
                resp = session.get(test_url, timeout=10, allow_redirects=True)
                if resp.status_code == 200:
                    working_url = resp.url
                    # Simple check for "avature" in HTML or specific headers could be added here
                    # But for now, if it resolves on *.avature.net, it's likely Avature.
                    # We can check for a specific Avature global var in JS
                    if "avature" in resp.text.lower() or "avature" in domain: 
                         result["valid_avature"] = True
                         result["canonical_url"] = working_url
                    break
            except requests.RequestException:
                continue
        
        if not result["valid_avature"]:
            result["notes"].append("Could not verify as active Avature site (connection failed or no keyword match).")
            return result

        # Step 2: Discovery Job Endpoint
        # Try proper API/Search endpoints
        # Common pattern: /careers/SearchJobs
        
        # We need to construct the search url relative to the canonical one if possible, 
        # but often it's just base_domain + /careers/SearchJobs or /SearchJobs
        
        # Let's try standard endpoints on the valid domain
        api_candidates = [
            f"https://{domain}/careers/SearchJobs",
            f"https://{domain}/SearchJobs",
            f"https://{domain}/en_US/careers/SearchJobs", # frequent locale pattern
        ]
        
        for api_url in api_candidates:
             try:
                # SearchJobs usually expects a POST or GET. GET often returns HTML or JSON depending on Accept header
                # Let's try GET first
                search_resp = session.get(api_url, timeout=5)
                if search_resp.status_code == 200:
                    content_type = search_resp.headers.get('Content-Type', '')
                    if 'json' in content_type:
                        result["job_listing_endpoint"] = api_url
                        result["scraping_strategy"] = "API-JSON"
                        result["notes"].append("Direct JSON endpoint found via GET.")
                        break
                    elif 'html' in content_type:
                        # It might be an HTML returning endpoint, which is still scrapable
                        # Check if it actually looks like a job list
                        if "JobDetail" in search_resp.text or "job-list" in search_resp.text:
                             result["job_listing_endpoint"] = api_url
                             result["scraping_strategy"] = "HTML-List"
                             result["notes"].append("HTML Job Search page found.")
                             break
             except:
                 pass
        
        if not result["job_listing_endpoint"]:
            # Fallback note
            result["notes"].append("Specific JobSearch endpoint not confirmed; requires crawling canonical URL.")

    except Exception as e:
        result["notes"].append(f"Error during check: {str(e)}")

    return result


