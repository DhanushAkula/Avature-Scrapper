"""
JavaScript Asset Signature Discovery Strategy.

Detects Avature-powered career sites by identifying Avature-specific JavaScript
assets loaded by the page, even when the domain doesn't follow standard patterns.

Technique:
- Fetches homepage HTML
- Parses <script src="..."> tags
- Regex matches for Avature asset patterns
- Does NOT execute JavaScript

Signals:
- Script URLs containing "avature", "avature-careers", "avature.min.js"
- Inline script references to Avature APIs

Known Failure Modes:
- Sites using heavily minified/obfuscated asset names
- Sites loading JS dynamically (not in initial HTML)
- CDN-hosted assets with generic names
"""

import logging
import requests
import re
from typing import Iterator, List, Set
from bs4 import BeautifulSoup
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.phase2.discovery import DiscoveryStrategy

logger = logging.getLogger(__name__)

class JSSignatureStrategy(DiscoveryStrategy):
    """
    Discovers Avature sites by detecting Avature-specific JavaScript assets.
    
    Confidence scoring:
    - Multiple Avature JS references: 0.8
    - Single Avature JS reference: 0.5
    """
    
    # Regex patterns for Avature JS assets
    AVATURE_JS_PATTERNS = [
        r'avature[.-]',
        r'avature\.min\.js',
        r'avature-careers',
        r'AvatureAPI',
        r'/avature/',
    ]
    
    def __init__(self, seed_domains: List[str] = None, timeout: int = 10):
        self.seed_domains = seed_domains or self._get_default_seeds()
        self.timeout = timeout
        self.compiled_patterns = [re.compile(p, re.IGNORECASE) for p in self.AVATURE_JS_PATTERNS]
    
    def _get_default_seeds(self) -> List[str]:
        """Generate career page URLs for Fortune 500 companies."""
        # Match endpoint fingerprinting seed list
        companies = [
            # Technology
            "apple", "microsoft", "alphabet", "google", "amazon", "meta", "oracle",
            "salesforce", "adobe", "intel", "cisco", "ibm", "dell", "hp", "sap",
            "vmware", "servicenow", "workday", "nvidia", "amd", "qualcomm",
            
            # Retail
            "walmart", "target", "costco", "homedepot", "lowes", "bestbuy", "macys",
            "nordstrom", "kohls", "tjx", "gap", "autozone", "oreilly",
            
            # Healthcare
            "unitedhealth", "cvs", "walgreens", "cigna", "anthem", "humana",
            "pfizer", "merck", "jnj", "abbvie", "bristol-myers", "amgen", "gilead",
            "mckesson", "cardinal", "labcorp", "quest",
            
            # Financial
            "jpmorgan", "bankofamerica", "wellsfargo", "citi", "goldmansachs",
            "schwab", "fidelity", "blackrock", "capitalone", "usbank", "pnc",
            "visa", "mastercard", "paypal", "square",
            
            # Energy
            "exxonmobil", "chevron", "conocophillips", "shell", "bp", "total",
            
            # Automotive
            "ford", "gm", "tesla", "toyota", "honda", "nissan",
            
            # Aerospace
            "boeing", "lockheed", "raytheon", "northrop", "ge-aerospace",
            
            # Food & Beverage
            "pepsico", "coca-cola", "mondelez", "kraft-heinz", "starbucks",
            "mcdonalds", "yum", "chipotle", "dominos",
            
            # Telecom & Media
            "verizon", "att", "tmobile", "comcast", "charter", "disney", "netflix",
            
            # Industrial
            "ge", "caterpillar", "deere", "3m", "emerson", "honeywell",
            
            # Transportation
            "fedex", "ups", "delta", "united", "american-airlines", "southwest",
            
            # Insurance
            "metlife", "prudential", "aig", "travelers", "progressive", "allstate",
            
            # Other
            "nike", "adidas", "accenture", "deloitte"
        ]
        
        seeds = []
        for company in companies:
            seeds.append(f"careers.{company}.com")
            seeds.append(f"jobs.{company}.com")
        
        return seeds
    
    def _fetch_html(self, domain: str) -> str:
        """Fetch homepage HTML."""
        url = f"https://{domain}"
        
        try:
            response = requests.get(url, timeout=self.timeout, allow_redirects=True)
            if response.status_code == 200:
                return response.text
        except requests.exceptions.RequestException as e:
            logger.debug(f"Error fetching {url}: {e}")
        
        return ""
    
    def _extract_script_sources(self, html: str) -> Set[str]:
        """Extract all script src URLs from HTML."""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            scripts = soup.find_all('script', src=True)
            return {script['src'] for script in scripts}
        except Exception as e:
            logger.debug(f"Error parsing HTML: {e}")
            return set()
    
    def _detect_avature_signatures(self, script_urls: Set[str], html: str) -> List[str]:
        """Detect Avature signatures in script URLs and inline scripts."""
        matches = []
        
        # Check script src URLs
        for script_url in script_urls:
            for pattern in self.compiled_patterns:
                if pattern.search(script_url):
                    matches.append(f"script_src:{script_url[:100]}")
                    break
        
        # Check inline scripts for Avature API references
        if not matches:
            for pattern in self.compiled_patterns:
                if pattern.search(html):
                    matches.append(f"inline_reference:{pattern.pattern}")
                    break
        
        return matches
    
    def discover(self) -> Iterator[str]:
        """
        Scan seed domains for Avature JavaScript signatures.
        
        Yields:
            Domain strings with format: "domain|confidence|source|signals"
        """
        logger.info(f"Starting JS Signature scanning on {len(self.seed_domains)} domains...")
        
        for domain in self.seed_domains:
            html = self._fetch_html(domain)
            
            if not html:
                continue
            
            script_urls = self._extract_script_sources(html)
            matches = self._detect_avature_signatures(script_urls, html)
            
            if matches:
                confidence = 0.8 if len(matches) > 1 else 0.5
                signals = ",".join(matches)
                
                logger.info(f"[JS_SIGNATURE] {domain} - {len(matches)} Avature JS references found (confidence: {confidence})")
                
                yield f"{domain}|{confidence}|js_signature|{signals}"
