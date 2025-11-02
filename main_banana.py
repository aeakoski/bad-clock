#!/usr/bin/env python3
"""
Banana-powered NTP Server - Educational Project
Uses a Geiger counter's radiation pulses as a time source.
Each pulse advances time. Very inaccurate but educational!
"""

import threading
import datetime
import sys
import time
import select
import termios
import tty
import socket
from ntp_server import NTPServer

try:
    import serial
    SERIAL_AVAILABLE = True
except ImportError:
    SERIAL_AVAILABLE = False
    print("Warning: pyserial not installed. Install with: pip install pyserial")

# NTP uses port 123, but requires root privileges
# For demonstration, we'll use port 1235 (different from main.py)
NTP_PORT = 1235

# Configuration
# How many seconds to advance per Geiger pulse (adjustable for calibration)
SECONDS_PER_PULSE = 1.0  # Start with 1 second per pulse

# Reference ID for Geiger counter time source
REFERENCE_ID = b'GEIG'  # Geiger counter


class GeigerPulseCounter:
    """Handles reading pulses from a Geiger counter."""
    
    def __init__(self, serial_port=None, baudrate=9600):
        self.serial_port = serial_port
        self.baudrate = baudrate
        self.serial_conn = None
        self.pulse_count = 0
        self.last_pulse_time = None
        self.running = False
        
    def start_serial(self):
        """Start reading from serial port."""
        if not SERIAL_AVAILABLE:
            raise RuntimeError("pyserial not available")
        
        if self.serial_port is None:
            raise ValueError("Serial port not specified")
        
        try:
            self.serial_conn = serial.Serial(
                self.serial_port,
                self.baudrate,
                timeout=1.0
            )
            print(f"Connected to Geiger counter on {self.serial_port}")
            return True
        except Exception as e:
            print(f"Error connecting to serial port: {e}")
            return False
    
    def detect_pulse_serial(self):
        """Read data from serial port and detect pulses."""
        if not self.serial_conn or not self.serial_conn.is_open:
            return False
        
        try:
            # Try to read data from serial port
            # Many Geiger counters send data as text or binary pulses
            if self.serial_conn.in_waiting > 0:
                data = self.serial_conn.read(self.serial_conn.in_waiting)
                # Simple pulse detection: any data = pulse
                # You may need to adjust this based on your Geiger counter's protocol
                if len(data) > 0:
                    return True
        except Exception as e:
            print(f"Serial read error: {e}")
        
        return False
    
    def start_simulation(self):
        """Start simulation mode (for testing without hardware)."""
        print("Running in SIMULATION mode - generating fake pulses")
        self.running = True
        
        def simulate_pulses():
            # Simulate random radiation pulses (roughly 1 pulse per 5-15 seconds)
            import random
            while self.running:
                time.sleep(random.uniform(5, 15))
                if self.running:
                    self.pulse_count += 1
                    self.last_pulse_time = datetime.datetime.now()
                    print(f"💥 PULSE #{self.pulse_count} detected!")
        
        thread = threading.Thread(target=simulate_pulses, daemon=True)
        thread.start()
    
    def check_pulse(self):
        """Check for a new pulse and update count if detected."""
        if self.serial_port:
            if self.detect_pulse_serial():
                self.pulse_count += 1
                self.last_pulse_time = datetime.datetime.now()
                return True
        return False
    
    def get_stats(self):
        """Get statistics about pulse rate."""
        if self.last_pulse_time and self.pulse_count > 0:
            elapsed = (datetime.datetime.now() - self.last_pulse_time).total_seconds()
            return {
                'total_pulses': self.pulse_count,
                'last_pulse_ago': elapsed,
                'pulses_per_minute': (60.0 / elapsed) if elapsed > 0 else 0
            }
        return {
            'total_pulses': self.pulse_count,
            'last_pulse_ago': None,
            'pulses_per_minute': 0
        }


class BananaNTPServer(NTPServer):
    """NTP Server powered by Geiger counter pulses."""
    
    def __init__(self, port=NTP_PORT, geiger_counter=None):
        super().__init__(port)
        self.geiger = geiger_counter or GeigerPulseCounter()
        self.time_lock = threading.Lock()
        self.start_time = None
        self.start_pulse_count = 0
        self.seconds_per_pulse = SECONDS_PER_PULSE
        
    def get_ntp_timestamp(self):
        """Convert current time to NTP timestamp format."""
        with self.time_lock:
            return super().get_ntp_timestamp()
    
    def create_ntp_response(self, request_packet):
        """Create an NTP response packet."""
        # Use stratum 3 and higher root dispersion for our inaccurate clock
        return super().create_ntp_response(
            request_packet,
            stratum=3,
            reference_id=REFERENCE_ID,
            root_dispersion=0x00010000  # ~1 second dispersion
        )
    
    def handle_ntp_request(self, data, addr):
        """Handle an incoming NTP request."""
        try:
            response = self.create_ntp_response(data)
            if response:
                self.sock.sendto(response, addr)
                stats = self.geiger.get_stats()
                with self.time_lock:
                    time_str = self.current_time.strftime('%H:%M:%S') if self.current_time else 'None'
                print(f"⏰ NTP request from {addr[0]}:{addr[1]} | "
                      f"Time: {time_str} | "
                      f"Pulses: {stats['total_pulses']}")
        except Exception as e:
            print(f"Error handling request from {addr}: {e}")
    
    def listen(self):
        """Start listening for NTP requests."""
        self.running = True
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('0.0.0.0', self.port))
        
        print(f"\n🍌 Banana NTP Server listening on port {self.port}")
        print("Press 'q' to quit, 's' for stats, 'c' to calibrate")
        
        while self.running:
            try:
                self.sock.settimeout(1.0)
                data, addr = self.sock.recvfrom(1024)
                self.handle_ntp_request(data, addr)
            except socket.timeout:
                continue
            except Exception as e:
                if self.running:
                    print(f"Error receiving data: {e}")
        
        if self.sock:
            self.sock.close()
    
    def pulse_monitor(self):
        """Monitor Geiger counter pulses and update time."""
        while self.running:
            if self.geiger.check_pulse():
                # New pulse detected!
                with self.time_lock:
                    if self.advance_time(self.seconds_per_pulse):
                        stats = self.geiger.get_stats()
                        print(f"💥 PULSE #{stats['total_pulses']}! "
                              f"Time: {self.current_time.strftime('%H:%M:%S')} "
                              f"({self.seconds_per_pulse}s advanced)")
            
            time.sleep(0.1)  # Check every 100ms
    
    def get_current_time_from_user(self):
        """Prompt user for current time on startup."""
        print("\n=== Banana NTP Server Initialization ===")
        print("This server uses Geiger counter pulses to track time.")
        print("Each pulse advances time. VERY INACCURATE but educational!")
        print("\nPlease enter the current time.")
        print("Format: HH:MM:SS (24-hour format)")
        print("Example: 14:30:00")
        
        # Use a print-based logger for the base class method
        class PrintLogger:
            def info(self, msg): print(msg)
            def error(self, msg): print(msg)
        
        logger = PrintLogger()
        super().get_current_time_from_user(logger)
        self.start_time = self.current_time
        self.start_pulse_count = self.geiger.pulse_count
        print(f"Seconds per pulse: {self.seconds_per_pulse}")
        print(f"Pulses needed for 1 second: {self.pulse_input():.2f}")
    
    def show_stats(self):
        """Display statistics about the server."""
        stats = self.geiger.get_stats()
        with self.time_lock:
            current = self.current_time.strftime('%Y-%m-%d %H:%M:%S') if self.current_time else 'None'
        
        elapsed_real = (datetime.datetime.now() - self.start_time).total_seconds() if self.start_time else 0
        pulses_since_start = stats['total_pulses'] - self.start_pulse_count
        elapsed_geiger_time = pulses_since_start * self.seconds_per_pulse
        
        print("\n" + "="*50)
        print("🍌 BANANA NTP SERVER STATISTICS")
        print("="*50)
        print(f"Current Time (Geiger):  {current}")
        print(f"Total Pulses:           {stats['total_pulses']}")
        print(f"Pulses since start:     {pulses_since_start}")
        print(f"Real elapsed time:      {elapsed_real:.1f} seconds")
        print(f"Geiger time elapsed:    {elapsed_geiger_time:.1f} seconds")
        print(f"Time drift:             {elapsed_geiger_time - elapsed_real:.1f} seconds")
        if stats['last_pulse_ago'] is not None:
            print(f"Last pulse:             {stats['last_pulse_ago']:.1f} seconds ago")
            print(f"Pulses per minute:      {stats['pulses_per_minute']:.2f}")
        print(f"Seconds per pulse:      {self.seconds_per_pulse}")
        print(f"Pulses needed for 1s:   {self.pulse_input():.2f}")
        print("="*50 + "\n")
    
    def keyboard_listener(self):
        """Listen for keyboard input in a separate thread."""
        old_settings = None
        
        try:
            if not sys.stdin.isatty():
                return
            
            old_settings = termios.tcgetattr(sys.stdin)
            
            while self.running:
                # Only set raw mode when reading, restore before doing anything else
                try:
                    tty.setraw(sys.stdin.fileno())
                    if select.select([sys.stdin], [], [], 0.5)[0]:
                        key = sys.stdin.read(1).lower()
                    else:
                        key = None
                finally:
                    # Always restore terminal settings before printing or processing
                    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
                
                if key == 'q':
                    sys.stdout.write("\nShutting down server...\n")
                    sys.stdout.flush()
                    self.running = False
                    break
                elif key == 's':
                    self.show_stats()
                elif key == 'c':
                    sys.stdout.write(f"\nCurrent calibration: {self.seconds_per_pulse} seconds per pulse\n")
                    sys.stdout.write(f"Pulses needed for 1 second: {self.pulse_input():.2f}\n")
                    sys.stdout.write("Note: Calibration changes require restart\n")
                    sys.stdout.flush()
        except Exception as e:
            print(f"Keyboard listener error: {e}")
        finally:
            if old_settings and sys.stdin.isatty():
                try:
                    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
                except:
                    pass
    
    def start(self):
        """Start the Banana NTP server."""
        # Get initial time from user
        self.get_current_time_from_user()
        
        # Setup Geiger counter
        print("\nSetting up Geiger counter...")
        if self.geiger.serial_port:
            if not self.geiger.start_serial():
                print("Failed to connect to Geiger counter. Exiting.")
                return
        else:
            # Use simulation mode
            self.geiger.start_simulation()
        
        # Start pulse monitor thread
        pulse_thread = threading.Thread(target=self.pulse_monitor, daemon=True)
        pulse_thread.start()
        
        # Start keyboard listener thread
        keyboard_thread = threading.Thread(target=self.keyboard_listener, daemon=True)
        keyboard_thread.start()
        
        # Start listening for NTP requests
        try:
            self.listen()
        except KeyboardInterrupt:
            print("\nShutting down server...")
            self.running = False
            if self.sock:
                self.sock.close()
            if self.geiger.serial_conn and self.geiger.serial_conn.is_open:
                self.geiger.serial_conn.close()


def main():
    print("=" * 50)
    print("🍌 Banana-Powered NTP Server")
    print("   Educational Project - Geiger Counter Time Source")
    print("=" * 50)
    print(f"\nNote: Using port {NTP_PORT} instead of standard port 123")
    print("(Standard port 123 requires root privileges)")
    print("\nThis server uses radiation pulses to track time.")
    print("Each pulse advances time - very inaccurate but fun!")
    print("\nControls:")
    print("  's' - Show statistics")
    print("  'q' - Quit")
    print()
    
    # Check for serial port argument
    serial_port = None
    if len(sys.argv) > 1:
        serial_port = sys.argv[1]
        print(f"Using serial port: {serial_port}")
    else:
        print("No serial port specified. Running in SIMULATION mode.")
        print("To use a real Geiger counter, run:")
        print(f"  python3 {sys.argv[0]} /dev/ttyUSB0")
        print("(Adjust the device path as needed)")
        print()
    
    geiger = GeigerPulseCounter(serial_port=serial_port)
    server = BananaNTPServer(geiger_counter=geiger)
    server.start()


if __name__ == "__main__":
    main()

