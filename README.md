# Discord Channel Message Scraper

A Playwright-based script to continuously monitor and scrape messages from Discord channels with persistent authentication.

## Features

- **Headful Mode**: Runs with a visible browser window
- **Persistent Authentication**: Saves login context so you don't need to log in every time
- **Continuous Monitoring**: Automatically checks for new messages every 15 seconds
- **Message Scraping**: Extracts messages, authors, timestamps, and attachments
- **Incremental Saving**: Appends new messages to the output file as they arrive
- **JSON Export**: Saves scraped messages to a timestamped JSON file

## Installation

1. Install Python dependencies:
```bash
pip install -r requirements.txt
```

2. Install Playwright browsers:
```bash
playwright install chromium
```

## Usage

Run the scraper:
```bash
python discord_scraper.py
```

### First Run (Login Required)

1. The script will open a browser window
2. If you're not logged in, Discord will prompt you to log in
3. Complete the login process in the browser
4. The script will automatically detect when you're logged in
5. Your authentication context will be saved for future runs

### Subsequent Runs

- The script will use your saved authentication context
- No login required (unless your session expires)
- Messages will be monitored continuously

### Continuous Monitoring

- The script runs continuously, checking for new messages every 15 seconds
- New messages are automatically detected and saved to the output file
- The script will load existing messages from previous runs to avoid duplicates
- Press `Ctrl+C` to stop monitoring gracefully

## Output

Messages are saved to a JSON file with the format:
```
discord_messages_YYYYMMDD_HHMMSS.json
```

Each message contains:
- `id`: Message ID
- `author`: Author username
- `content`: Message text content
- `timestamp`: Message timestamp
- `attachments`: List of attachment URLs (if any)

## Configuration

You can modify the script to:
- Change the check interval (default: 15 seconds)
- Adjust the channel URL
- Modify the context storage location
- Change the output file name

Edit `discord_scraper.py` and change the parameters in the `main()` function:
```python
await scraper.run(check_interval=15)  # Change interval in seconds
```

## Notes

- The script monitors the channel continuously and checks for new messages every 15 seconds
- New messages are automatically appended to the output file
- The script tracks which messages have already been scraped to avoid duplicates
- Discord's rate limiting may affect message detection if too frequent
- The authentication context is saved in the `discord_context/` directory
- Keep the browser window open during monitoring to see progress
- The script will recover from errors by reloading the page if needed

