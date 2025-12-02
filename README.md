# Sensibo Data Logger

This utility polls data from Sensibo devices using the Sensibo public API, logs the data into an InfluxDB v2 database, and archives full JSON snapshots into a Git repository.  
It is designed to run safely and efficiently once per minute using a systemd oneshot timer to avoid memory leaks.

## Features

- Polls Sensibo device data (measurements, AC state, connection status).
- Writes metrics to **InfluxDB v2** (temperature, humidity, device ID, timestamp).
- Archives full JSON snapshots into the `sensibo_archive/` directory and automatically commits/pushes via **Git over SSH**.
- Maintains a **local cache** of failed InfluxDB writes and flushes them when the database becomes available again (stored in `cache.json`).
- Logs all errors and warnings to **syslog**.
- Avoids API overuse with built‑in 429 / rate‑limit handling.
- Runs under **systemd** as a `Type=oneshot` unit triggered every minute.

## Installation

### 1. Edit the configuration
A sample config file is provided:

```
config.sample.json
```

On installation, a real config file is created if missing:

```
config.json
```

Fill in your (see config.sample.json for examples and links):
- Sensibo API key  
- InfluxDB URL  
- InfluxDB org  
- InfluxDB bucket  
- InfluxDB token  

`config.json` is automatically **gitignored**.

### 2. Install systemd units and dependencies

Run:

```
make install
```

This will:
- Install Python dependencies  
- Install systemd service and timer  
- Enable the timer  
- Create config.json if missing

### 3. Check status

```
make status
```

### 4. Run manually for testing

```
make run
```

### 5. Test all connections (Sensibo + InfluxDB)

This command validates:

- Sensibo API key is valid  
- InfluxDB URL/org/bucket/token work  
- Connectivity to both services  

```
make test
```

## systemd Operation

Installed units:

- `sensibo-logger.service` — Runs the logger once, logs to syslog.
- `sensibo-logger.timer` — Triggers every minute.

Check logs:

```
journalctl -u sensibo-logger.service -n 50
```

## Makefile Commands

The Makefile includes detailed help output:

```
make help
```

Outputs:

- `install` – Install dependencies and systemd units  
- `run` – Execute logger once  
- `uninstall` – Remove systemd units  
- `clean` – Remove local cache buffer  
- `status` – Show service/timer status  
- `setup-config` – Create config.json from sample  
- `help` – Show full help  

## Cache File

Failed InfluxDB writes are stored in:

```
cache.json
```

This file is automatically retried on the next run and cleared on success.  
The `make clean` command removes this file manually if needed.

## Archive Storage

Logs are stored in:

```
sensibo_archive/YYYY/MM/DD/*.json
```

Automatically committed and pushed to GitHub via SSH.

## Uninstall

```
make uninstall
```

This removes the systemd units and reloads the daemon.

---

This completes the setup and operation details for the Sensibo Logging System.
