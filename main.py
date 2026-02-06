import argparse
import json
import os
import logging
import concurrent.futures
from datetime import datetime

from src.verification.checker import check_site, extract_subdomains
from src.discovery.service import get_layer3_discovery_service
from src.discovery.service import DiscoveryService
from src.enrichment.enricher import discover_endpoint
from src.scraping.scraper import scrape_site
from src.utils.deduplication import DeduplicationFilter
from src.utils.permissions import PermissionService

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("UnifiedOrchestrator")

# Constants
OUTPUT_DIR = "output"
URLS_TXT = "Urls.txt"
VERIFIED_SEEDS_JSON = os.path.join(OUTPUT_DIR, "verified_seed_urls.json")
DISCOVERED_DOMAINS_JSON = os.path.join(OUTPUT_DIR, "discovered_domains.json")
ENRICHED_DOMAINS_JSON = os.path.join(OUTPUT_DIR, "enriched_domains.json")
ALL_SITES_TO_SCRAPE_JSON = os.path.join(OUTPUT_DIR, "all_sites_to_scrape.json")
JOBS_JSON = os.path.join(OUTPUT_DIR, "jobs.json")

def ensure_output_dir():
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR)

def verify_seeds_stage(limit=0):
    logger.info("### STAGE: Verify Seeds ###")
    domains = extract_subdomains(URLS_TXT)
    if limit > 0:
        domains = domains[:limit]
    
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=50) as executor:
        future_to_domain = {executor.submit(check_site, d): d for d in domains}
        for i, future in enumerate(concurrent.futures.as_completed(future_to_domain)):
            results.append(future.result())
            if (i + 1) % 50 == 0:
                logger.info(f"Verified {i + 1}/{len(domains)}...")
    
    with open(VERIFIED_SEEDS_JSON, 'w') as f:
        json.dump(results, f, indent=2)
    logger.info(f"Saved verified seeds to {VERIFIED_SEEDS_JSON}")
    return results

def discovery_stage():
    logger.info("### STAGE: Domain Discovery ###")
    discovery = get_layer3_discovery_service()
    dedup = DeduplicationFilter(URLS_TXT, VERIFIED_SEEDS_JSON)
    dedup.load_existing_domains()
    
    raw_candidates = list(discovery.run())
    parsed_candidates = []
    for c in raw_candidates:
        if '|' in c:
            parts = c.split('|', 3)
            parsed_candidates.append({
                "domain": parts[0],
                "confidence": float(parts[1]) if len(parts) > 1 else 0.0,
                "source": parts[2] if len(parts) > 2 else "unknown",
                "signals": parts[3] if len(parts) > 3 else ""
            })
        else:
            parsed_candidates.append({"domain": c, "confidence": 0.0, "source": "legacy"})

    novel_candidates = [c for c in parsed_candidates if dedup.is_novel(c["domain"])]
    
    # Simple verification of discovered domains
    permissions = PermissionService(user_agent="JobAggregatorBot/1.0")
    verified_discovered = []
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        def verify_cand(c):
            domain = c["domain"]
            if permissions.is_allowed(domain):
                res = check_site(domain)
                if res.get("valid_avature"):
                    res.update(c) # Merge discovery metadata
                    return res
            return None

        futures = [executor.submit(verify_cand, c) for c in novel_candidates]
        for f in concurrent.futures.as_completed(futures):
            res = f.result()
            if res:
                verified_discovered.append(res)

    with open(DISCOVERED_DOMAINS_JSON, 'w') as f:
        json.dump(verified_discovered, f, indent=2)
    logger.info(f"Saved {len(verified_discovered)} discovered domains to {DISCOVERED_DOMAINS_JSON}")
    return verified_discovered

def enrichment_stage():
    logger.info("### STAGE: Endpoint Enrichment ###")
    if not os.path.exists(DISCOVERED_DOMAINS_JSON):
        logger.error(f"Missing {DISCOVERED_DOMAINS_JSON}")
        return []

    with open(DISCOVERED_DOMAINS_JSON, 'r') as f:
        sites = json.load(f)

    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        enriched = list(executor.map(discover_endpoint, sites))

    with open(ENRICHED_DOMAINS_JSON, 'w') as f:
        json.dump(enriched, f, indent=2)
    logger.info(f"Saved enriched domains to {ENRICHED_DOMAINS_JSON}")
    return enriched

def combine_stage():
    logger.info("### STAGE: Combine All Sites ###")
    all_sites = []
    
    if os.path.exists(VERIFIED_SEEDS_JSON):
        with open(VERIFIED_SEEDS_JSON, 'r') as f:
            all_sites.extend(json.load(f))
    
    if os.path.exists(ENRICHED_DOMAINS_JSON):
        with open(ENRICHED_DOMAINS_JSON, 'r') as f:
            all_sites.extend(json.load(f))

    # Filter for sites that have a job_listing_endpoint and are valid Avature
    final_list = [s for s in all_sites if s.get("valid_avature") and s.get("job_listing_endpoint")]
    
    with open(ALL_SITES_TO_SCRAPE_JSON, 'w') as f:
        json.dump(final_list, f, indent=2)
    logger.info(f"Total sites ready to scrape: {len(final_list)}. Saved to {ALL_SITES_TO_SCRAPE_JSON}")
    return final_list

def scrape_stage(limit=0):
    logger.info("### STAGE: Scraping Jobs ###")
    if not os.path.exists(ALL_SITES_TO_SCRAPE_JSON):
        logger.error(f"Missing {ALL_SITES_TO_SCRAPE_JSON}")
        return

    with open(ALL_SITES_TO_SCRAPE_JSON, 'r') as f:
        sites = json.load(f)
        
    if limit > 0:
        sites = sites[:limit]

    all_jobs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
        results = list(executor.map(scrape_site, sites))
        for res in results:
            all_jobs.extend(res)

    # Deduplicate
    unique_jobs = {job['job_url']: job for job in all_jobs}.values()
    unique_jobs_list = list(unique_jobs)
    
    with open(JOBS_JSON, 'w') as f:
        json.dump(unique_jobs_list, f, indent=2)
    logger.info(f"Saved {len(unique_jobs_list)} jobs to {JOBS_JSON}")

def main():
    parser = argparse.ArgumentParser(description="Unified Job Scraper Pipeline")
    parser.add_argument("--all", action="store_true", help="Run the full pipeline")
    parser.add_argument("--verify-seeds", action="store_true", help="Run seed verification")
    parser.add_argument("--discovery", action="store_true", help="Run domain discovery")
    parser.add_argument("--enrich", action="store_true", help="Run endpoint enrichment")
    parser.add_argument("--combine", action="store_true", help="Combine seeds and discovery for final list")
    parser.add_argument("--scrape", action="store_true", help="Run scraping")
    parser.add_argument("--limit", type=int, default=0, help="Limit number of sites for testing")
    args = parser.parse_args()

    ensure_output_dir()

    if args.all or args.verify_seeds:
        verify_seeds_stage(args.limit)
    
    if args.all or args.discovery:
        discovery_stage()
        
    if args.all or args.enrich:
        enrichment_stage()
        
    if args.all or args.combine:
        combine_stage()
        
    if args.all or args.scrape:
        scrape_stage(args.limit)
        
    if not any(vars(args).values()):
        parser.print_help()

if __name__ == "__main__":
    main()
