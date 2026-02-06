"""
Deduplication Filter for Phase 2 Discovery.
Ensures discovered candidates are novel (not in Urls.txt or input_urls.json).
"""

import json
import logging
from typing import Set
from urllib.parse import urlparse

logger = logging.getLogger(__name__)

class DeduplicationFilter:
    """
    Filters out domains that already exist in the known dataset.
    """
    
    def __init__(self, urls_txt_path: str, input_urls_json_path: str):
        self.urls_txt_path = urls_txt_path
        self.input_urls_json_path = input_urls_json_path
        self.known_domains: Set[str] = set()
        
    def load_existing_domains(self):
        """Load all known domains from Urls.txt and input_urls.json."""
        logger.info("Loading existing domains for deduplication...")
        
        # 1. Load from Urls.txt
        try:
            with open(self.urls_txt_path, 'r', encoding='utf-8', errors='ignore') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    # Parse URL to extract domain
                    try:
                        parsed = urlparse(line)
                        if parsed.netloc:
                            domain = parsed.netloc.lower()
                            self.known_domains.add(domain)
                    except:
                        continue
            logger.info(f"Loaded {len(self.known_domains)} unique domains from {self.urls_txt_path}")
        except FileNotFoundError:
            logger.warning(f"{self.urls_txt_path} not found. Skipping.")
        
        # 2. Load from input_urls.json
        try:
            with open(self.input_urls_json_path, 'r') as f:
                data = json.load(f)
                for entry in data:
                    domain = entry.get("original_domain", "").lower()
                    if domain:
                        self.known_domains.add(domain)
            logger.info(f"Total unique domains after loading input_urls.json: {len(self.known_domains)}")
        except FileNotFoundError:
            logger.warning(f"{self.input_urls_json_path} not found. Skipping.")
        except json.JSONDecodeError as e:
            logger.error(f"Error parsing {self.input_urls_json_path}: {e}")
    
    def is_novel(self, candidate: str) -> bool:
        """Check if a candidate domain is novel (not in known set)."""
        candidate_clean = candidate.lower().strip()
        # Remove protocol if present
        if candidate_clean.startswith("http://"):
            candidate_clean = candidate_clean[7:]
        if candidate_clean.startswith("https://"):
            candidate_clean = candidate_clean[8:]
        if candidate_clean.endswith("/"):
            candidate_clean = candidate_clean[:-1]
            
        return candidate_clean not in self.known_domains
    
    def filter_novel(self, candidates: list) -> list:
        """Filter a list of candidates to return only novel ones."""
        novel = []
        for candidate in candidates:
            if self.is_novel(candidate):
                novel.append(candidate)
            else:
                logger.debug(f"[DUPLICATE] {candidate} already exists in known domains.")
        
        logger.info(f"Filtered {len(candidates)} candidates -> {len(novel)} novel candidates")
        return novel
