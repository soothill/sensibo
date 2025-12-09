PYTHON=python3
INSTALL_PATH=/etc/systemd/system
SERVICE=systemd/sensibo-logger.service
TIMER=systemd/sensibo-logger.timer

all: install

install:
	@echo "Creating config.json if missing..."
	@if [ ! -f config.json ]; then cp config.sample.json config.json; fi
	@echo "Creating virtual environment in .venv..."
	$(PYTHON) -m venv .venv
	@echo "Installing Python dependencies inside virtualenv..."
	.venv/bin/pip install influxdb-client requests
	@echo "Copying systemd service and timer..."
	sudo cp $(SERVICE) $(INSTALL_PATH)/
	sudo cp $(TIMER) $(INSTALL_PATH)/
	sudo systemctl daemon-reload
	sudo systemctl enable sensibo-logger.timer
	@echo "Install complete."

run:
	.venv/bin/python sensibo_logger.py

uninstall:
	sudo systemctl disable sensibo-logger.timer || true
	sudo rm -f $(INSTALL_PATH)/sensibo-logger.service
	sudo rm -f $(INSTALL_PATH)/sensibo-logger.timer
	sudo systemctl daemon-reload
	@echo "Uninstall complete."

clean:
	rm -f cache.json
	@echo "Cache cleaned."

status:
	@echo "Checking Sensibo logger service status..."
	@systemctl status sensibo-logger.service --no-pager || true
	@systemctl status sensibo-logger.timer --no-pager || true
	@echo ""
	@echo "Note: Non-zero exit codes from systemctl are ignored to prevent make errors."

setup-config:
	@if [ ! -f config.json ]; then cp config.sample.json config.json; echo "config.json created."; else echo "config.json already exists."; fi

test:
	@echo "Testing configuration..."
	@.venv/bin/python3 test_config.py

debug:
	@echo "Running debug mode with verbose output..."
	@echo "--------------------------------------------------"
	@echo "Step 1: Checking Python environment..."
	@if [ ! -d .venv ]; then echo "Virtual environment not found. Creating..."; $(PYTHON) -m venv .venv; fi
	@echo "Activating virtual environment and ensuring dependencies..."
	.venv/bin/pip install -q influxdb-client requests
	@echo "--------------------------------------------------"
	@echo "Step 2: Testing InfluxDB connection..."
	@.venv/bin/python3 -c 'import sys, json; from influxdb_client import InfluxDBClient; \
cfg=json.load(open("config.json")); \
url=cfg.get("influx_url","http://localhost:8086"); \
token=cfg.get("influx_token",""); \
org=cfg.get("influx_org",""); \
print(f"Connecting to InfluxDB at {url}..."); \
client=InfluxDBClient(url=url, token=token, org=org); \
try: \
 health=client.health(); \
 print("InfluxDB health:", health.status); \
except Exception as e: \
 print("InfluxDB connection failed:", e); sys.exit(1)'
	@echo "--------------------------------------------------"
	@echo "Step 3: Testing Sensibo API connection..."
	@.venv/bin/python3 -c 'import sys, json, requests; \
cfg=json.load(open("config.json")); \
api_key=cfg.get("api_key",""); \
if not api_key: raise ValueError("Missing Sensibo API key in config.json"); \
print("Testing Sensibo API connectivity..."); \
try: \
 r=requests.get(f"https://home.sensibo.com/api/v2/users/me/pods?apiKey={api_key}"); \
 print("HTTP status:", r.status_code); \
 if r.ok: print("Sensibo API connection successful."); \
 else: print("Sensibo API connection failed:", r.text); \
except Exception as e: \
 print("Sensibo API test failed:", e); sys.exit(1)'
	@echo "--------------------------------------------------"
	@echo "Debug completed successfully."
	@echo ""

help:
	@echo ""
	@echo "Available make targets:"
	@echo ""
	@echo "  install       Install dependencies and systemd units, create config.json if missing."
	@echo "  run           Execute the Sensibo logger once for testing."
	@echo "  uninstall     Remove installed systemd units and reload the daemon."
	@echo "  clean         Remove cache.json used for buffering failed writes."
	@echo "  status        Show systemd service and timer status."
	@echo "  setup-config  Create config.json from config.sample.json if missing."
	@echo "  debug         Run debug mode to test InfluxDB and Sensibo API connections with verbose output."
	@echo "  help          Show this detailed help message."
	@echo ""
