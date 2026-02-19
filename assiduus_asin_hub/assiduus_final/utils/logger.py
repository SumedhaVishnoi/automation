"""
utils/logger.py  —  Shared logger for ASIN Intelligence Hub
"""
import logging
import os
from logging.handlers import RotatingFileHandler

_BASE   = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(_BASE, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(LOG_DIR, "app.log")
LOG_FMT  = "%(asctime)s | %(levelname)-8s | %(name)-14s | %(message)s"
DATE_FMT = "%Y-%m-%d %H:%M:%S"

_done = False

def _setup():
    global _done
    if _done:
        return
    _done = True
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fmt  = logging.Formatter(LOG_FMT, datefmt=DATE_FMT)
    ch   = logging.StreamHandler()
    ch.setFormatter(fmt)
    root.addHandler(ch)
    fh = RotatingFileHandler(LOG_FILE, maxBytes=5*1024*1024, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)

def get_logger(name: str) -> logging.Logger:
    _setup()
    return logging.getLogger(name)
