#!/usr/bin/env python3
"""
Simple NTP Server for demonstration purposes.
Gets time from manual key presses and serves it to clients.
"""

import threading
import sys
import select
import termios
import tty
import logging
import time
from ntp_server import NTPServer

# NTP uses port 123, but requires root privileges
# For demonstration, we'll use port 1234 (can be changed)
NTP_PORT = 1234

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)
logger = logging.getLogger(__name__)


class ManualNTPServer(NTPServer):
    """NTP Server that uses manual key presses to advance time."""
    
    def __init__(self, port=NTP_PORT):
        super().__init__(port)
        self.seconds_per_pulse = 1.0  # 1 keypress = 1 second
    
    def handle_ntp_request(self, data, addr, logger=None):
        """Handle an incoming NTP request."""
        super().handle_ntp_request(data, addr, logger)
    
    def listen(self):
        """Start listening for NTP requests."""
        super().listen(logger, "Press 'f' to update time, 'q' to quit")
    
    def get_current_time_from_user(self):
        """Prompt user for current time on startup."""
        super().get_current_time_from_user(logger)
    
    def update_time(self):
        """Update time when 'f' key is pressed."""
        if self.advance_time(1.0):
            logger.info(f"Time updated: {self.current_time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    def keyboard_listener(self):
        """Listen for keyboard input in a separate thread."""
        old_settings = None
        try:
            if not sys.stdin.isatty():
                return
            
            # Wait a brief moment to ensure stdin is in a consistent state
            # after input() is called in get_current_time_from_user()
            time.sleep(0.2)
            
            old_settings = termios.tcgetattr(sys.stdin)
            
            while self.running:
                # Only set raw mode when reading, restore before doing anything else
                try:
                    tty.setraw(sys.stdin.fileno())
                    # Wait for input with timeout
                    if select.select([sys.stdin], [], [], 0.5)[0]:
                        key = sys.stdin.read(1).lower()
                    else:
                        key = None
                finally:
                    # Always restore terminal settings before printing or processing
                    if old_settings:
                        try:
                            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
                        except:
                            pass
                
                if key == 'f':
                    self.update_time()
                elif key == 'q':
                    logger.info("\nShutting down server...")
                    self.running = False
                    break
        except Exception as e:
            logger.error(f"Keyboard listener error: {e}")
        finally:
            # Restore terminal settings on exit
            if old_settings and sys.stdin.isatty():
                try:
                    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
                except:
                    pass
    
    def start(self):
        """Start the NTP server."""
        self.get_current_time_from_user()
        
        # Set running flag BEFORE starting threads to avoid race conditions
        self.running = True
        
        # Start keyboard listener thread
        keyboard_thread = threading.Thread(target=self.keyboard_listener, daemon=True)
        keyboard_thread.start()
        
        # Give the thread a moment to initialize
        time.sleep(0.1)
        
        # Start listening for NTP requests
        try:
            self.listen()
        except KeyboardInterrupt:
            logger.info("\nShutting down server...")
            self.running = False
            if self.sock:
                self.sock.close()


def main():
    logger.info("=" * 50)
    logger.info("Simple NTP Server - Demonstration Version")
    logger.info("=" * 50)
    logger.info(f"\nNote: Using port {NTP_PORT} instead of standard port 123")
    logger.info("(Standard port 123 requires root privileges)")
    logger.info("\nAfter starting, clients can connect to this server.")
    logger.info("Press 'f' to manually sync time, 'q' to quit.")
    logger.info("")
    
    server = ManualNTPServer()
    server.start()


if __name__ == "__main__":
    main()

