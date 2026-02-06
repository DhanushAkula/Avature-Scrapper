"""
Permission Service for Job Aggregation.
Enforces robots.txt compliance and scrape-permission policies.
"""

import urllib.robotparser
from urllib.parse import urlparse
import logging
import time
from typing import Dict, Optional

logger = logging.getLogger(__name__)

class PermissionService:
    """
    Checks if a given domain allows our bot to crawl/scrape.
    Maintains a simple in-memory cache for the session.
    """
    
    def __init__(self, user_agent: str = "*"):
        self.user_agent = user_agent
        self._cache: Dict[str, bool] = {} # domain -> is_allowed
        self._delay_cache: Dict[str, float] = {} # domain -> crawl_delay
    
    def is_allowed(self, domain: str) -> bool:
        """
        Check robots.txt for the given domain.
        Returns True if crawling '/' is allowed.
        """
        # Parse domain to ensure we have a clean root
        if not domain.startswith("http"):
            target_url = f"https://{domain}"
        else:
            target_url = domain
            
        parsed = urlparse(target_url)
        base_domain = parsed.netloc or parsed.path # Handle purely "example.com" input
        
        if base_domain in self._cache:
            return self._cache[base_domain]
            
        robots_url = f"https://{base_domain}/robots.txt"
        logger.debug(f"Checking access for {base_domain} at {robots_url}")
        
        rp = urllib.robotparser.RobotFileParser()
        rp.set_url(robots_url)
        
        try:
            rp.read()
             
            # Check permission for root path "/"
            allowed = rp.can_fetch(self.user_agent, "/")
            
            # Check usage limits
            crawl_delay = rp.crawl_delay(self.user_agent)
            if crawl_delay and crawl_delay > 10:
                logger.warning(f"Domain {base_domain} has excessive crawl-delay ({crawl_delay}s). Skipping.")
                allowed = False
            
            self._cache[base_domain] = allowed
            return allowed
            
        except Exception as e:
            logger.warning(f"Could not fetch/parse robots.txt for {base_domain}: {e}. Defaulting to ALLOWED.")
            # If robots.txt missing, we assume allowed.
            self._cache[base_domain] = True
            return True

    def get_crawl_delay(self, domain: str) -> Optional[float]:
        return self._delay_cache.get(domain)
