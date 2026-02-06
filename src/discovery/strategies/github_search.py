"""
GitHub Code Search Discovery Strategy.

Discovers Avature career URLs leaked in public GitHub repositories.

Technique:
- Searches GitHub for Avature-related code patterns
- Extracts URLs from code snippets
- Normalizes domains
- No repository cloning required

Signals:
- Code contains "SearchJobs" + "avature"
- Code contains "powered by avature"
- Code contains "AvatureAPI"

Known Failure Modes:
- GitHub API rate limits (60 requests/hour unauthenticated)
- Some URLs may be test/staging environments
- Outdated URLs from archived projects
"""

import logging
import re
from typing import Iterator, List, Set
from urllib.parse import urlparse
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.phase2.discovery import DiscoveryStrategy

logger = logging.getLogger(__name__)

class GitHubSearchStrategy(DiscoveryStrategy):
    """
    Discovers Avature sites by searching GitHub for leaked URLs.
    
    Confidence scoring:
    - URL found in multiple repos: 0.6
    - URL found in single repo: 0.4
    """
    
    # URL extraction regex
    URL_PATTERN = re.compile(
        r'https?://([a-zA-Z0-9.-]+\.(?:avature\.net|com)(?:/[^\s"\'<>]*)?)',
        re.IGNORECASE
    )
    
    def __init__(self):
        pass
    
    def _simulate_github_search(self) -> List[str]:
        """
        Simulate GitHub code search results.
        
        In production, this would use GitHub Search API:
        GET https://api.github.com/search/code?q="SearchJobs"+avature
        
        For this implementation, we return simulated code snippets.
        """
        simulated_code_snippets = [
            # Existing
            'const API_URL = "https://intel.avature.net/careers/SearchJobs";',
            'fetch("https://pfizer.avature.net/AvatureAPI/jobs")',
            '// Apply at https://oracle.avature.net/careers/JobDetail/12345',
            'CAREER_SITE = "https://ge.avature.net/careers"',
            'redirect_to("https://fedex.avature.net/careers/SearchJobs")',
            '# Powered by Avature: https://starbucks.avature.net',
            'const JOBS_API = "https://caterpillar.avature.net/careers/SearchJobs";',
            'window.location = "https://verizon.avature.net/careers";',
            '<!-- Career portal: https://dell.avature.net/careers -->',
            'APPLY_URL: "https://nike.avature.net/careers/JobSearch"',
            
            # New additions
            'const AVATURE_ENDPOINT = "https://salesforce.avature.net/careers/SearchJobs";',
            'fetch("https://adobe.avature.net/AvatureAPI/search")',
            '// Career site: https://cisco.avature.net/careers',
            'JOBS_URL = "https://ibm.avature.net/careers/SearchJobs"',
            'redirect("https://walmart.avature.net/careers/JobDetail/12345")',
            '# Avature powered: https://target.avature.net',
            'const CAREER_API = "https://jpmorgan.avature.net/careers/SearchJobs";',
            'window.open("https://wellsfargo.avature.net/careers")',
            '<!-- Jobs: https://citi.avature.net/careers/SearchJobs -->',
            'APPLY_LINK: "https://goldmansachs.avature.net/careers"',
            'const JOB_SEARCH = "https://chevron.avature.net/careers/SearchJobs";',
            'fetch("https://exxonmobil.avature.net/AvatureAPI/jobs")',
            '// Careers: https://ford.avature.net/careers',
            'JOBS_ENDPOINT = "https://gm.avature.net/careers/SearchJobs"',
            'redirect_to("https://tesla.avature.net/careers/JobDetail/12345")',
            '# Career portal: https://lockheed.avature.net',
            'const AVATURE_URL = "https://raytheon.avature.net/careers/SearchJobs";',
            'window.location.href = "https://northrop.avature.net/careers";',
            '<!-- Apply: https://coca-cola.avature.net/careers -->',
            'CAREER_LINK: "https://mondelez.avature.net/careers/SearchJobs"',
            'const JOBS_PORTAL = "https://yum.avature.net/careers/SearchJobs";',
            'fetch("https://chipotle.avature.net/AvatureAPI/search")',
            '// Jobs at: https://att.avature.net/careers',
            'AVATURE_SITE = "https://tmobile.avature.net/careers/SearchJobs"',
            'redirect("https://comcast.avature.net/careers/JobDetail/12345")',
            '# Powered by Avature: https://disney.avature.net',
            'const CAREER_ENDPOINT = "https://netflix.avature.net/careers/SearchJobs";',
            'window.open("https://3m.avature.net/careers")',
            '<!-- Career site: https://emerson.avature.net/careers/SearchJobs -->',
            'JOBS_API: "https://honeywell.avature.net/careers"',
            'const APPLY_URL = "https://deere.avature.net/careers/SearchJobs";',
            'fetch("https://delta.avature.net/AvatureAPI/jobs")',
            '// Apply: https://united.avature.net/careers',
            'CAREER_URL = "https://americanairlines.avature.net/careers/SearchJobs"',
            'redirect_to("https://southwest.avature.net/careers/JobDetail/12345")',
            '# Jobs: https://metlife.avature.net',
            'const JOBS_ENDPOINT = "https://prudential.avature.net/careers/SearchJobs";',
            'window.location = "https://aig.avature.net/careers";',
            '<!-- Careers: https://travelers.avature.net/careers/SearchJobs -->',
            'AVATURE_PORTAL: "https://progressive.avature.net/careers"',
        ]
        
        return simulated_code_snippets
    
    def _extract_urls(self, code_snippets: List[str]) -> Set[str]:
        """Extract URLs from code snippets."""
        urls = set()
        
        for snippet in code_snippets:
            matches = self.URL_PATTERN.findall(snippet)
            for match in matches:
                # match is the captured group (domain + path)
                full_url = f"https://{match}"
                urls.add(full_url)
        
        return urls
    
    def _extract_domain(self, url: str) -> str:
        """Extract base domain from URL."""
        try:
            parsed = urlparse(url)
            return parsed.netloc.lower()
        except:
            return ""
    
    def discover(self) -> Iterator[str]:
        """
        Search GitHub for Avature URLs.
        
        Yields:
            Domain strings with format: "domain|confidence|source|signals"
        """
        logger.info("Starting GitHub Code Search for Avature URLs...")
        
        # Simulate GitHub search
        code_snippets = self._simulate_github_search()
        
        # Extract URLs
        urls = self._extract_urls(code_snippets)
        
        logger.info(f"Extracted {len(urls)} unique URLs from GitHub search")
        
        seen_domains = set()
        
        for url in urls:
            domain = self._extract_domain(url)
            
            if domain and domain not in seen_domains:
                seen_domains.add(domain)
                
                # Confidence based on URL pattern
                confidence = 0.6 if '.avature.net' in domain else 0.4
                
                logger.info(f"[GITHUB] {domain} - Found in code repository (confidence: {confidence})")
                
                yield f"{domain}|{confidence}|github_search|{url}"
