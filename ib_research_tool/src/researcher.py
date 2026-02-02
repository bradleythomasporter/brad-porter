"""
Research module for fetching investment banking people moves.
Scrapes and parses news sources for banker career transitions.
"""

import json
import re
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass, asdict

import requests
import feedparser
from bs4 import BeautifulSoup
from dateutil import parser as date_parser

from .database import add_pending_approval


@dataclass
class BankerMove:
    """Represents a detected banker career move."""
    banker_name: str
    to_firm: str
    to_title: str
    from_firm: Optional[str] = None
    from_title: Optional[str] = None
    from_group: Optional[str] = None
    to_group: Optional[str] = None
    move_date: Optional[str] = None
    source_url: Optional[str] = None
    source_name: Optional[str] = None
    headline: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


# Common IB titles for detection
IB_TITLES = [
    "Managing Director", "MD",
    "Executive Director", "ED",
    "Director",
    "Vice President", "VP",
    "Associate",
    "Analyst",
    "Partner",
    "Senior Managing Director",
    "Chairman",
    "Head of",
    "Co-Head",
    "Chief Executive",
    "CEO",
    "CFO",
    "COO",
    "President",
    "Global Head",
    "Regional Head",
]

# Common IB groups/divisions
IB_GROUPS = [
    "M&A", "Mergers and Acquisitions", "Mergers & Acquisitions",
    "TMT", "Technology, Media and Telecommunications",
    "Healthcare", "Life Sciences",
    "FIG", "Financial Institutions Group",
    "Industrials",
    "Consumer", "Consumer & Retail", "Retail",
    "Energy", "Power & Utilities", "Oil & Gas",
    "Real Estate",
    "Restructuring", "RX",
    "Leveraged Finance", "LevFin",
    "Debt Capital Markets", "DCM",
    "Equity Capital Markets", "ECM",
    "Private Equity", "PE Coverage",
    "Financial Sponsors",
    "Natural Resources",
    "Infrastructure",
]

# Major investment banks for detection
MAJOR_BANKS = [
    # Bulge Bracket
    "Goldman Sachs", "Morgan Stanley", "JPMorgan", "JP Morgan", "J.P. Morgan",
    "Bank of America", "BofA", "Citigroup", "Citi", "Barclays", "Deutsche Bank",
    "UBS", "Credit Suisse", "HSBC",
    # Elite Boutiques
    "Evercore", "Lazard", "Centerview", "Moelis", "PJT Partners", "Perella Weinberg",
    "Qatalyst", "Guggenheim", "Greenhill", "Rothschild",
    # Middle Market
    "Jefferies", "Piper Sandler", "William Blair", "Baird", "Raymond James",
    "Houlihan Lokey", "Lincoln International", "Harris Williams",
    # Others
    "Blackstone", "KKR", "Carlyle", "Apollo", "TPG", "Warburg Pincus",
    "Bain Capital", "Advent International", "Hellman & Friedman",
    "Silver Lake", "Vista Equity", "Thoma Bravo",
]


class IBResearcher:
    """Research engine for finding investment banking people moves."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (compatible; IBResearchTool/1.0)"
        })

    def fetch_rss_feeds(self) -> list[BankerMove]:
        """Fetch and parse RSS feeds for IB news."""
        moves = []

        # List of RSS feeds to check (financial news sources)
        feeds = [
            ("https://www.reuters.com/business/finance/rss", "Reuters Finance"),
            ("https://feeds.bloomberg.com/markets/news.rss", "Bloomberg Markets"),
            ("https://www.ft.com/companies/financials?format=rss", "Financial Times"),
        ]

        for feed_url, source_name in feeds:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:20]:  # Check recent entries
                    title = entry.get("title", "")
                    summary = entry.get("summary", "")
                    link = entry.get("link", "")

                    # Check if this might be about IB personnel moves
                    if self._is_personnel_news(title, summary):
                        detected_moves = self._parse_personnel_move(
                            title, summary, link, source_name
                        )
                        moves.extend(detected_moves)
            except Exception as e:
                print(f"Error fetching {source_name}: {e}")
                continue

        return moves

    def search_web_news(self, days_back: int = 7) -> list[BankerMove]:
        """Search web for recent IB personnel news."""
        moves = []

        # Search queries for finding banker moves
        search_queries = [
            "investment banking hire",
            "investment banker joins",
            "banker moves to",
            "managing director joins",
            "appointed head of investment banking",
            "named managing director",
        ]

        for query in search_queries:
            try:
                # Note: In production, you'd use a proper news API
                # This is a placeholder for the search logic
                results = self._search_news_api(query, days_back)
                for result in results:
                    detected_moves = self._parse_personnel_move(
                        result.get("title", ""),
                        result.get("snippet", ""),
                        result.get("url", ""),
                        result.get("source", "Web Search")
                    )
                    moves.extend(detected_moves)
            except Exception as e:
                print(f"Error searching for '{query}': {e}")
                continue

        return moves

    def _search_news_api(self, query: str, days_back: int) -> list[dict]:
        """
        Placeholder for news API search.
        In production, integrate with:
        - Google News API
        - NewsAPI.org
        - Bing News Search API
        - Financial news APIs (Bloomberg, Reuters, etc.)
        """
        # This returns empty for now - implement with actual API
        return []

    def _is_personnel_news(self, title: str, content: str) -> bool:
        """Check if content is about personnel/hiring news."""
        text = f"{title} {content}".lower()

        # Keywords indicating personnel moves
        personnel_keywords = [
            "joins", "hired", "appoints", "appointed", "names", "named",
            "moves to", "departs", "leaves", "promoted", "promotion",
            "new head", "new role", "takes over", "steps down",
            "recruit", "recruited", "poach", "poached",
        ]

        # Must have at least one personnel keyword
        has_personnel_keyword = any(kw in text for kw in personnel_keywords)

        # Should mention a bank or IB-related term
        has_bank = any(bank.lower() in text for bank in MAJOR_BANKS)
        has_ib_term = any(term.lower() in text for term in [
            "investment bank", "banker", "m&a", "dealmaker",
            "wall street", "advisory", "capital markets"
        ])

        return has_personnel_keyword and (has_bank or has_ib_term)

    def _parse_personnel_move(
        self, title: str, content: str, url: str, source_name: str
    ) -> list[BankerMove]:
        """Parse text to extract banker move information."""
        moves = []
        text = f"{title} {content}"

        # Try to extract structured information
        # Pattern: "[Name], [former title] at [firm], joins [firm] as [title]"
        patterns = [
            # "John Smith joins Goldman Sachs as Managing Director"
            r"([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:joins|hired by|appointed at|moves to)\s+([A-Z][A-Za-z\s&.]+?)\s+as\s+([A-Za-z\s]+?)(?:\.|,|$)",

            # "Goldman Sachs hires John Smith as MD"
            r"([A-Z][A-Za-z\s&.]+?)\s+(?:hires|appoints|names|recruits)\s+([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:as\s+)?([A-Za-z\s]+?)(?:\.|,|$)",

            # "John Smith, MD at Morgan Stanley, joins Goldman"
            r"([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)?),?\s+(?:formerly|former|ex-)?\s*([A-Za-z\s]+?)\s+(?:at|from)\s+([A-Z][A-Za-z\s&.]+?),?\s+(?:joins|moves to|hired by)\s+([A-Z][A-Za-z\s&.]+)",
        ]

        for pattern in patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                groups = match.groups()
                move = self._create_move_from_match(groups, url, source_name, title)
                if move:
                    moves.append(move)

        # If no structured match, try to extract basic info
        if not moves:
            move = self._extract_basic_move_info(text, url, source_name, title)
            if move:
                moves.append(move)

        return moves

    def _create_move_from_match(
        self, groups: tuple, url: str, source_name: str, headline: str
    ) -> Optional[BankerMove]:
        """Create a BankerMove from regex match groups."""
        if len(groups) < 3:
            return None

        # Different patterns have different group orders
        # This is a simplified version - production would be more sophisticated
        banker_name = groups[0].strip() if groups[0] else None
        to_firm = None
        to_title = None

        # Try to identify which group is which
        for g in groups[1:]:
            if not g:
                continue
            g = g.strip()

            # Check if it's a firm name
            if any(bank.lower() in g.lower() for bank in MAJOR_BANKS):
                to_firm = g
            # Check if it's a title
            elif any(title.lower() in g.lower() for title in IB_TITLES):
                to_title = g

        if not banker_name or not to_firm:
            return None

        return BankerMove(
            banker_name=banker_name,
            to_firm=to_firm,
            to_title=to_title or "Unknown",
            source_url=url,
            source_name=source_name,
            headline=headline,
        )

    def _extract_basic_move_info(
        self, text: str, url: str, source_name: str, headline: str
    ) -> Optional[BankerMove]:
        """Extract basic move information when patterns don't match."""
        # Find potential names (capitalized word pairs)
        name_pattern = r"\b([A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b"
        names = re.findall(name_pattern, text)

        # Find mentioned banks
        mentioned_banks = []
        for bank in MAJOR_BANKS:
            if bank.lower() in text.lower():
                mentioned_banks.append(bank)

        # Find mentioned titles
        mentioned_titles = []
        for title in IB_TITLES:
            if title.lower() in text.lower():
                mentioned_titles.append(title)

        if not names or not mentioned_banks:
            return None

        # Use first detected name and bank (simplified)
        return BankerMove(
            banker_name=names[0],
            to_firm=mentioned_banks[0],
            to_title=mentioned_titles[0] if mentioned_titles else "Unknown",
            source_url=url,
            source_name=source_name,
            headline=headline,
        )

    def add_manual_move(
        self,
        banker_name: str,
        to_firm: str,
        to_title: str,
        from_firm: Optional[str] = None,
        from_title: Optional[str] = None,
        from_group: Optional[str] = None,
        to_group: Optional[str] = None,
        move_date: Optional[str] = None,
        source_url: Optional[str] = None,
        notes: Optional[str] = None
    ) -> BankerMove:
        """Manually add a banker move for approval."""
        return BankerMove(
            banker_name=banker_name,
            to_firm=to_firm,
            to_title=to_title,
            from_firm=from_firm,
            from_title=from_title,
            from_group=from_group,
            to_group=to_group,
            move_date=move_date,
            source_url=source_url,
            source_name="Manual Entry",
            headline=notes,
        )


def run_research() -> list[BankerMove]:
    """Run the full research pipeline and return detected moves."""
    researcher = IBResearcher()
    all_moves = []

    print("Fetching RSS feeds...")
    rss_moves = researcher.fetch_rss_feeds()
    all_moves.extend(rss_moves)
    print(f"  Found {len(rss_moves)} potential moves from RSS")

    print("Searching web news...")
    web_moves = researcher.search_web_news()
    all_moves.extend(web_moves)
    print(f"  Found {len(web_moves)} potential moves from web search")

    # Deduplicate by banker name + to_firm
    seen = set()
    unique_moves = []
    for move in all_moves:
        key = (move.banker_name.lower(), move.to_firm.lower())
        if key not in seen:
            seen.add(key)
            unique_moves.append(move)

    return unique_moves


def submit_moves_for_approval(moves: list[BankerMove]) -> list[int]:
    """Submit detected moves to pending approvals."""
    approval_ids = []
    for move in moves:
        approval_id = add_pending_approval(
            banker_name=move.banker_name,
            to_firm=move.to_firm,
            to_title=move.to_title,
            from_firm=move.from_firm,
            from_title=move.from_title,
            from_group=move.from_group,
            to_group=move.to_group,
            move_date=move.move_date,
            source_url=move.source_url,
            source_name=move.source_name,
            headline=move.headline,
            raw_data=json.dumps(move.to_dict())
        )
        approval_ids.append(approval_id)
    return approval_ids


if __name__ == "__main__":
    moves = run_research()
    print(f"\nTotal unique moves found: {len(moves)}")
    for move in moves:
        print(f"  - {move.banker_name} -> {move.to_firm} as {move.to_title}")
