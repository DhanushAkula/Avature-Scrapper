"""
Endpoint Fingerprinting Discovery Strategy.

Detects Avature-powered career sites by probing known Avature backend endpoints,
even when sites use custom branding or non-standard domains.

Technique:
- Tests candidate domains against known Avature API endpoints
- Uses HEAD requests (lightweight) with GET fallback
- Treats HTTP 200/401/403 as positive signals (endpoint exists)
- Assigns confidence scores based on number of matching endpoints

Known Failure Modes:
- False positives if other ATS platforms use similar endpoint names
- May miss sites with heavily customized routing
- Network timeouts can reduce coverage
"""

import logging
import requests
from typing import Iterator, Dict, List, Tuple
from dataclasses import dataclass
import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.phase2.discovery import DiscoveryStrategy

logger = logging.getLogger(__name__)

@dataclass
class EndpointSignal:
    """Represents a detected Avature endpoint."""
    endpoint: str
    status_code: int
    response_time_ms: float

class EndpointFingerprintingStrategy(DiscoveryStrategy):
    """
    Discovers Avature sites by probing known backend endpoints.
    
    High-confidence signals:
    - Multiple endpoint matches (3+): 0.9 confidence
    - Two endpoint matches: 0.7 confidence
    - Single endpoint match: 0.3 confidence
    """
    
    # Known Avature endpoint patterns
    AVATURE_ENDPOINTS = [
        "/careers/SearchJobs",
        "/SearchJobs",
        "/AvatureAPI",
        "/services/careers",
        "/jobs/SearchJobs",
        "/careers/JobSearch",
        "/api/careers",
    ]
    
    def __init__(self, seed_domains: List[str] = None, timeout: int = 2):
        """
        Args:
            seed_domains: List of domains to test (e.g., Fortune 500 career sites)
            timeout: Request timeout in seconds (reduced to 2s for speed)
        """
        self.seed_domains = seed_domains or self._get_default_seeds()
        self.timeout = timeout
        
    def _get_default_seeds(self) -> List[str]:
        """Generate default seed domains from top Fortune 500 companies."""
        # Limited to top 50 companies for performance (endpoint probing is slow)
        companies = [
            # Top Technology
            "apple", "microsoft", "alphabet", "google", "amazon", "meta",
            "oracle", "salesforce", "adobe", "intel", "cisco", "ibm", "dell",
            
            # Top Retail
            "walmart", "target", "costco", "homedepot", "lowes", "bestbuy",
            
            # Top Healthcare
            "unitedhealth", "cvs", "walgreens", "cigna", "anthem",
            "pfizer", "merck", "jnj", "abbvie",
            
            # Top Financial
            "jpmorgan", "bankofamerica", "wellsfargo", "citi", "goldmansachs",
            
            # Top Energy
            "exxonmobil", "chevron", "shell", "bp",
            
            # Top Automotive
            "ford", "gm", "tesla", "toyota",
            
            # Top Aerospace
            "boeing", "lockheed", "raytheon",
            
            # Top Food & Beverage
            "pepsico", "coca-cola", "starbucks", "mcdonalds",
            
            # Top Other
            "fedex", "ups", "nike", "accenture"
        ]
        
        seeds = []
        for company in companies:
            seeds.append(f"careers.{company}.com")
            seeds.append(f"jobs.{company}.com")
            seeds.append(f"{company}.avature.net")
        
        return seeds
    
    def _probe_endpoint(self, domain: str, endpoint: str) -> Tuple[bool, int, float]:
        """
        Probe a single endpoint on a domain.
        
        Returns:
            (is_positive_signal, status_code, response_time_ms)
        """
        url = f"https://{domain}{endpoint}"
        
        try:
            # Try HEAD first (lightweight)
            import time
            start = time.time()
            response = requests.head(url, timeout=self.timeout, allow_redirects=True)
            elapsed_ms = (time.time() - start) * 1000
            
            # 200, 401, 403 are positive signals (endpoint exists)
            is_positive = response.status_code in [200, 401, 403]
            return is_positive, response.status_code, elapsed_ms
            
        except requests.exceptions.Timeout:
            logger.debug(f"Timeout probing {url}")
            return False, 0, 0
        except requests.exceptions.RequestException as e:
            logger.debug(f"Error probing {url}: {e}")
            return False, 0, 0
    
    def _calculate_confidence(self, matches: int) -> float:
        """Calculate confidence score based on number of endpoint matches."""
        if matches >= 3:
            return 0.9
        elif matches >= 2:
            return 0.7
        elif matches >= 1:
            return 0.3
        return 0.0
    
    def discover(self) -> Iterator[str]:
        """
        Probe seed domains for Avature endpoints.
        
        Yields:
            Domain strings with format: "domain|confidence|matched_endpoints"
        """
        logger.info(f"Starting Endpoint Fingerprinting on {len(self.seed_domains)} domains...")
        
        for domain in self.seed_domains:
            matched_endpoints = []
            
            for endpoint in self.AVATURE_ENDPOINTS:
                is_match, status, elapsed = self._probe_endpoint(domain, endpoint)
                
                if is_match:
                    matched_endpoints.append(f"{endpoint}:{status}")
                    logger.debug(f"[MATCH] {domain}{endpoint} -> {status} ({elapsed:.0f}ms)")
            
            if matched_endpoints:
                confidence = self._calculate_confidence(len(matched_endpoints))
                signals = ",".join(matched_endpoints)
                
                logger.info(f"[FINGERPRINT] {domain} - {len(matched_endpoints)} endpoints matched (confidence: {confidence})")
                
                # Yield domain with metadata
                # Format: domain|confidence|source|signals
                yield f"{domain}|{confidence}|endpoint_fingerprint|{signals}"
