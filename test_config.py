import json, requests
from influxdb_client import InfluxDBClient

with open("config.json") as f:
    cfg = json.load(f)

print("\n--- Testing Sensibo API Key ---")
try:
    r = requests.get(
        f"https://home.sensibo.com/api/v2/users/me/pods?apiKey={cfg['sensibo_api_key']}",
        timeout=10
    )
    if r.status_code == 200:
        print("Sensibo API: OK (200)")
    else:
        print(f"Sensibo API: ERROR ({r.status_code})")
except Exception as e:
    print(f"Sensibo API: CONNECTION FAILED: {e}")

print("\n--- Testing InfluxDB Connection ---")
try:
    client = InfluxDBClient(
        url=cfg["influx_url"],
        token=cfg["influx_token"],
        org=cfg["influx_org"]
    )
    health = client.health()
    if health.status == "pass":
        print("InfluxDB: OK")
    else:
        print(f"InfluxDB: ERROR - {health.message}")
except Exception as e:
    print(f"InfluxDB: CONNECTION FAILED: {e}")

print("\nTests complete.")
