"""
Discord Channel Message Scraper using Playwright
Scrapes messages from a Discord channel and saves authentication context for future use.
"""

import asyncio
import json
import os
from datetime import datetime
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from typing import Tuple


class DiscordScraper:
    def __init__(self, channel_url: str, context_dir: str = "discord_context", output_file: str = None):
        self.channel_url = channel_url
        self.context_dir = context_dir
        self.context_file = os.path.join(context_dir, "auth_state.json")
        self.seen_message_ids = set()
        self.all_messages = []
        if output_file:
            self.output_file = output_file
        else:
            self.output_file = f"discord_messages_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        
    async def setup_browser(self, playwright) -> Tuple[Browser, BrowserContext]:
        """Set up browser with saved authentication context if available."""
        # Launch browser in headful mode
        browser = await playwright.chromium.launch(headless=False)
        
        # Check if we have saved authentication context
        if os.path.exists(self.context_file):
            print("Loading saved authentication context...")
            with open(self.context_file, 'r') as f:
                storage_state = json.load(f)
            context = await browser.new_context(
                storage_state=storage_state,
                viewport={'width': 1920, 'height': 1080}
            )
        else:
            print("No saved context found. You will need to log in.")
            context = await browser.new_context(
                viewport={'width': 1920, 'height': 1080}
            )
        
        return browser, context
    
    async def login_if_needed(self, page: Page) -> bool:
        """Check if login is needed and wait for user to log in."""
        try:
            # Check if we're on a login page or if login is required
            await page.goto(self.channel_url, wait_until="networkidle", timeout=30000)
            
            # Wait a bit to see if we're redirected to login
            await asyncio.sleep(2)
            
            current_url = page.url
            if "login" in current_url.lower() or "channels" not in current_url:
                print("Login required. Please log in to Discord in the browser window.")
                print("Waiting for you to complete login...")
                
                # Wait until we're on the channels page (logged in)
                try:
                    await page.wait_for_url(
                        lambda url: "channels" in url.lower() or "discord.com" in url.lower(),
                        timeout=300000  # 5 minutes timeout
                    )
                    print("Login detected! Saving authentication context...")
                    return True
                except Exception as e:
                    print(f"Login timeout or error: {e}")
                    return False
            else:
                print("Already logged in!")
                return True
        except Exception as e:
            print(f"Error checking login status: {e}")
            return False
    
    async def save_context(self, context: BrowserContext):
        """Save the browser context (cookies, localStorage) for future use."""
        os.makedirs(self.context_dir, exist_ok=True)
        storage_state = await context.storage_state()
        with open(self.context_file, 'w') as f:
            json.dump(storage_state, f, indent=2)
        print(f"Authentication context saved to {self.context_file}")
    
    async def get_current_messages(self, page: Page) -> list[dict]:
        """Get currently visible messages from the Discord channel (without scrolling)."""
        try:
            # Ensure we're on the channel page
            if self.channel_url not in page.url:
                await page.goto(self.channel_url, wait_until="networkidle", timeout=30000)
                await asyncio.sleep(2)
            
            # Scroll to bottom to see latest messages
            await page.evaluate("""
                const messagesContainer = document.querySelector('[class*="messagesWrapper"]') || 
                                         document.querySelector('[class*="scrollerInner"]') ||
                                         document.querySelector('ol[class*="list"]');
                if (messagesContainer) {
                    messagesContainer.scrollTop = messagesContainer.scrollHeight;
                }
            """)
            await asyncio.sleep(1)  # Wait for messages to load
            
            # Get all message elements
            message_elements = await page.query_selector_all('li[class*="message"]')
            
            messages = []
            for element in message_elements:
                try:
                    message_data = await self.extract_message_data(element)
                    if message_data:
                        messages.append(message_data)
                except Exception as e:
                    continue
            
            return messages
        except Exception as e:
            print(f"Error getting current messages: {e}")
            return []
    
    async def find_new_messages(self, page: Page) -> list[dict]:
        """Find new messages that haven't been scraped yet."""
        current_messages = await self.get_current_messages(page)
        new_messages = []
        
        for msg in current_messages:
            msg_id = msg.get('id') or f"{msg.get('author')}-{msg.get('timestamp')}-{msg.get('content', '')[:500]}"
            if msg_id and msg_id not in self.seen_message_ids:
                self.seen_message_ids.add(msg_id)
                new_messages.append(msg)
        
        return new_messages
    
    async def save_messages(self, messages: list[dict], append: bool = False):
        """Save messages to the output file."""
        if append and os.path.exists(self.output_file):
            # Load existing messages
            try:
                with open(self.output_file, 'r', encoding='utf-8') as f:
                    existing_messages = json.load(f)
                all_messages = existing_messages + messages
            except:
                all_messages = messages
        else:
            all_messages = messages
        
        # Sort by timestamp if available
        try:
            all_messages.sort(key=lambda x: x.get('timestamp', ''))
        except:
            pass
        
        with open(self.output_file, 'w', encoding='utf-8') as f:
            json.dump(all_messages, f, indent=2, ensure_ascii=False)
        
        self.all_messages = all_messages
    
    def filter_content(self, content: str) -> str:
        """Filter out text before 'BULL\\n:\\n' and remove '@everyone' from message content."""
        if not content:
            return content
        
        # Look for "BULL\n:\n" pattern
        marker = "BULL\n:\n"
        marker_index = content.find(marker)
        
        if marker_index != -1:
            # Return everything after the marker
            filtered = content[marker_index + len(marker):].strip()
        else:
            # If marker not found, use original content
            filtered = content.strip()
        
        # Remove "@everyone" from the filtered content
        filtered = filtered.replace("@everyone", "").strip()
        
        return filtered
    
    async def extract_message_data(self, element) -> dict:
        """Extract data from a message element."""
        try:
            # Get message ID
            message_id = await element.get_attribute('id') or ''
            
            # Get author name
            author_element = await element.query_selector('[class*="username"], [class*="author"]')
            author = await author_element.inner_text() if author_element else "Unknown"
            
            # Get message content
            content_element = await element.query_selector('[class*="messageContent"], [class*="content"]')
            content = await content_element.inner_text() if content_element else ""
            
            # Filter content to remove text before "BULL\n:\n"
            content = self.filter_content(content)
            
            # Get timestamp
            timestamp_element = await element.query_selector('time, [class*="timestamp"]')
            timestamp = await timestamp_element.get_attribute('datetime') if timestamp_element else ""
            if not timestamp:
                timestamp_text = await timestamp_element.inner_text() if timestamp_element else ""
                timestamp = timestamp_text
            
            # Get attachments if any
            # attachments = []
            # attachment_elements = await element.query_selector_all('[class*="attachment"], img, a[href*="cdn.discordapp.com"]')
            # for att in attachment_elements:
            #     att_url = await att.get_attribute('href') or await att.get_attribute('src') or ""
            #     if att_url:
            #         attachments.append(att_url)
            
            return {
                'id': message_id,
                'author': author.strip(),
                'content': content,
                'timestamp': timestamp,
                # 'attachments': attachments
            }
        except Exception as e:
            print(f"Error extracting message data: {e}")
            return {}
    
    async def load_existing_messages(self):
        """Load existing messages from output file to track what we've already seen."""
        if os.path.exists(self.output_file):
            try:
                with open(self.output_file, 'r', encoding='utf-8') as f:
                    existing_messages = json.load(f)
                self.all_messages = existing_messages
                # Track all existing message IDs
                for msg in existing_messages:
                    msg_id = msg.get('id') or f"{msg.get('author')}-{msg.get('timestamp')}-{msg.get('content', '')[:500]}"
                    if msg_id:
                        self.seen_message_ids.add(msg_id)
                print(f"Loaded {len(existing_messages)} existing messages from {self.output_file}")
            except Exception as e:
                print(f"Could not load existing messages: {e}")
    
    async def run(self, check_interval: int = 15):
        """Main method to continuously monitor and scrape new messages."""
        async with async_playwright() as playwright:
            browser, context = await self.setup_browser(playwright)
            page = await context.new_page()
            
            try:
                # Check if login is needed
                logged_in = await self.login_if_needed(page)
                
                if not logged_in:
                    print("Failed to log in. Exiting.")
                    return
                
                # Save context after successful login
                await self.save_context(context)
                
                # Load existing messages if any
                await self.load_existing_messages()
                
                # Navigate to channel
                print(f"\nMonitoring channel: {self.channel_url}")
                print(f"Checking for new messages every {check_interval} seconds...")
                print(f"Messages will be saved to: {self.output_file}")
                print("Press Ctrl+C to stop monitoring.\n")
                
                # Initial scrape of current messages
                print("Performing initial scrape of current messages...")
                initial_messages = await self.find_new_messages(page)
                if initial_messages:
                    await self.save_messages(initial_messages, append=True)
                    print(f"Found {len(initial_messages)} initial messages")
                else:
                    print("No new messages found initially")
                
                # Continuous monitoring loop
                iteration = 0
                while True:
                    await asyncio.sleep(check_interval)
                    iteration += 1
                    
                    try:
                        print(f"\n[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] Checking for new messages (iteration {iteration})...")
                        new_messages = await self.find_new_messages(page)
                        
                        if new_messages:
                            await self.save_messages(new_messages, append=True)
                            print(f"✓ Found {len(new_messages)} new message(s)!")
                            for msg in new_messages:
                                author = msg.get('author', 'Unknown')
                                content = msg.get('content', '')[:500]
                                if len(msg.get('content', '')) > 500:
                                    content += "..."
                                print(f"  - {author}: {content}")
                            print(f"Total messages: {len(self.all_messages)}")
                        else:
                            print("No new messages")
                            
                    except Exception as e:
                        print(f"Error during message check: {e}")
                        import traceback
                        traceback.print_exc()
                        # Try to recover by reloading the page
                        try:
                            await page.reload(wait_until="networkidle", timeout=30000)
                            await asyncio.sleep(2)
                        except:
                            pass
                
            except KeyboardInterrupt:
                print("\n\nMonitoring stopped by user.")
                print(f"Total messages collected: {len(self.all_messages)}")
                print(f"All messages saved to: {self.output_file}")
            except Exception as e:
                print(f"Error during scraping: {e}")
                import traceback
                traceback.print_exc()
            finally:
                print("\nClosing browser...")
                await browser.close()


async def main():
    """Main entry point."""
    channel_url = "https://discord.com/channels/1305336340552089640/1305336341231566932"
    scraper = DiscordScraper(channel_url)
    await scraper.run(check_interval=15)  # Check every 15 seconds


if __name__ == "__main__":
    asyncio.run(main())

