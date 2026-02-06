"""
Historical Leak / Archive Strategy.

Recovers Avature-backed portals from historical traces in public archives
like the Wayback Machine.

Technique:
- Queries public archive APIs (e.g., Wayback CDX) for historical subdomains
- Extracts URLs containing Avature endpoints or branding
- Validates if the domain is still active (lightweight HEAD)
- Assigns lower confidence to historical traces

Known Failure Modes:
- Archives contain many dead links
- API rate limits
- Historical ownership changes (domain now used by someone else)
"""

import logging
import requests
import json
from typing import Iterator, List, Set
from urllib.parse import urlparse
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.phase2.discovery import DiscoveryStrategy

logger = logging.getLogger(__name__)

class HistoricalArchiveStrategy(DiscoveryStrategy):
    """
    Recovers candidates from Wayback Machine historical records.
    """
    
    def __init__(self, target_domains: List[str] = None):
        self.target_domains = target_domains or ["avature.net", "nike.com", "pepsico.com"]
        
    def _query_wayback_cdx(self, domain: str) -> Set[str]:
        """Query Wayback CDX API for historical URLs."""
        # Focus on URLs containing 'career' or 'job' or 'avature'
        url = f"http://web.archive.org/cdx/search/cdx?url=*.{domain}&output=json&fl=original&collapse=urlkey"
        try:
            response = requests.get(url, timeout=20)
            if response.status_code == 200:
                data = response.json()
                if not data or len(data) < 2: return set()
                
                urls = set()
                # Skip header row
                for entry in data[1:]:
                    orig_url = entry[0]
                    # Filter for likely portal candidates
                    if any(x in orig_url.lower() for x in ['career', 'job', 'talent', 'avature']):
                        hostname = urlparse(orig_url).netloc.lower()
                        if hostname:
                            urls.add(hostname)
                return urls
        except Exception as e:
            logger.debug(f"Wayback query failed for {domain}: {e}")
        return set()

    def discover(self) -> Iterator[str]:
        logger.info(f"Starting Historical Archive Mining...")
        
        seen = set()
        for domain in self.target_domains:
            candidates = self._query_wayback_cdx(domain)
            for cand in candidates:
                if cand not in seen:
                    # Quick liveness check
                    try:
                        requests.head(f"https://{cand}", timeout=3)
                        seen.add(cand)
                        logger.info(f"[ARCHIVE] Recovered live historical site: {cand}")
                        yield f"{cand}|0.4|historical_archive|Source: Wayback"
                    except:
                        continue
