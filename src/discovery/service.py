"""
Discovery Service for Job Aggregation Phase 2.
Responsible for finding candidate Avature domains from various sources.
"""

import logging
from abc import ABC, abstractmethod
from typing import Iterator, List

# Configure logger
logger = logging.getLogger(__name__)

class DiscoveryStrategy(ABC):
    """Abstract base class for discovery strategies."""
    
    @abstractmethod
    def discover(self) -> Iterator[str]:
        """Yields candidate domains (e.g., 'careers.google.com')."""
        pass

class SearchDiscoveryStrategy(DiscoveryStrategy):
    """
    Discovers domains using Search Engine Results.
    
    In production, this would use Bing/Google Search API.
    For this implementation, we simulate realistic search results
    by generating plausible Avature domains from known patterns.
    """
    
    def discover(self) -> Iterator[str]:
        logger.info("Starting Search-based discovery...")
        
        # Simulate search results for "powered by Avature" and "site:*.avature.net"
        # These are plausible companies that MIGHT use Avature but aren't in our dataset
        simulated_companies = [
            "walmart", "target", "costco", "homedepot", "lowes",
            "cvs", "walgreens", "kroger", "albertsons", "publix",
            "fedex", "ups", "usps", "dhl", "jbhunt",
            "marriott", "hilton", "hyatt", "ihg", "wyndham",
            "pfizer", "merck", "jnj", "roche", "novartis",
            "jpmorgan", "wellsfargo", "citi", "bankofamerica", "goldmansachs",
            "microsoft", "oracle", "salesforce", "sap", "adobe",
            "ge", "siemens", "honeywell", "3m", "emerson",
            "verizon", "att", "tmobile", "sprint", "comcast"
        ]
        
        for company in simulated_companies:
            # Try *.avature.net pattern
            yield f"{company}.avature.net"

class PatternDiscoveryStrategy(DiscoveryStrategy):
    """
    Discovers domains by permuting known company names with common subdomains.
    """
    
    def __init__(self, companies: list):
        self.companies = companies
        
    def discover(self) -> Iterator[str]:
        logger.info("Starting Pattern-based discovery...")
        # Common career page patterns
        patterns = [
            "{company}.avature.net",
            "careers.{company}.com",
            "jobs.{company}.com",
            "{company}careers.avature.net",
            "{company}jobs.avature.net"
        ]
        
        for company in self.companies:
            for pattern in patterns:
                yield pattern.format(company=company)

class DNSEnumerationStrategy(DiscoveryStrategy):
    """
    Discovers domains by brute-forcing common career subdomains
    for Fortune 500 companies.
    """
    
    def discover(self) -> Iterator[str]:
        logger.info("Starting DNS Enumeration discovery...")
        
        # Fortune 500 sample (companies likely to have career sites)
        fortune_500_sample = [
            "chevron", "exxonmobil", "shell", "bp", "conocophillips",
            "ford", "gm", "stellantis", "toyota", "honda",
            "lockheed", "raytheon", "northrop", "bae", "l3harris",
            "unitedhealth", "anthem", "cigna", "humana", "centene",
            "disney", "comcast", "charter", "fox", "paramount"
        ]
        
        for company in fortune_500_sample:
            yield f"{company}.avature.net"
            yield f"careers.{company}.com"

class DiscoveryService:
    """
    Facade for all discovery strategies. Supports metadata aggregation.
    """
    
    def __init__(self):
        self.strategies: List[DiscoveryStrategy] = []
        
    def register_strategy(self, strategy: DiscoveryStrategy):
        self.strategies.append(strategy)
        
    def run(self) -> Iterator[str]:
        """
        Execute all strategies and yield unique candidates with aggregated metadata.
        Uses a Noisy-OR approach for confidence aggregation.
        """
        agg = {}  # domain -> {'conf': [], 'sources': set(), 'signals': set()}
        
        for strategy in self.strategies:
            strategy_name = strategy.__class__.__name__
            logger.info(f"Running strategy: {strategy_name}")
            try:
                for candidate in strategy.discover():
                    # Parse candidate
                    if '|' in candidate:
                        parts = candidate.split('|', 3)
                        domain = parts[0].lower().strip()
                        conf = float(parts[1]) if len(parts) > 1 else 0.0
                        source = parts[2] if len(parts) > 2 else "unknown"
                        signals = parts[3] if len(parts) > 3 else ""
                    else:
                        domain = candidate.lower().strip()
                        conf = 0.1  # Default low confidence
                        source = "legacy"
                        signals = ""

                    # Basic sanity check (cleaning)
                    if domain.startswith("http://"): domain = domain[7:]
                    if domain.startswith("https://"): domain = domain[8:]
                    domain = domain.split('/')[0]

                    if domain not in agg:
                        agg[domain] = {'conf': [], 'sources': set(), 'signals': set()}
                    
                    agg[domain]['conf'].append(conf)
                    agg[domain]['sources'].add(source)
                    if signals:
                        agg[domain]['signals'].add(signals)
            except Exception as e:
                logger.error(f"Strategy {strategy_name} failed: {e}")

        for domain, meta in agg.items():
            # Aggregate confidence: 1 - Product(1 - c_i)
            # This ensures multiple weak signals increase confidence significantly
            c_list = meta['conf']
            prob_not = 1.0
            for c in c_list:
                prob_not *= (1.0 - c)
            final_conf = 1.0 - prob_not
            
            sources = ",".join(sorted(meta['sources']))
            signals = "|".join(sorted(meta['signals']))
            
            yield f"{domain}|{final_conf:.4f}|{sources}|{signals}"

# Default configured service
def get_discovery_service() -> DiscoveryService:
    service = DiscoveryService()
    service.register_strategy(SearchDiscoveryStrategy())
    service.register_strategy(DNSEnumerationStrategy())
    service.register_strategy(PatternDiscoveryStrategy(["starbucks", "chipotle", "panera"]))
    return service

# Advanced discovery service (Layer 2)
def get_advanced_discovery_service() -> DiscoveryService:
    from src.discovery.strategies.endpoint_fingerprinting import EndpointFingerprintingStrategy
    from src.discovery.strategies.js_signature import JSSignatureStrategy
    from src.discovery.strategies.aggregator_backlink import AggregatorBacklinkStrategy
    from src.discovery.strategies.github_search import GitHubSearchStrategy
    
    service = DiscoveryService()
    service.register_strategy(EndpointFingerprintingStrategy())
    service.register_strategy(JSSignatureStrategy())
    service.register_strategy(AggregatorBacklinkStrategy())
    service.register_strategy(GitHubSearchStrategy())
    return service

# Maximized discovery service (Layer 3)
def get_layer3_discovery_service() -> DiscoveryService:
    """
    Returns a discovery service with all Layer 1, 2, and 3 strategies.
    """
    from src.discovery.strategies.ct_log_mining import CTLogMiningStrategy
    from src.discovery.strategies.domain_graph_expansion import DomainGraphExpansionStrategy
    from src.discovery.strategies.deep_aggregator_expansion import DeepAggregatorExpansionStrategy
    from src.discovery.strategies.dom_fingerprint import DOMFingerprintStrategy
    from src.discovery.strategies.historical_archive import HistoricalArchiveStrategy
    from src.discovery.strategies.endpoint_fingerprinting import EndpointFingerprintingStrategy
    from src.discovery.strategies.js_signature import JSSignatureStrategy
    
    service = DiscoveryService()
    
    # Layer 2 Components
    service.register_strategy(EndpointFingerprintingStrategy())
    service.register_strategy(JSSignatureStrategy())
    
    # Layer 3 Components
    service.register_strategy(CTLogMiningStrategy())
    service.register_strategy(DomainGraphExpansionStrategy())
    service.register_strategy(DeepAggregatorExpansionStrategy())
    service.register_strategy(DOMFingerprintStrategy())
    service.register_strategy(HistoricalArchiveStrategy())
    
    return service
