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
	systemctl status sensibo-logger.service --no-pager
	systemctl status sensibo-logger.timer --no-pager

setup-config:
	@if [ ! -f config.json ]; then cp config.sample.json config.json; echo "config.json created."; else echo "config.json already exists."; fi

test:
	@echo "Testing configuration..."
	@.venv/bin/python3 test_config.py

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
	@echo "  help          Show this detailed help message."
	@echo ""
