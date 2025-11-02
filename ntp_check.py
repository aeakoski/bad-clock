import ntplib
from datetime import datetime
import sys

client = ntplib.NTPClient()
##response = client.request('time.google.com', port=123)
##response = client.request('127.0.0.1', port=1234)
url_argument = sys.argv[1]
port_argument = sys.argv[2]
response = client.request(url_argument, port=port_argument)
print(datetime.fromtimestamp(response.tx_time))