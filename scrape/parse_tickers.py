"""
Parse tickers and message content from Discord messages JSON file.
Extracts messages that begin with 3 or 4 letter tickers in all caps,
and combines all content per ticker.
"""

import json
import re
import sys
import io
from collections import defaultdict
from pathlib import Path

# Set UTF-8 encoding for stdout on Windows
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')


def extract_ticker(content: str) -> str | None:
    """
    Extract ticker from message content if it starts with a 3 or 4 letter ticker in all caps.
    
    Args:
        content: The message content string
        
    Returns:
        The ticker string if found, None otherwise
    """
    if not content or not isinstance(content, str):
        return None
    
    # Remove leading whitespace
    content = content.strip()
    
    # Pattern to match 3 or 4 uppercase letters at the start, followed by space or other delimiter
    # Match ticker at the beginning of the string
    pattern = r'^([A-Z]{3,4})(?:\s|$|[^\w])'
    match = re.match(pattern, content)
    
    if match:
        ticker = match.group(1)
        # Verify it's all uppercase (should be, but double-check)
        if ticker.isupper() and ticker.isalpha():
            return ticker
    
    return None


def parse_messages(json_file: str) -> dict[str, list[str]]:
    """
    Parse Discord messages JSON file and extract tickers with their content.
    
    Args:
        json_file: Path to the Discord messages JSON file
        
    Returns:
        Dictionary mapping ticker to list of message contents
    """
    ticker_messages = defaultdict(list)
    
    try:
        with open(json_file, 'r', encoding='utf-8') as f:
            messages = json.load(f)
    except FileNotFoundError:
        print(f"Error: File '{json_file}' not found.")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON in file '{json_file}': {e}")
        sys.exit(1)
    
    for message in messages:
        content = message.get('content', '')
        if not content:
            continue
        
        ticker = extract_ticker(content)
        if ticker:
            ticker_messages[ticker].append(content)
    
    return dict(ticker_messages)


def combine_content(messages: list[str]) -> str:
    """
    Combine multiple message contents into a single string.
    
    Args:
        messages: List of message content strings
        
    Returns:
        Combined content string
    """
    return '\n\n'.join(messages)


def main():
    """Main entry point."""
    # Default to the most recent messages file, or allow command line argument
    if len(sys.argv) > 1:
        json_file = sys.argv[1]
    else:
        # Try to find the most recent discord_messages file
        json_files = list(Path('.').glob('discord_messages_*.json'))
        if json_files:
            # Sort by modification time, most recent first
            json_files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
            json_file = str(json_files[0])
            print(f"Using most recent file: {json_file}")
        else:
            print("Error: No Discord messages JSON file found.")
            print("Usage: python parse_tickers.py <path_to_json_file>")
            sys.exit(1)
    
    # Parse messages
    print(f"Parsing messages from: {json_file}")
    ticker_messages = parse_messages(json_file)
    
    if not ticker_messages:
        print("No messages with valid tickers found.")
        return
    
    # Combine content per ticker
    ticker_data = {}
    for ticker, messages in sorted(ticker_messages.items()):
        combined_content = combine_content(messages)
        ticker_data[ticker] = combined_content
    
    # Output results
    print(f"\nFound {len(ticker_data)} unique tickers:\n")
    for ticker in sorted(ticker_data.keys()):
        print(f"ticker: \"{ticker}\"")
        content = ticker_data[ticker]
        # Show first 200 characters as preview
        preview = content[:200] + "..." if len(content) > 200 else content
        print(f"content: \"{preview}\"")
        print()
    
    # Save to JSON file
    output_file = 'ticker_messages.json'
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(ticker_data, f, indent=2, ensure_ascii=False)
    
    print(f"\nResults saved to: {output_file}")


if __name__ == "__main__":
    main()

