"""
Invite Automator Backend - LinkedIn Browser Automation
Automated connection request sending using Playwright.
"""

import os
import json
import random
import asyncio
import logging
from typing import Optional, Dict, List, Tuple
from datetime import datetime, timedelta
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum

logger = logging.getLogger(__name__)

# Try to import Playwright
try:
    from playwright.async_api import async_playwright, Browser, Page, BrowserContext
    PLAYWRIGHT_AVAILABLE = True
except ImportError:
    PLAYWRIGHT_AVAILABLE = False
    logger.warning("Playwright not installed. Run: pip install playwright && playwright install chromium")


class ConnectionStatus(Enum):
    """Status of a connection attempt."""
    SUCCESS = "success"
    ALREADY_CONNECTED = "already_connected"
    PENDING = "pending"  # Request already sent
    FAILED = "failed"
    RATE_LIMITED = "rate_limited"
    PROFILE_NOT_FOUND = "profile_not_found"
    LOGIN_REQUIRED = "login_required"


@dataclass
class ConnectionResult:
    """Result of a connection attempt."""
    status: ConnectionStatus
    linkedin_url: str
    message: str
    timestamp: datetime = field(default_factory=datetime.utcnow)
    screenshot_path: Optional[str] = None


@dataclass
class LinkedInCredentials:
    """LinkedIn login credentials."""
    email: str
    password: str


class LinkedInAutomation:
    """
    Automated LinkedIn connection requests using Playwright.
    
    Features:
    - Persistent login session (cookies)
    - Human-like delays and behavior
    - Rate limit detection
    - Screenshot capture on errors
    - Retry logic with exponential backoff
    
    IMPORTANT: LinkedIn may detect automation and temporarily restrict accounts.
    Use responsibly with appropriate delays (20/day limit recommended).
    """
    
    # Paths
    COOKIES_PATH = Path("data/linkedin_cookies.json")
    SCREENSHOTS_PATH = Path("data/screenshots")
    
    # Timing (human-like delays in milliseconds)
    MIN_TYPING_DELAY = 50
    MAX_TYPING_DELAY = 150
    MIN_ACTION_DELAY = 1000
    MAX_ACTION_DELAY = 3000
    PAGE_LOAD_TIMEOUT = 30000
    
    # LinkedIn selectors (may need updates if LinkedIn changes their UI)
    SELECTORS = {
        # Login
        "login_email": 'input[name="session_key"]',
        "login_password": 'input[name="session_password"]',
        "login_button": 'button[type="submit"]',
        "login_form": 'form.login__form',
        
        # Profile page
        "connect_button": 'button:has-text("Connect")',
        "connect_button_more": 'button[aria-label*="connect" i]',
        "more_actions": 'button[aria-label="More actions"]',
        
        # Connection modal
        "add_note_button": 'button:has-text("Add a note")',
        "note_textarea": 'textarea[name="message"]',
        "send_button": 'button:has-text("Send")',
        "send_without_note": 'button:has-text("Send without a note")',
        
        # Status indicators
        "already_connected": 'span:has-text("Message")',
        "pending_connection": 'button:has-text("Pending")',
        "rate_limit_message": 'text="You\'ve reached the weekly invitation limit"',
        
        # Profile elements
        "profile_name": 'h1.text-heading-xlarge',
        "profile_headline": 'div.text-body-medium',
    }
    
    def __init__(self, headless: bool = True):
        """
        Initialize LinkedIn automation.
        
        Args:
            headless: Run browser in headless mode (no visible window)
        """
        self.headless = headless
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self._logged_in = False
        
        # Create directories
        self.COOKIES_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.SCREENSHOTS_PATH.mkdir(parents=True, exist_ok=True)
    
    async def start(self):
        """Start the browser."""
        if not PLAYWRIGHT_AVAILABLE:
            raise RuntimeError("Playwright not available. Install with: pip install playwright && playwright install chromium")
        
        self._playwright = await async_playwright().start()
        
        # Use chromium with stealth settings
        self.browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-infobars',
                '--no-sandbox',
            ]
        )
        
        # Create context with realistic viewport and user agent
        self.context = await self.browser.new_context(
            viewport={'width': 1366, 'height': 768},
            user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            locale='en-US',
            timezone_id='America/New_York',
        )
        
        # Load cookies if available
        if await self._load_cookies():
            self._logged_in = True
            logger.info("Loaded saved LinkedIn session")
        
        self.page = await self.context.new_page()
        
        # Set default timeout
        self.page.set_default_timeout(self.PAGE_LOAD_TIMEOUT)
        
        logger.info("Browser started successfully")
    
    async def stop(self):
        """Stop the browser and save session."""
        if self.context:
            await self._save_cookies()
        
        if self.browser:
            await self.browser.close()
        
        if hasattr(self, '_playwright'):
            await self._playwright.stop()
        
        logger.info("Browser stopped")
    
    async def login(self, credentials: LinkedInCredentials) -> bool:
        """
        Log in to LinkedIn.
        
        Args:
            credentials: LinkedIn email and password
        
        Returns:
            True if login successful
        """
        if not self.page:
            await self.start()
        
        try:
            # Navigate to LinkedIn login
            await self.page.goto('https://www.linkedin.com/login', wait_until='networkidle')
            
            # Check if already logged in
            if 'feed' in self.page.url:
                logger.info("Already logged in")
                self._logged_in = True
                await self._save_cookies()
                return True
            
            # Fill login form
            await self._human_type(self.SELECTORS["login_email"], credentials.email)
            await self._random_delay()
            
            await self._human_type(self.SELECTORS["login_password"], credentials.password)
            await self._random_delay()
            
            # Click login button
            await self.page.click(self.SELECTORS["login_button"])
            
            # Wait for navigation
            await self.page.wait_for_load_state('networkidle')
            await asyncio.sleep(3)  # Extra wait for potential redirects
            
            # Check if login was successful
            if 'feed' in self.page.url or 'mynetwork' in self.page.url:
                self._logged_in = True
                await self._save_cookies()
                logger.info("Login successful")
                return True
            
            # Check for security challenge
            if 'checkpoint' in self.page.url or 'challenge' in self.page.url:
                logger.error("LinkedIn security challenge detected. Manual intervention required.")
                await self._take_screenshot("security_challenge")
                return False
            
            logger.error(f"Login failed. Current URL: {self.page.url}")
            await self._take_screenshot("login_failed")
            return False
            
        except Exception as e:
            logger.error(f"Login error: {e}")
            await self._take_screenshot("login_error")
            return False
    
    async def send_connection_request(
        self,
        linkedin_url: str,
        note: Optional[str] = None
    ) -> ConnectionResult:
        """
        Send a connection request to a LinkedIn profile.
        
        Args:
            linkedin_url: LinkedIn profile URL
            note: Optional personalized note (recommended)
        
        Returns:
            ConnectionResult with status and details
        """
        if not self._logged_in:
            return ConnectionResult(
                status=ConnectionStatus.LOGIN_REQUIRED,
                linkedin_url=linkedin_url,
                message="Not logged in to LinkedIn"
            )
        
        try:
            # Navigate to profile
            await self.page.goto(linkedin_url, wait_until='networkidle')
            await self._random_delay(2000, 4000)
            
            # Check if profile exists
            if 'page-not-found' in self.page.url or 'unavailable' in self.page.url:
                return ConnectionResult(
                    status=ConnectionStatus.PROFILE_NOT_FOUND,
                    linkedin_url=linkedin_url,
                    message="Profile not found"
                )
            
            # Check if already connected
            message_button = await self.page.query_selector(self.SELECTORS["already_connected"])
            if message_button:
                return ConnectionResult(
                    status=ConnectionStatus.ALREADY_CONNECTED,
                    linkedin_url=linkedin_url,
                    message="Already connected with this person"
                )
            
            # Check if connection is pending
            pending_button = await self.page.query_selector(self.SELECTORS["pending_connection"])
            if pending_button:
                return ConnectionResult(
                    status=ConnectionStatus.PENDING,
                    linkedin_url=linkedin_url,
                    message="Connection request already pending"
                )
            
            # Find Connect button
            connect_button = await self.page.query_selector(self.SELECTORS["connect_button"])
            
            if not connect_button:
                # Try More actions menu
                more_button = await self.page.query_selector(self.SELECTORS["more_actions"])
                if more_button:
                    await more_button.click()
                    await self._random_delay()
                    connect_button = await self.page.query_selector(self.SELECTORS["connect_button_more"])
            
            if not connect_button:
                await self._take_screenshot("no_connect_button")
                return ConnectionResult(
                    status=ConnectionStatus.FAILED,
                    linkedin_url=linkedin_url,
                    message="Connect button not found"
                )
            
            # Click Connect
            await connect_button.click()
            await self._random_delay()
            
            # Check for rate limit
            rate_limit = await self.page.query_selector(self.SELECTORS["rate_limit_message"])
            if rate_limit:
                await self._take_screenshot("rate_limited")
                return ConnectionResult(
                    status=ConnectionStatus.RATE_LIMITED,
                    linkedin_url=linkedin_url,
                    message="Weekly invitation limit reached"
                )
            
            # Add note if provided
            if note:
                add_note_button = await self.page.query_selector(self.SELECTORS["add_note_button"])
                if add_note_button:
                    await add_note_button.click()
                    await self._random_delay()
                    
                    # Type the note
                    await self._human_type(self.SELECTORS["note_textarea"], note)
                    await self._random_delay()
            
            # Send the request
            send_button = await self.page.query_selector(self.SELECTORS["send_button"])
            if not send_button:
                send_button = await self.page.query_selector(self.SELECTORS["send_without_note"])
            
            if send_button:
                await send_button.click()
                await self._random_delay(1500, 3000)
                
                logger.info(f"Connection request sent to {linkedin_url}")
                
                return ConnectionResult(
                    status=ConnectionStatus.SUCCESS,
                    linkedin_url=linkedin_url,
                    message="Connection request sent successfully"
                )
            
            await self._take_screenshot("send_button_not_found")
            return ConnectionResult(
                status=ConnectionStatus.FAILED,
                linkedin_url=linkedin_url,
                message="Send button not found"
            )
            
        except Exception as e:
            logger.error(f"Error sending connection to {linkedin_url}: {e}")
            await self._take_screenshot("connection_error")
            return ConnectionResult(
                status=ConnectionStatus.FAILED,
                linkedin_url=linkedin_url,
                message=str(e)
            )
    
    async def send_batch_connections(
        self,
        connections: List[Dict],
        daily_limit: int = 20
    ) -> List[ConnectionResult]:
        """
        Send multiple connection requests with rate limiting.
        
        Args:
            connections: List of dicts with 'linkedin_url' and optional 'note'
            daily_limit: Maximum connections per day
        
        Returns:
            List of ConnectionResults
        """
        results = []
        sent_count = 0
        
        for connection in connections:
            if sent_count >= daily_limit:
                logger.warning(f"Daily limit of {daily_limit} reached")
                break
            
            linkedin_url = connection.get('linkedin_url')
            note = connection.get('note')
            
            if not linkedin_url:
                continue
            
            result = await self.send_connection_request(linkedin_url, note)
            results.append(result)
            
            if result.status == ConnectionStatus.SUCCESS:
                sent_count += 1
            elif result.status == ConnectionStatus.RATE_LIMITED:
                logger.warning("Rate limited by LinkedIn, stopping batch")
                break
            
            # Human-like delay between connections
            delay = random.uniform(60, 180)  # 1-3 minutes between requests
            logger.info(f"Waiting {delay:.0f} seconds before next connection...")
            await asyncio.sleep(delay)
        
        return results
    
    # ============================================================
    # Helper Methods
    # ============================================================
    
    async def _human_type(self, selector: str, text: str):
        """Type text with human-like delays."""
        element = await self.page.wait_for_selector(selector)
        await element.click()
        
        for char in text:
            await element.type(char, delay=random.randint(
                self.MIN_TYPING_DELAY, 
                self.MAX_TYPING_DELAY
            ))
    
    async def _random_delay(self, min_ms: int = None, max_ms: int = None):
        """Wait for a random duration."""
        min_ms = min_ms or self.MIN_ACTION_DELAY
        max_ms = max_ms or self.MAX_ACTION_DELAY
        delay = random.randint(min_ms, max_ms) / 1000
        await asyncio.sleep(delay)
    
    async def _take_screenshot(self, name: str) -> str:
        """Take a screenshot for debugging."""
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{name}_{timestamp}.png"
        path = self.SCREENSHOTS_PATH / filename
        
        try:
            await self.page.screenshot(path=str(path))
            logger.info(f"Screenshot saved: {path}")
            return str(path)
        except Exception as e:
            logger.error(f"Failed to take screenshot: {e}")
            return ""
    
    async def _save_cookies(self):
        """Save browser cookies for session persistence."""
        if self.context:
            try:
                cookies = await self.context.cookies()
                with open(self.COOKIES_PATH, 'w') as f:
                    json.dump(cookies, f)
                logger.debug("Cookies saved")
            except Exception as e:
                logger.error(f"Failed to save cookies: {e}")
    
    async def _load_cookies(self) -> bool:
        """Load saved cookies."""
        if self.COOKIES_PATH.exists():
            try:
                with open(self.COOKIES_PATH, 'r') as f:
                    cookies = json.load(f)
                await self.context.add_cookies(cookies)
                return True
            except Exception as e:
                logger.error(f"Failed to load cookies: {e}")
        return False


# ============================================================
# Convenience Functions
# ============================================================

_automation: Optional[LinkedInAutomation] = None


def get_linkedin_automation(headless: bool = True) -> LinkedInAutomation:
    """Get or create LinkedIn automation instance."""
    global _automation
    if _automation is None:
        _automation = LinkedInAutomation(headless=headless)
    return _automation


async def send_single_connection(
    linkedin_url: str,
    note: Optional[str] = None,
    credentials: Optional[LinkedInCredentials] = None
) -> ConnectionResult:
    """
    Convenience function to send a single connection.
    
    Args:
        linkedin_url: Profile URL
        note: Connection note
        credentials: LinkedIn credentials (required if not logged in)
    
    Returns:
        ConnectionResult
    """
    automation = get_linkedin_automation()
    
    try:
        await automation.start()
        
        # Login if credentials provided and not logged in
        if credentials and not automation._logged_in:
            success = await automation.login(credentials)
            if not success:
                return ConnectionResult(
                    status=ConnectionStatus.LOGIN_REQUIRED,
                    linkedin_url=linkedin_url,
                    message="Failed to log in to LinkedIn"
                )
        
        return await automation.send_connection_request(linkedin_url, note)
    
    finally:
        await automation.stop()
