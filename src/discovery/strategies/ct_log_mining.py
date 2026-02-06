"""
Certificate Transparency (CT) Log Mining Strategy.

Discovers hidden career subdomains by querying public Certificate Transparency logs.
Subdomains like careers.*, jobs.*, or talent.* often have SSL certificates issued 
well before they are linked publicly.

Technique:
- Queries public CT log records (e.g., via crt.sh)
- Filters for subdomains matching career keywords
- Normalizes and deduplicates results

Known Failure Modes:
- crt.sh API can be slow or rate-limited
- Certificates may exist for decommissioned sites
- Wildcard certificates obscure specific subdomains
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

class CTLogMiningStrategy(DiscoveryStrategy):
    """
    Queries CT logs for career-related subdomains of major companies.
    """
    
    KEYWORDS = ['careers', 'jobs', 'talent', 'recruiting', 'hiring']
    
    def __init__(self, target_domains: List[str] = None):
        # Default to a few high-value targets to demonstrate
        self.target_domains = target_domains or ["apple.com", "google.com", "microsoft.com", "nike.com", "bp.com"]
        
    def _query_crt_sh(self, domain: str) -> Set[str]:
        """Query crt.sh for a specific domain."""
        url = f"https://crt.sh/?q=%.{domain}&output=json"
        try:
            # Note: crt.sh is often slow/unstable, so we use a relatively short timeout
            # In a production system, we might use a dedicated CT log aggregator API
            response = requests.get(url, timeout=15)
            if response.status_code == 200:
                data = response.json()
                subdomains = set()
                for entry in data:
                    name_value = entry.get('name_value', '')
                    # names can be newline-separated
                    for name in name_value.split('\n'):
                        name = name.strip().lower()
                        if '*' in name: continue # Skip wildcards
                        
                        # Check if it's a career-related subdomain
                        if any(kw in name for kw in self.KEYWORDS):
                            subdomains.add(name)
                return subdomains
        except Exception as e:
            logger.debug(f"crt.sh query failed for {domain}: {e}")
        return set()

    def discover(self) -> Iterator[str]:
        logger.info(f"Starting CT Log Mining for {len(self.target_domains)} domains...")
        
        seen = set()
        for domain in self.target_domains:
            candidates = self._query_crt_sh(domain)
            for cand in candidates:
                if cand not in seen:
                    seen.add(cand)
                    logger.info(f"[CT_LOG] Found candidate: {cand}")
                    yield f"{cand}|0.4|ct_log_mining|Source: crt.sh"
