#!/usr/bin/env python3
"""
Base NTP Server class with common functionality.
"""

import socket
import struct
import datetime

# NTP epoch is Jan 1, 1900, Unix epoch is Jan 1, 1970
NTP_EPOCH_OFFSET = 2208988800  # 70 years in seconds


class NTPServer:
    """Base NTP Server class with common NTP protocol functionality."""
    
    def __init__(self, port=1234):
        self.port = port
        self.current_time = None
        self.running = False
        self.sock = None
        self.seconds_per_pulse = 1.0  # Default: 1 pulse = 1 second
        
    def get_ntp_timestamp(self):
        """Convert current time to NTP timestamp format."""
        if self.current_time is None:
            return 0
        
        # NTP timestamp is 64-bit: 32 bits seconds, 32 bits fractional seconds
        # We'll use the timestamp as seconds since NTP epoch
        ntp_seconds = int(self.current_time.timestamp()) + NTP_EPOCH_OFFSET
        # For simplicity, fractional part is 0
        ntp_fraction = 0
        
        # Pack as NTP timestamp (64-bit fixed point)
        return (ntp_seconds << 32) | ntp_fraction
    
    def pulse_input(self):
        """
        Get the pulse input needed for the clock to tick one second forward.
        
        Returns:
            float: The number of pulses needed to advance time by 1 second.
                  If seconds_per_pulse is 1.0, returns 1.0.
                  If seconds_per_pulse is 0.5, returns 2.0 (need 2 pulses for 1 second).
        """
        if self.seconds_per_pulse <= 0:
            return float('inf')  # Invalid configuration
        return 1.0 / self.seconds_per_pulse
    
    def create_ntp_response(self, request_packet, stratum=2, reference_id=b'LOCL', root_dispersion=0):
        """Create an NTP response packet."""
        # NTP packet format:
        #  0                   1                   2                   3
        #  0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1 2 3 4 5 6 7 8 9 0 1
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |LI | VN  |Mode |    Stratum    |     Poll      |  Precision   |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |                         Root Delay                            |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |                         Root Dispersion                       |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |                          Reference ID                         |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |                                                               |
        # +                     Reference Timestamp (64)                  +
        # |                                                               |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |                                                               |
        # +                      Origin Timestamp (64)                     +
        # |                                                               |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |                                                               |
        # +                      Receive Timestamp (64)                    +
        # |                                                               |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        # |                                                               |
        # +                      Transmit Timestamp (64)                   +
        # |                                                               |
        # +-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+-+
        
        if len(request_packet) < 48:
            return None
            
        # Create response packet
        response = bytearray(48)
        
        # LI (2 bits), VN (3 bits), Mode (3 bits)
        # LI = 0 (no warning), VN = 4, Mode = 4 (server)
        response[0] = (4 << 3) | 4
        
        # Stratum: 1 = primary reference, 2 = secondary reference, 3 = tertiary
        response[1] = stratum
        
        # Poll interval (8-bit signed): 6 = 64 seconds
        response[2] = 6
        
        # Precision (8-bit signed): -20 = about 1 microsecond
        response[3] = 236  # -20 in signed byte
        
        # Root delay (32-bit fixed point): 0 for simplicity
        struct.pack_into('!I', response, 4, 0)
        
        # Root dispersion (32-bit fixed point)
        struct.pack_into('!I', response, 8, root_dispersion)
        
        # Reference ID
        if len(reference_id) == 4:
            response[12:16] = reference_id
        else:
            response[12:16] = b'LOCL'
        
        # Get current NTP timestamp
        ntp_timestamp = self.get_ntp_timestamp()
        
        # Reference timestamp (same as transmit for simplicity)
        struct.pack_into('!Q', response, 16, ntp_timestamp)
        
        # Origin timestamp (from request)
        origin_timestamp = struct.unpack_from('!Q', request_packet, 40)[0]
        struct.pack_into('!Q', response, 24, origin_timestamp)
        
        # Receive timestamp (now)
        receive_timestamp = self.get_ntp_timestamp()
        struct.pack_into('!Q', response, 32, receive_timestamp)
        
        # Transmit timestamp (now)
        transmit_timestamp = self.get_ntp_timestamp()
        struct.pack_into('!Q', response, 40, transmit_timestamp)
        
        return bytes(response)
    
    def handle_ntp_request(self, data, addr, logger=None):
        """Handle an incoming NTP request."""
        try:
            response = self.create_ntp_response(data)
            if response:
                self.sock.sendto(response, addr)
                if logger:
                    logger.info(f"Responded to NTP request from {addr[0]}:{addr[1]}")
        except Exception as e:
            if logger:
                logger.error(f"Error handling request from {addr}: {e}")
    
    def listen(self, logger=None, custom_message=None):
        """Start listening for NTP requests."""
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(('0.0.0.0', self.port))
        
        if logger:
            logger.info(f"NTP Server listening on port {self.port}")
            if custom_message:
                logger.info(custom_message)
        
        while self.running:
            try:
                self.sock.settimeout(1.0)  # Timeout to check running status
                data, addr = self.sock.recvfrom(1024)
                self.handle_ntp_request(data, addr, logger)
            except socket.timeout:
                continue
            except Exception as e:
                if self.running and logger:
                    logger.error(f"Error receiving data: {e}")
        
        if self.sock:
            self.sock.close()
    
    def get_current_time_from_user(self, logger=None):
        """Prompt user for current time on startup."""
        if logger:
            logger.info("\n=== NTP Server Initialization ===")
            logger.info("Please enter the current time.")
            logger.info("Format: HH:MM:SS (24-hour format)")
            logger.info("Example: 14:30:00")
        
        while True:
            try:
                time_str = input("Enter current time: ").strip()
                hours, minutes, seconds = map(int, time_str.split(':'))
                
                if not (0 <= hours <= 23 and 0 <= minutes <= 59 and 0 <= seconds <= 59):
                    if logger:
                        logger.info("Invalid time. Please use 24-hour format (HH:MM:SS)")
                    continue
                
                # Use current date with user-provided time
                now = datetime.datetime.now()
                self.current_time = datetime.datetime(
                    now.year, now.month, now.day,
                    hours, minutes, seconds
                )
                
                if logger:
                    logger.info(f"Time set to: {self.current_time.strftime('%Y-%m-%d %H:%M:%S')}")
                return
            except ValueError:
                if logger:
                    logger.info("Invalid format. Please use HH:MM:SS format.")
            except KeyboardInterrupt:
                if logger:
                    logger.info("\nExiting...")
                import sys
                sys.exit(0)
    
    def advance_time(self, seconds=1.0):
        """Advance the current time by the specified number of seconds."""
        if self.current_time:
            self.current_time += datetime.timedelta(seconds=seconds)
            return True
        return False

