#!/usr/bin/env python3

import os
import json
import syslog
import time
import subprocess
from datetime import datetime, UTC
import requests
from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

CONFIG_PATH = "config.json"
CACHE_PATH = "cache.json"
ARCHIVE_ROOT = "sensibo_archive"


def log_syslog(message, level=syslog.LOG_INFO):
    syslog.openlog(ident="sensibo_logger", logoption=syslog.LOG_PID)
    syslog.syslog(level, message)
    syslog.closelog()


def load_config():
    if not os.path.exists(CONFIG_PATH):
        log_syslog(f"Missing {CONFIG_PATH}", syslog.LOG_ERR)
        raise FileNotFoundError(f"{CONFIG_PATH} not found")

    with open(CONFIG_PATH, "r") as f:
        cfg = json.load(f)

    required = ["sensibo_api_key", "influx_url", "influx_org", "influx_bucket", "influx_token"]
    missing = [k for k in required if not cfg.get(k)]
    if missing:
        log_syslog(f"Config missing fields: {','.join(missing)}", syslog.LOG_ERR)
        raise ValueError(f"Config missing fields: {missing}")

    return cfg


def load_cache():
    if not os.path.exists(CACHE_PATH):
        return []
    try:
        with open(CACHE_PATH, "r") as f:
            return json.load(f)
    except:
        log_syslog("Cache corrupted, resetting", syslog.LOG_WARNING)
        return []


def save_cache(data):
    with open(CACHE_PATH, "w") as f:
        json.dump(data, f, indent=2)


def archive_json(data):
    now = datetime.now(UTC)
    path = os.path.join(ARCHIVE_ROOT, f"{now.year}", f"{now.month:02d}", f"{now.day:02d}")
    os.makedirs(path, exist_ok=True)

    filename = os.path.join(path, f"{now.strftime('%Y%m%d_%H%M%S')}.json")

    with open(filename, "w") as f:
        json.dump(data, f, indent=2)

    # Git operations removed to prevent automatic commits during normal runs
    log_syslog(f"Archived data saved to {filename}")


def flush_cache(data, cfg):
    client = InfluxDBClient(
        url=cfg["influx_url"], token=cfg["influx_token"], org=cfg["influx_org"]
    )
    write_api = client.write_api(write_options=SYNCHRONOUS)

    remaining = []
    for entry in data:
        try:
            humidity_val = entry.get("humidity_pct", entry.get("humidity"))
            if humidity_val is not None:
                try:
                    humidity_val = float(humidity_val)
                except (TypeError, ValueError):
                    humidity_val = None

            temp_val = entry.get("temperature_c", entry.get("temperature"))
            if temp_val is not None:
                try:
                    temp_val = float(temp_val)
                except (TypeError, ValueError):
                    temp_val = None

            point = Point("sensibo") \
                .tag("device", entry["device"]) \
                .field("temperature_c", temp_val) \
                .field("humidity_pct", humidity_val) \
                .field("feelsLike", entry.get("feelsLike")) \
                .field("rssi", entry.get("rssi")) \
                .field("motion", entry.get("motion")) \
                .field("roomIsOccupied", entry.get("roomIsOccupied")) \
                .field("tvoc", entry.get("tvoc")) \
                .field("co2", entry.get("co2")) \
                .field("iaq", entry.get("iaq")) \
                .time(entry["timestamp"], WritePrecision.NS)

            write_api.write(bucket=cfg["influx_bucket"], org=cfg["influx_org"], record=point)
        except Exception as e:
            log_syslog(f"Failed to flush cached entry: {e}", syslog.LOG_WARNING)
            remaining.append(entry)

    save_cache(remaining)


def fetch_sensibo(cfg):
    url = f"https://home.sensibo.com/api/v2/users/me/pods?apiKey={cfg['sensibo_api_key']}&fields=measurements,acState,connectionStatus"
    r = requests.get(url, timeout=10)

    if r.status_code == 429:
        log_syslog("Rate limited by Sensibo API", syslog.LOG_WARNING)
        return None

    r.raise_for_status()
    return r.json()


def write_to_influx(parsed, cfg):
    client = InfluxDBClient(
        url=cfg["influx_url"], token=cfg["influx_token"], org=cfg["influx_org"]
    )
    write_api = client.write_api(write_options=SYNCHRONOUS)

    points = []

    for dev in parsed["result"]:
        dev_id = dev.get("id") or dev.get("podUid") or dev.get("macAddress") or dev.get("serial") or dev.get("name")
        if not dev_id:
            log_syslog(f"Device missing identifiable field, using fallback index", syslog.LOG_WARNING)
            dev_id = f"device_{parsed['result'].index(dev)}"
        meas = dev.get("measurements", {})

        timestamp = int(time.time() * 1e9)
        temperature = meas.get("temperature")
        humidity = meas.get("humidity")

        # Apply humidity correction based on Pimoroni Enviro+ formula
        # Reference: https://github.com/pimoroni/enviroplus-python/blob/master/library/enviroplus/humidity.py
        if humidity is not None and temperature is not None:
            corrected_humidity = humidity + (temperature - 25.0) * 0.05
            corrected_humidity = max(0.0, min(100.0, corrected_humidity))
        else:
            corrected_humidity = humidity

        entry = {
            "device": dev_id,
            "temperature_c": temperature,
            "humidity_pct": corrected_humidity,
            "feelsLike": meas.get("feelsLike"),
            "rssi": meas.get("rssi"),
            "motion": meas.get("motion"),
            "roomIsOccupied": meas.get("roomIsOccupied"),
            "tvoc": meas.get("tvoc"),
            "co2": meas.get("co2"),
            "iaq": meas.get("iaq"),
            "timestamp": timestamp,
        }

        point = Point("sensibo") \
            .tag("device", dev_id) \
            .field("temperature_c", entry.get("temperature_c")) \
            .field("humidity_pct", entry.get("humidity_pct")) \
            .field("feelsLike", entry.get("feelsLike")) \
            .field("rssi", entry.get("rssi")) \
            .field("motion", entry.get("motion")) \
            .field("roomIsOccupied", entry.get("roomIsOccupied")) \
            .field("tvoc", entry.get("tvoc")) \
            .field("co2", entry.get("co2")) \
            .field("iaq", entry.get("iaq")) \
            .time(timestamp, WritePrecision.NS)

        points.append((entry, point))

    try:
        for entry, point in points:
            write_api.write(bucket=cfg["influx_bucket"], org=cfg["influx_org"], record=point)
        return [entry for entry, _ in points]
    except Exception as e:
        log_syslog(f"InfluxDB write failed: {e}", syslog.LOG_ERR)
        return None


def main():
    try:
        cfg = load_config()
    except Exception as e:
        log_syslog(str(e), syslog.LOG_ERR)
        return

    cache = load_cache()
    if cache:
        flush_cache(cache, cfg)

    data = fetch_sensibo(cfg)
    if data is None:
        return

    try:
        archive_json(data)
    except Exception as e:
        log_syslog(f"Archiving failed: {e}", syslog.LOG_WARNING)

    written = write_to_influx(data, cfg)
    if written is None:
        log_syslog("InfluxDB write failed, caching data for retry", syslog.LOG_WARNING)
        cache.extend([
            {
                "device": dev.get("id") or dev.get("podUid"),
                "temperature_c": dev.get("measurements", {}).get("temperature"),
                "humidity_pct": dev.get("measurements", {}).get("humidity"),
                "timestamp": int(time.time() * 1e9),
            }
            for dev in data.get("result", [])
        ])
        save_cache(cache)
    else:
        log_syslog(f"Successfully wrote {len(written)} entries to InfluxDB")

    log_syslog("Run completed successfully")


if __name__ == "__main__":
    main()
