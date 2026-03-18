"""
Filter and consolidate levels per ticker into a single entry.
Extracts all "levels:" patterns from ticker messages and combines them.
"""

import json
import re
import sys
import io
from pathlib import Path

# Set UTF-8 encoding for stdout on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')


def extract_levels_from_text(text: str, ticker: str) -> list[str]:
    """
    Extract all level values from "levels:" patterns in the text that belong to the ticker.
    
    Args:
        text: The text content to search
        ticker: The ticker symbol to filter levels for
        
    Returns:
        List of level strings found
    """
    levels = []
    
    # Pattern to match ticker followed by "levels:" followed by level values
    # Matches patterns like "AIRE levels: .63 then .65 then .6740"
    # or "levels: 9.00 support then 9.50" when preceded by the ticker
    # Also handles cases where ticker might be on previous line
    pattern = rf'(?:^{ticker}\s+levels:|{ticker}\s+levels:)\s*([^\n]+)'
    
    matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
    
    for match in matches:
        levels_text = match.group(1).strip()
        # Extract individual level values
        # Split by "then" and extract numbers/decimal values
        level_parts = re.split(r'\s+then\s+', levels_text, flags=re.IGNORECASE)
        
        for part in level_parts:
            part = part.strip()
            # Remove trailing text like "big R", "support", etc.
            # Extract the numeric value (can be decimal)
            level_match = re.search(r'([\d.]+)', part)
            if level_match:
                level = level_match.group(1)
                # Clean up trailing periods or other artifacts
                level = level.rstrip('.')
                # Clean up the level (remove trailing non-numeric characters from the number itself)
                # But keep the full format like ".63" or "9.00"
                if level:
                    levels.append(level)
    
    return levels


def extract_hold_price(text: str, ticker: str) -> str:
    """
    Extract hold price from patterns like "TICKER to hold X" or "hold X".
    
    Args:
        text: The text content to search
        ticker: The ticker symbol to filter for
        
    Returns:
        Hold price string if found, empty string otherwise
    """
    # Pattern 1: "{TICKER} to hold {PRICE}"
    pattern1 = rf'{ticker}\s+to\s+hold\s+([\d.]+)'
    match1 = re.search(pattern1, text, re.IGNORECASE)
    if match1:
        return match1.group(1).rstrip('.')
    
    # Pattern 2: "to hold {PRICE}" when it appears in context of the ticker
    # Look for lines that contain the ticker and "to hold"
    lines = text.split('\n')
    for line in lines:
        if ticker.upper() in line.upper() and 'to hold' in line.lower():
            pattern2 = r'to\s+hold\s+([\d.]+)'
            match2 = re.search(pattern2, line, re.IGNORECASE)
            if match2:
                return match2.group(1).rstrip('.')
    
    # Pattern 3: "hold {PRICE}" when it's a standalone instruction (not in levels line)
    # This is trickier - we want to avoid "hold 10.00 then..." in levels
    # Look for "hold X" that's not followed by "then" and is in context of ticker
    pattern3 = rf'(?:{ticker}.*?)?hold\s+([\d.]+)(?:\s+or\s+dump|\s+for\s+|\s+big\s+R|,|$|\n)'
    match3 = re.search(pattern3, text, re.IGNORECASE)
    if match3:
        # Make sure it's not part of a "levels:" line
        match_start = match3.start()
        # Check if "levels:" appears before this match in the same context
        before_match = text[:match_start]
        if 'levels:' not in before_match[-100:]:  # Check last 100 chars before match
            return match3.group(1).rstrip('.')
    
    return ""


def consolidate_levels(levels: list[str]) -> str:
    """
    Consolidate a list of levels into a single string format.
    Removes duplicates and sorts numerically.
    
    Args:
        levels: List of level strings
        
    Returns:
        Consolidated levels string in format "level1 then level2 then level3..."
    """
    if not levels:
        return ""
    
    # Remove duplicates while preserving order (first occurrence)
    seen = set()
    unique_levels = []
    for level in levels:
        if level not in seen:
            seen.add(level)
            unique_levels.append(level)
    
    # Sort numerically (convert to float for comparison)
    try:
        unique_levels.sort(key=lambda x: float(x))
    except ValueError:
        # If conversion fails, sort as strings
        unique_levels.sort()
    
    # Format as "level1 then level2 then level3..."
    return " then ".join(unique_levels)


def filter_ticker_levels(json_file: str) -> dict[str, dict]:
    """
    Filter levels and hold prices from ticker messages JSON file.
    
    Args:
        json_file: Path to the ticker messages JSON file
        
    Returns:
        Dictionary mapping ticker to dict with 'ticker', 'levels', and 'holdPrice' keys
    """
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            ticker_data = json.load(f)
    except FileNotFoundError:
        print(f"Error: File '{json_file}' not found.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in file '{json_file}': {e}")
        sys.exit(1)
    
    result = {}
    
    for ticker, content in sorted(ticker_data.items()):
        # Extract all levels from the content that belong to this ticker
        levels = extract_levels_from_text(content, ticker)
        
        # Extract hold price
        hold_price = extract_hold_price(content, ticker)
        
        if levels:
            # Consolidate levels
            consolidated_levels = consolidate_levels(levels)
            
            # If no explicit hold price found, use the first level
            if not hold_price:
                # Extract first level from consolidated levels string
                first_level = consolidated_levels.split(' then ')[0] if consolidated_levels else ""
                hold_price = first_level
            
            result[ticker] = {
                "ticker": ticker,
                "levels": consolidated_levels,
                "holdPrice": hold_price
            }
        else:
            # Include tickers with no levels found
            result[ticker] = {
                "ticker": ticker,
                "levels": "",
                "holdPrice": hold_price
            }
    
    return result


def main():
    """Main entry point."""
    # Default to ticker_messages.json, or allow command line argument
    if len(sys.argv) > 1:
        json_file = sys.argv[1]
    else:
        json_file = 'ticker_messages.json'
        if not Path(json_file).exists():
            print(f"Error: File '{json_file}' not found.")
            print("Usage: python filter_levels.py <path_to_json_file>")
            sys.exit(1)
    
    print(f"Filtering levels from: {json_file}")
    
    # Filter levels
    ticker_levels = filter_ticker_levels(json_file)
    
    if not ticker_levels:
        print("No tickers found.")
        return
    
    # Output results
    print(f"\nFound {len(ticker_levels)} tickers:\n")
    for ticker_info in ticker_levels.values():
        print(f"ticker: {ticker_info['ticker']}")
        if ticker_info['levels']:
            print(f"levels: {ticker_info['levels']}")
        else:
            print("levels: (no levels found)")
        if ticker_info['holdPrice']:
            print(f"holdPrice: {ticker_info['holdPrice']}")
        else:
            print("holdPrice: (no hold price found)")
        print()
    
    # Save to JSON file
    output_file = 'ticker_levels.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(list(ticker_levels.values()), f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()

