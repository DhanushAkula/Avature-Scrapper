"""
DOM Micro-Fingerprint Strategy.

Identifies Avature usage via subtle, recurring DOM or HTML micro-patterns
that are common across branded and white-labeled Avature instances.

Technique:
- Scans for hidden input names (e.g., 'PortalID', 'SearchJobID')
- Looks for data-* attributes (e.g., 'data-avature-portal')
- Detects embedded JSON keys unique to Avature's frontend JS
- Assigns heuristic score

Known Failure Modes:
- Elements may be dynamically injected via JS (missed by static GET)
- Patterns may change in new platform versions
"""

import logging
import requests
import re
from typing import Iterator, List, Dict
from bs4 import BeautifulSoup
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.phase2.discovery import DiscoveryStrategy

logger = logging.getLogger(__name__)

class DOMFingerprintStrategy(DiscoveryStrategy):
    """
    Scans pages for Avature DOM micro-footprints.
    """
    
    # Subtle patterns found in Avature portals
    FINGERPRINTS = {
        'input_names': ['PortalID', 'SearchJobID', 'oid', 'CSRFToken'],
        'data_attrs': ['data-avature-portal', 'data-avature-path', 'data-avature-component'],
        'json_keys': ['avaturePortalConfig', 'avatureInit', 'avature_translation'],
        'classes': ['av-search-results', 'av-job-card', 'avature-portal-container']
    }
    
    def __init__(self, seed_domains: List[str] = None):
        # Use top domains as seeds
        self.seed_domains = seed_domains or ["careers.apple.com", "jobs.intel.com", "careers.bp.com"]
        
    def _analyze_dom(self, html: str) -> Dict[str, List[str]]:
        """Extract features from HTML."""
        matches = []
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            # 1. Hidden Inputs
            for name in self.FINGERPRINTS['input_names']:
                if soup.find('input', attrs={'name': name}):
                    matches.append(f"hidden_input:{name}")
                    
            # 2. Data Attributes
            for attr in self.FINGERPRINTS['data_attrs']:
                if soup.find(attrs={attr: True}):
                    matches.append(f"data_attr:{attr}")
                    
            # 3. JSON Keys in Text
            for key in self.FINGERPRINTS['json_keys']:
                if key in html:
                    matches.append(f"json_key:{key}")
                    
            # 4. Classes
            for cls in self.FINGERPRINTS['classes']:
                if soup.find(class_=cls):
                    matches.append(f"class:{cls}")
                    
        except Exception as e:
            logger.debug(f"DOM analysis failed: {e}")
            
        return matches

    def discover(self) -> Iterator[str]:
        logger.info(f"Starting DOM Micro-Fingerprinting on {len(self.seed_domains)} domains...")
        
        for domain in self.seed_domains:
            url = f"https://{domain}"
            try:
                response = requests.get(url, timeout=10)
                if response.status_code == 200:
                    matches = self._analyze_dom(response.text)
                    if matches:
                        confidence = min(0.3 + (0.2 * len(matches)), 0.9)
                        signals = ",".join(matches)
                        logger.info(f"[DOM_FINGERPRINT] {domain} - Found {len(matches)} features (conf: {confidence})")
                        yield f"{domain}|{confidence}|dom_fingerprint|{signals}"
            except Exception as e:
                logger.debug(f"Failed to fetch {url} for DOM fingerprinting: {e}")
