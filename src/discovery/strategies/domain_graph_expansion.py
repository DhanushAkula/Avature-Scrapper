"""
Domain Graph Expansion Strategy.

Expands discovery from known Avature customers into subsidiaries, regional domains,
and related brand domains.

Technique:
- Uses verified Avature domains as seed nodes
- Permutes subdomains (e.g., careers.ni.com -> careers.cn.nike.com)
- Infers parent/child relationships
- Limits depth to 2 to avoid combinatorial explosion

Known Failure Modes:
- May generate many non-existent domains
- Reliance on pattern regularity
"""

import logging
from typing import Iterator, List, Set, Dict
import json
import sys
import os

project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from src.phase2.discovery import DiscoveryStrategy

logger = logging.getLogger(__name__)

class DomainGraphExpansionStrategy(DiscoveryStrategy):
    """
    Expands known Avature domains into related variations.
    """
    
    REGIONS = ['uk', 'us', 'eu', 'asia', 'cn', 'de', 'fr', 'ca', 'au', 'in', 'jp']
    
    def __init__(self, seed_file: str = "discovered_urls.json"):
        self.seed_file = seed_file
        
    def _load_seeds(self) -> List[str]:
        """Load already verified domains."""
        seeds = []
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))), self.seed_file)
        if os.path.exists(path):
            try:
                with open(path, 'r') as f:
                    data = json.load(f)
                    for entry in data:
                        seeds.append(entry.get('original_domain', ''))
            except:
                pass
        return [s for s in seeds if s]

    def _expand_domain(self, domain: str) -> Set[str]:
        """Generate variations of a known domain."""
        variations = set()
        parts = domain.split('.')
        
        # 1. Regional prefixing (careers.nike.com -> careers-uk.nike.com)
        if 'careers' in parts[0]:
            for reg in self.REGIONS:
                variations.add(f"{parts[0]}-{reg}.{'.'.join(parts[1:])}")
                variations.add(f"{reg}-{parts[0]}.{'.'.join(parts[1:])}")
                variations.add(f"{reg}.{domain}")
                
        # 2. Avature-specific regional variations (nike.avature.net -> nike-eu.avature.net)
        if 'avature.net' in domain:
            base = parts[0]
            for reg in self.REGIONS:
                variations.add(f"{base}-{reg}.avature.net")
                variations.add(f"{base}{reg}.avature.net")

        return variations

    def discover(self) -> Iterator[str]:
        seeds = self._load_seeds()
        logger.info(f"Starting Domain Graph Expansion from {len(seeds)} verified seeds...")
        
        seen = set()
        for seed in seeds:
            expanded = self._expand_domain(seed)
            for cand in expanded:
                if cand not in seen:
                    seen.add(cand)
                    yield f"{cand}|0.5|domain_graph_expansion|Parent: {seed}"
