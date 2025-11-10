# NTP Server Collection - Educational Projects

This repository contains two educational NTP servers for demonstration purposes.

## Setup

This project uses [uv](https://github.com/astral-sh/uv) for dependency management and execution.

**Install uv** (if not already installed):
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

**Install dependencies:**
```bash
uv sync
```

## Servers

### 0. Connection from the outside workd
```bash
sudo iptables -t nat -A PREROUTING -p udp --dport 123 -j REDIRECT --to-port 1234
```


### 1. `main.py` - Manual Key-Press NTP Server
A simple NTP server that gets its time from manual key presses. Press 'f' to update the time.

**Features:**
- Prompts for initial time on startup
- Press 'f' to manually sync time
- Responds to standard NTP requests
- Uses port 1234

**Usage:**
```bash
uv run main.py
```

### 2. `main_banana.py` - Geiger Counter NTP Server 🍌
An intentionally inaccurate NTP server that uses radiation pulses from a Geiger counter to advance time. Each pulse advances the clock - very educational but not precise!

**Features:**
- Uses Geiger counter pulses to track time
- Each pulse advances time (configurable)
- Simulation mode for testing without hardware
- Statistics tracking (pulses, time drift, etc.)
- Uses port 1235

**Usage:**

With a Geiger counter (USB/serial):
```bash
uv run main_banana.py /dev/ttyUSB0
```
(Adjust `/dev/ttyUSB0` to match your device - on Windows it might be `COM3`, on Mac `/dev/cu.usbserial-*`)

Without hardware (simulation mode):
```bash
uv run main_banana.py
```

**Controls:**
- `s` - Show statistics (pulse count, time drift, etc.)
- `q` - Quit server

## Geiger Counter Compatibility

The Geiger counter NTP server is designed to work with USB-connected Geiger counters like the one from [Amazon](https://www.amazon.se/-/en/dp/B09X1H5CW4). The server reads pulses from the serial port.

**Note:** You may need to adjust the serial port configuration in the code based on your specific Geiger counter's protocol. Some devices send:
- Binary data (any data = pulse)
- Text strings with pulse information
- Special commands/responses

The current implementation assumes any data received on the serial port indicates a pulse. Modify the `detect_pulse_serial()` method in `main_banana.py` if your device uses a different protocol.

## Configuration

In `main_banana.py`, you can adjust:
- `SECONDS_PER_PULSE`: How many seconds to advance per Geiger pulse (default: 1.0)
- `NTP_PORT`: Port number for NTP server (default: 1235)
- `BAUDRATE`: Serial port baud rate (default: 9600)

## Alternative: Using Python directly

If you prefer to use Python directly instead of `uv`:

```bash
# Install dependencies
pip install -r requirements.txt

# Run servers
python3 main.py
python3 main_banana.py /dev/ttyUSB0
```

## Testing

Both servers can be tested using standard NTP client tools:

```bash
# On Linux/Mac
ntpdate -q localhost -p 1234  # For main.py
ntpdate -q localhost -p 1235  # For main_banana.py
```

Or use an NTP client app on your phone and point it to your server's IP address and the appropriate port.

## Educational Purpose

These servers are designed for educational and demonstration purposes. They are **NOT** suitable for production use or accurate time synchronization. The Geiger counter server is intentionally inaccurate to demonstrate how time sources work and the importance of reliable time references.

## License

Educational/Personal use - Have fun learning about NTP!

