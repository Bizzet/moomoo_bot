"""
Discord Channel Message Scraper using Playwright.
Scrapes messages from a Discord channel and saves authentication context for future use.
"""

import asyncio
import json
import os
import sys
from datetime import datetime
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

# Allow imports from parent and sibling directories
_SCRAPE_DIR = os.path.dirname(os.path.abspath(__file__))
_PROJECT_ROOT = os.path.dirname(_SCRAPE_DIR)
sys.path.insert(0, _PROJECT_ROOT)
sys.path.insert(0, _SCRAPE_DIR)
import config
from logger import get_logger
from parse_tickers import parse_messages, combine_content
from filter_levels import filter_ticker_levels

log = get_logger("scraper")


class DiscordScraper:
    def __init__(
        self,
        channel_url: str,
        context_dir: str = "discord_context",
        output_file: str | None = None,
    ) -> None:
        self.channel_url = channel_url
        self.context_dir = context_dir
        self.context_file = os.path.join(context_dir, "auth_state.json")
        self.seen_message_ids: set[str] = set()
        self.all_messages: list[dict[str, Any]] = []
        if output_file:
            self.output_file = output_file
        else:
            self.output_file = f"discord_messages_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"

    async def setup_browser(self, playwright: Any) -> tuple[Browser, BrowserContext]:
        """Set up browser with saved authentication context if available."""
        browser = await playwright.chromium.launch(headless=False)

        if os.path.exists(self.context_file):
            log.info("Loading saved authentication context...")
            with open(self.context_file, "r") as f:
                storage_state = json.load(f)
            context = await browser.new_context(
                storage_state=storage_state,
                viewport={"width": 1920, "height": 1080},
            )
        else:
            log.info("No saved context found. You will need to log in.")
            context = await browser.new_context(viewport={"width": 1920, "height": 1080})

        return browser, context

    async def login_if_needed(self, page: Page) -> bool:
        """Check if login is needed and wait for user to log in."""
        try:
            await page.goto(self.channel_url, wait_until="networkidle", timeout=30000)
            await asyncio.sleep(2)

            current_url = page.url
            if "login" in current_url.lower() or "channels" not in current_url:
                log.info("Login required. Please log in to Discord in the browser window.")
                try:
                    await page.wait_for_url(
                        lambda url: "channels" in url.lower() or "discord.com" in url.lower(),
                        timeout=300000,
                    )
                    log.info("Login detected! Saving authentication context...")
                    return True
                except Exception as e:
                    log.error(f"Login timeout or error: {e}")
                    return False
            else:
                log.info("Already logged in!")
                return True
        except Exception as e:
            log.error(f"Error checking login status: {e}")
            return False

    async def save_context(self, context: BrowserContext) -> None:
        """Save the browser context (cookies, localStorage) for future use."""
        os.makedirs(self.context_dir, exist_ok=True)
        storage_state = await context.storage_state()
        with open(self.context_file, "w") as f:
            json.dump(storage_state, f, indent=2)
        log.info(f"Authentication context saved to {self.context_file}")

    async def get_current_messages(self, page: Page) -> list[dict[str, Any]]:
        """Get currently visible messages from the Discord channel."""
        try:
            if self.channel_url not in page.url:
                await page.goto(self.channel_url, wait_until="networkidle", timeout=30000)
                await asyncio.sleep(2)

            await page.evaluate("""
                const messagesContainer = document.querySelector('[class*="messagesWrapper"]') ||
                                         document.querySelector('[class*="scrollerInner"]') ||
                                         document.querySelector('ol[class*="list"]');
                if (messagesContainer) {
                    messagesContainer.scrollTop = messagesContainer.scrollHeight;
                }
            """)
            await asyncio.sleep(1)

            message_elements = await page.query_selector_all('li[class*="message"]')

            messages: list[dict[str, Any]] = []
            for element in message_elements:
                try:
                    message_data = await self.extract_message_data(element)
                    if message_data:
                        messages.append(message_data)
                except Exception:
                    continue

            return messages
        except Exception as e:
            log.error(f"Error getting current messages: {e}")
            return []

    async def find_new_messages(self, page: Page) -> list[dict[str, Any]]:
        """Find new messages that haven't been scraped yet."""
        current_messages = await self.get_current_messages(page)
        new_messages: list[dict[str, Any]] = []

        for msg in current_messages:
            msg_id = msg.get("id") or f"{msg.get('author')}-{msg.get('timestamp')}-{msg.get('content', '')[:500]}"
            if msg_id and msg_id not in self.seen_message_ids:
                self.seen_message_ids.add(msg_id)
                new_messages.append(msg)

        return new_messages

    async def save_messages(self, messages: list[dict[str, Any]], append: bool = False) -> None:
        """Save messages to the output file."""
        if append and os.path.exists(self.output_file):
            try:
                with open(self.output_file, "r", encoding="utf-8") as f:
                    existing_messages = json.load(f)
                all_messages = existing_messages + messages
            except (json.JSONDecodeError, OSError):
                all_messages = messages
        else:
            all_messages = messages

        try:
            all_messages.sort(key=lambda x: x.get("timestamp", ""))
        except (TypeError, ValueError):
            pass

        with open(self.output_file, "w", encoding="utf-8") as f:
            json.dump(all_messages, f, indent=2, ensure_ascii=False)

        self.all_messages = all_messages

    def filter_content(self, content: str) -> str:
        """Filter out text before 'BULL\\n:\\n' and remove '@everyone'."""
        if not content:
            return content

        marker = "BULL\n:\n"
        marker_index = content.find(marker)

        if marker_index != -1:
            filtered = content[marker_index + len(marker) :].strip()
        else:
            filtered = content.strip()

        filtered = filtered.replace("@everyone", "").strip()
        return filtered

    async def extract_message_data(self, element: Any) -> dict[str, Any]:
        """Extract data from a message element."""
        try:
            message_id = await element.get_attribute("id") or ""

            author_element = await element.query_selector('[class*="username"], [class*="author"]')
            author = await author_element.inner_text() if author_element else "Unknown"

            content_element = await element.query_selector('[class*="messageContent"], [class*="content"]')
            content = await content_element.inner_text() if content_element else ""
            content = self.filter_content(content)

            timestamp_element = await element.query_selector('time, [class*="timestamp"]')
            timestamp = await timestamp_element.get_attribute("datetime") if timestamp_element else ""
            if not timestamp:
                timestamp = await timestamp_element.inner_text() if timestamp_element else ""

            return {
                "id": message_id,
                "author": author.strip(),
                "content": content,
                "timestamp": timestamp,
            }
        except Exception as e:
            log.error(f"Error extracting message data: {e}")
            return {}

    async def load_existing_messages(self) -> None:
        """Load existing messages from output file to track what we've already seen."""
        if os.path.exists(self.output_file):
            try:
                with open(self.output_file, "r", encoding="utf-8") as f:
                    existing_messages = json.load(f)
                self.all_messages = existing_messages
                for msg in existing_messages:
                    msg_id = msg.get("id") or f"{msg.get('author')}-{msg.get('timestamp')}-{msg.get('content', '')[:500]}"
                    if msg_id:
                        self.seen_message_ids.add(msg_id)
                log.info(f"Loaded {len(existing_messages)} existing messages from {self.output_file}")
            except Exception as e:
                log.warning(f"Could not load existing messages: {e}")

    def run_parse_filter(self) -> None:
        """Run parse_tickers → filter_levels on the current messages file."""
        scrape_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(scrape_dir)

        try:
            # Step 1: parse tickers from scraped messages
            ticker_messages = parse_messages(self.output_file)
            if not ticker_messages:
                log.info("Parse: no tickers found in messages")
                return

            # Combine content per ticker and write ticker_messages.json
            ticker_data = {t: combine_content(msgs) for t, msgs in sorted(ticker_messages.items())}
            ticker_messages_file = os.path.join(scrape_dir, "ticker_messages.json")
            with open(ticker_messages_file, "w", encoding="utf-8") as f:
                json.dump(ticker_data, f, indent=2, ensure_ascii=False)
            log.info(f"Parse: {len(ticker_data)} tickers → {ticker_messages_file}")

            # Step 2: filter levels from ticker messages
            ticker_levels = filter_ticker_levels(ticker_messages_file)
            if not ticker_levels:
                log.info("Filter: no levels extracted")
                return

            # Write ticker_levels.json in scrape dir
            ticker_levels_file = os.path.join(scrape_dir, "ticker_levels.json")
            entries = list(ticker_levels.values())
            with open(ticker_levels_file, "w", encoding="utf-8") as f:
                json.dump(entries, f, indent=2, ensure_ascii=False)

            # Write levels.json in project root for the trading bot
            levels_file = os.path.join(project_root, config.LEVELS_FILE)
            with open(levels_file, "w", encoding="utf-8") as f:
                json.dump(entries, f, indent=2, ensure_ascii=False)

            log.info(f"Filter: {len(entries)} tickers with levels → {levels_file}")

        except Exception as e:
            log.error(f"Parse/filter pipeline error: {e}", exc_info=True)

    async def run(self, check_interval: int | None = None) -> None:
        """Main method to continuously monitor and scrape new messages."""
        if check_interval is None:
            check_interval = config.DISCORD_CHECK_INTERVAL

        async with async_playwright() as playwright:
            browser, context = await self.setup_browser(playwright)
            page = await context.new_page()

            try:
                logged_in = await self.login_if_needed(page)

                if not logged_in:
                    log.error("Failed to log in. Exiting.")
                    return

                await self.save_context(context)
                await self.load_existing_messages()

                log.info(f"Monitoring channel: {self.channel_url}")
                log.info(f"Checking every {check_interval}s | Output: {self.output_file}")

                # Initial scrape
                initial_messages = await self.find_new_messages(page)
                if initial_messages:
                    await self.save_messages(initial_messages, append=True)
                    log.info(f"Found {len(initial_messages)} initial messages")
                    self.run_parse_filter()
                else:
                    log.info("No new messages found initially")

                # Continuous monitoring
                iteration = 0
                while True:
                    await asyncio.sleep(check_interval)
                    iteration += 1

                    try:
                        new_messages = await self.find_new_messages(page)

                        if new_messages:
                            await self.save_messages(new_messages, append=True)
                            log.info(f"Iteration {iteration}: {len(new_messages)} new message(s) | Total: {len(self.all_messages)}")
                            for msg in new_messages:
                                author = msg.get("author", "Unknown")
                                content = msg.get("content", "")[:200]
                                log.debug(f"  {author}: {content}")
                            self.run_parse_filter()

                    except Exception as e:
                        log.error(f"Error during message check: {e}", exc_info=True)
                        try:
                            await page.reload(wait_until="networkidle", timeout=30000)
                            await asyncio.sleep(2)
                        except Exception:
                            pass

            except KeyboardInterrupt:
                log.info(f"Monitoring stopped. Total messages: {len(self.all_messages)}")
            except Exception as e:
                log.error(f"Error during scraping: {e}", exc_info=True)
            finally:
                log.info("Closing browser...")
                await browser.close()


async def main() -> None:
    """Main entry point."""
    channel_url = config.DISCORD_CHANNEL_URL
    if not channel_url:
        log.error("DISCORD_CHANNEL_URL not set in .env — exiting")
        return
    scraper = DiscordScraper(channel_url)
    await scraper.run()


if __name__ == "__main__":
    asyncio.run(main())
