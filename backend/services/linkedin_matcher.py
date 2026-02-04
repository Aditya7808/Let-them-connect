"""
Invite Automator Backend - LinkedIn Profile Matcher
Finds LinkedIn profile URLs from contact name, title, and company.
"""

import re
import logging
import asyncio
from typing import Optional, List, Dict, Tuple
from dataclasses import dataclass
from urllib.parse import quote_plus
import httpx
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


@dataclass
class ProfileMatch:
    """Result of a LinkedIn profile search."""
    linkedin_url: str
    confidence: float  # 0-1
    name_match: bool
    title_match: bool
    company_match: bool
    profile_name: str
    profile_headline: str


class LinkedInProfileMatcher:
    """
    Finds LinkedIn profiles using Google search.
    
    Strategy:
    1. Search Google for "site:linkedin.com/in/ {name} {title} {company}"
    2. Parse search results for LinkedIn URLs
    3. Score matches based on name/title/company similarity
    4. Return best match with confidence score
    
    Note: For high-volume use, consider using:
    - LinkedIn Sales Navigator API (paid)
    - ProxyCurl API (paid, more reliable)
    - Custom scraping with rotating proxies
    """
    
    # Google search settings
    GOOGLE_SEARCH_URL = "https://www.google.com/search"
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    ]
    
    # Rate limiting
    MIN_DELAY_SECONDS = 2.0
    MAX_DELAY_SECONDS = 5.0
    
    def __init__(self):
        self._request_count = 0
        self._last_request_time = 0
    
    async def find_profile(
        self,
        name: str,
        title: Optional[str] = None,
        company: Optional[str] = None,
        location: Optional[str] = None
    ) -> Optional[ProfileMatch]:
        """
        Find a LinkedIn profile URL for a contact.
        
        Args:
            name: Full name of the contact
            title: Job title (optional but improves accuracy)
            company: Company name (optional but improves accuracy)
            location: Location (optional)
        
        Returns:
            ProfileMatch with URL and confidence, or None if not found
        """
        # Build search query
        query_parts = [f'site:linkedin.com/in/', f'"{name}"']
        
        if title:
            # Clean title for search
            clean_title = self._clean_title(title)
            if clean_title:
                query_parts.append(clean_title)
        
        if company:
            query_parts.append(f'"{company}"')
        
        if location:
            query_parts.append(location)
        
        query = " ".join(query_parts)
        
        try:
            # Rate limit
            await self._rate_limit()
            
            # Search Google
            results = await self._google_search(query)
            
            if not results:
                # Try simpler query
                simple_query = f'site:linkedin.com/in/ "{name}"'
                await self._rate_limit()
                results = await self._google_search(simple_query)
            
            if not results:
                logger.info(f"No LinkedIn profile found for: {name}")
                return None
            
            # Score and rank results
            best_match = self._find_best_match(results, name, title, company)
            
            if best_match:
                logger.info(f"Found profile for {name}: {best_match.linkedin_url} (confidence: {best_match.confidence:.2f})")
            
            return best_match
            
        except Exception as e:
            logger.error(f"Error searching for {name}: {e}")
            return None
    
    async def find_profiles_batch(
        self,
        contacts: List[Dict[str, str]],
        max_concurrent: int = 3
    ) -> List[Tuple[Dict, Optional[ProfileMatch]]]:
        """
        Find LinkedIn profiles for multiple contacts.
        
        Args:
            contacts: List of dicts with 'name', 'title', 'company' keys
            max_concurrent: Maximum concurrent searches
        
        Returns:
            List of (contact, ProfileMatch) tuples
        """
        results = []
        
        # Process in batches to respect rate limits
        for i, contact in enumerate(contacts):
            if i > 0 and i % max_concurrent == 0:
                await asyncio.sleep(self.MIN_DELAY_SECONDS * max_concurrent)
            
            match = await self.find_profile(
                name=contact.get('name', ''),
                title=contact.get('title'),
                company=contact.get('company'),
                location=contact.get('location')
            )
            
            results.append((contact, match))
            
            # Progress logging
            if (i + 1) % 10 == 0:
                logger.info(f"Processed {i + 1}/{len(contacts)} contacts")
        
        return results
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _google_search(self, query: str) -> List[Dict]:
        """
        Perform a Google search and extract LinkedIn URLs.
        
        Returns list of dicts with 'url', 'title', 'snippet'
        """
        import random
        
        headers = {
            "User-Agent": random.choice(self.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
        
        params = {
            "q": query,
            "num": 10,
            "hl": "en",
        }
        
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(
                self.GOOGLE_SEARCH_URL,
                params=params,
                headers=headers
            )
            
            if response.status_code == 429:
                logger.warning("Google rate limit hit, waiting...")
                await asyncio.sleep(60)
                raise Exception("Rate limited")
            
            response.raise_for_status()
            
            return self._parse_google_results(response.text)
    
    def _parse_google_results(self, html: str) -> List[Dict]:
        """Parse Google search results HTML."""
        results = []
        soup = BeautifulSoup(html, 'lxml')
        
        # Find search result divs
        for g in soup.find_all('div', class_='g'):
            try:
                # Find the link
                link = g.find('a', href=True)
                if not link:
                    continue
                
                url = link.get('href', '')
                
                # Only keep LinkedIn profile URLs
                if 'linkedin.com/in/' not in url:
                    continue
                
                # Clean URL
                url = self._clean_linkedin_url(url)
                if not url:
                    continue
                
                # Get title and snippet
                title_elem = g.find('h3')
                title = title_elem.get_text() if title_elem else ''
                
                snippet_elem = g.find('div', class_='VwiC3b')
                snippet = snippet_elem.get_text() if snippet_elem else ''
                
                results.append({
                    'url': url,
                    'title': title,
                    'snippet': snippet
                })
                
            except Exception as e:
                logger.debug(f"Error parsing result: {e}")
                continue
        
        # Alternative parsing for different Google layouts
        if not results:
            for link in soup.find_all('a', href=True):
                href = link.get('href', '')
                if 'linkedin.com/in/' in href:
                    url = self._clean_linkedin_url(href)
                    if url:
                        results.append({
                            'url': url,
                            'title': link.get_text()[:100],
                            'snippet': ''
                        })
        
        return results[:5]  # Return top 5 results
    
    def _clean_linkedin_url(self, url: str) -> Optional[str]:
        """Extract clean LinkedIn profile URL."""
        # Handle Google redirect URLs
        if '/url?' in url:
            match = re.search(r'url=([^&]+)', url)
            if match:
                from urllib.parse import unquote
                url = unquote(match.group(1))
        
        # Extract LinkedIn profile URL
        match = re.search(r'(https?://[a-z]+\.linkedin\.com/in/[a-zA-Z0-9\-_%]+)', url)
        if match:
            url = match.group(1)
            # Remove trailing characters
            url = url.split('?')[0].rstrip('/')
            return url
        
        return None
    
    def _find_best_match(
        self,
        results: List[Dict],
        name: str,
        title: Optional[str],
        company: Optional[str]
    ) -> Optional[ProfileMatch]:
        """Find the best matching profile from search results."""
        
        if not results:
            return None
        
        best_match = None
        best_score = 0.0
        
        name_parts = name.lower().split()
        
        for result in results:
            url = result['url']
            result_title = result.get('title', '').lower()
            result_snippet = result.get('snippet', '').lower()
            combined_text = f"{result_title} {result_snippet}"
            
            # Score components
            name_match = all(part in combined_text for part in name_parts)
            
            title_match = False
            if title:
                title_words = self._clean_title(title).lower().split()
                if title_words:
                    title_match = any(word in combined_text for word in title_words if len(word) > 3)
            
            company_match = False
            if company:
                company_clean = company.lower().replace(',', '').replace('.', '')
                company_match = company_clean in combined_text
            
            # Calculate confidence score
            score = 0.0
            if name_match:
                score += 0.5
            if title_match:
                score += 0.25
            if company_match:
                score += 0.25
            
            # Boost if URL contains name parts
            url_lower = url.lower()
            if any(part in url_lower for part in name_parts if len(part) > 2):
                score += 0.1
            
            if score > best_score:
                best_score = score
                best_match = ProfileMatch(
                    linkedin_url=url,
                    confidence=min(score, 1.0),
                    name_match=name_match,
                    title_match=title_match,
                    company_match=company_match,
                    profile_name=result_title.split(' - ')[0] if ' - ' in result_title else result_title[:50],
                    profile_headline=result_snippet[:100] if result_snippet else ''
                )
        
        # Only return if confidence is reasonable
        if best_match and best_match.confidence >= 0.3:
            return best_match
        
        return None
    
    def _clean_title(self, title: str) -> str:
        """Clean job title for search."""
        # Remove common prefixes/suffixes
        title = title.lower()
        remove_words = ['senior', 'junior', 'lead', 'principal', 'staff', 'associate', 'assistant']
        
        words = title.split()
        cleaned = [w for w in words if w not in remove_words and len(w) > 2]
        
        return ' '.join(cleaned[:3])  # Keep first 3 meaningful words
    
    async def _rate_limit(self):
        """Implement rate limiting between requests."""
        import random
        import time
        
        current_time = time.time()
        elapsed = current_time - self._last_request_time
        
        if elapsed < self.MIN_DELAY_SECONDS:
            delay = random.uniform(self.MIN_DELAY_SECONDS, self.MAX_DELAY_SECONDS)
            await asyncio.sleep(delay - elapsed)
        
        self._last_request_time = time.time()
        self._request_count += 1


# Alternative: DuckDuckGo search (less rate limiting)
class DuckDuckGoProfileMatcher(LinkedInProfileMatcher):
    """
    Alternative matcher using DuckDuckGo.
    Less restrictive rate limiting than Google.
    """
    
    SEARCH_URL = "https://html.duckduckgo.com/html/"
    
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def _google_search(self, query: str) -> List[Dict]:
        """Override to use DuckDuckGo."""
        import random
        
        headers = {
            "User-Agent": random.choice(self.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "en-US,en;q=0.5",
        }
        
        data = {
            "q": query,
            "b": "",
        }
        
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.post(
                self.SEARCH_URL,
                data=data,
                headers=headers
            )
            
            response.raise_for_status()
            
            return self._parse_ddg_results(response.text)
    
    def _parse_ddg_results(self, html: str) -> List[Dict]:
        """Parse DuckDuckGo results."""
        results = []
        soup = BeautifulSoup(html, 'lxml')
        
        for result in soup.find_all('div', class_='result'):
            try:
                link = result.find('a', class_='result__a')
                if not link:
                    continue
                
                url = link.get('href', '')
                
                if 'linkedin.com/in/' not in url:
                    continue
                
                url = self._clean_linkedin_url(url)
                if not url:
                    continue
                
                title = link.get_text()
                
                snippet_elem = result.find('a', class_='result__snippet')
                snippet = snippet_elem.get_text() if snippet_elem else ''
                
                results.append({
                    'url': url,
                    'title': title,
                    'snippet': snippet
                })
                
            except Exception as e:
                logger.debug(f"Error parsing DDG result: {e}")
                continue
        
        return results[:5]


# Singleton instance
_matcher: Optional[LinkedInProfileMatcher] = None


def get_profile_matcher(use_duckduckgo: bool = True) -> LinkedInProfileMatcher:
    """Get the profile matcher singleton."""
    global _matcher
    if _matcher is None:
        # Use DuckDuckGo by default (more reliable)
        _matcher = DuckDuckGoProfileMatcher() if use_duckduckgo else LinkedInProfileMatcher()
    return _matcher
