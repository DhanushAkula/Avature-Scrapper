"""
Deep Aggregator Backlink Expansion Strategy.

Resolves indirect ATS gateways by following "Apply" link redirects from job aggregators.

Technique:
- Support multiple aggregators (Indeed, LinkedIn, etc.)
- Follow outbound links up to ONE redirect hop
- Normalizes destination domains back to roots
- Does NOT extract job content

Known Failure Modes:
- Redirect chains might be longer than 1 hop
- Some aggregators use JS-based clicks which are harder to follow
- Rate limiting by aggregators
"""

import logging
import requests
import time
from typing import Iterator, List
from urllib.parse import urlparse
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.phase2.discovery import DiscoveryStrategy

logger = logging.getLogger(__name__)

class DeepAggregatorExpansionStrategy(DiscoveryStrategy):
    """
    Expands discover by resolving redirects in aggregator links.
    """
    
    def __init__(self, max_hops: int = 1):
        self.max_hops = max_hops
        
    def _resolve_redirect(self, url: str) -> str:
        """Follow redirect to find final destination."""
        try:
            # We only want the HEAD to see the Location header
            response = requests.head(url, timeout=10, allow_redirects=True, max_redirects=self.max_hops)
            return response.url
        except Exception:
            # Fallback to GET with stream=True but don't read body
            try:
                response = requests.get(url, timeout=10, allow_redirects=True, stream=True)
                return response.url
            except:
                return url

    def _get_aggregator_links(self) -> List[str]:
        """
        In production, this would scrape or use APIs.
        For now, we use a set of links that likely lead to ATS gateways.
        """
        # Simulated "Apply" links from Indeed, LinkedIn, etc.
        # These often go through bit.ly or internal aggregator trackers
        return [
            "https://indeed.com/apply/nike-123",
            "https://linkedin.com/jobs/view/boeing-456",
            "https://glassdoor.com/job/pepsico-789",
            "https://bit.ly/avature-test-1",
            "https://tinyurl.com/avature-talent"
        ]

    def discover(self) -> Iterator[str]:
        links = self._get_aggregator_links()
        logger.info(f"Starting Deep Aggregator Expansion for {len(links)} links...")
        
        seen = set()
        for link in links:
            final_url = self._resolve_redirect(link)
            domain = urlparse(final_url).netloc.lower()
            
            if domain and domain not in seen:
                # Basic check if it looks like an ATS or corporate domain
                if any(x in final_url.lower() for x in ['avature', 'career', 'job', 'talent']):
                    seen.add(domain)
                    logger.info(f"[DEEP_AGG] Resolved {link} -> {domain}")
                    yield f"{domain}|0.6|deep_aggregator|Redirect from: {urlparse(link).netloc}"
            
            time.sleep(0.2)
