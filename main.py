#!/usr/bin/env python3
import json
import argparse
import hashlib
from pathlib import Path
import sys
import os
from datetime import datetime

# -----------------------------
# ANSI Colors
# -----------------------------
class Colors:
    GREEN = "\033[92m"
    RED = "\033[91m"
    YELLOW = "\033[93m"
    CYAN = "\033[96m"
    RESET = "\033[0m"

# -----------------------------
# Windows UTF-8 fix
# -----------------------------
def setup_terminal():
    if sys.platform == "win32":
        os.system("chcp 65001 > nul")

# -----------------------------
# Config Loader
# -----------------------------
def load_config(path="config.json"):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"{Colors.RED}Config error: {e}{Colors.RESET}")
        sys.exit(1)

# -----------------------------
# CLI Args
# -----------------------------
def parse_args():
    parser = argparse.ArgumentParser(
        description="Convert .torrent files to magnet list",
        add_help=False
    )
    parser.add_argument("-d", "--dir", help="Directory to scan")
    parser.add_argument("-o", "--output", help="Output file (overrides auto-naming)")
    parser.add_argument("-v", "--verbose", action="store_true", help="Verbose output")
    parser.add_argument("-h", "--help", action="help", help="Show this help message and exit")
    return parser.parse_args()

# -----------------------------
# Safe text normalization
# -----------------------------
def safe_text(text: str) -> str:
    return text.encode("utf-8", errors="replace").decode("utf-8")

# -----------------------------
# Minimal bencode decoder
# -----------------------------
def bdecode(data):
    def decode(index):
        if data[index:index+1] == b'i':
            end = data.index(b'e', index)
            return int(data[index+1:end]), end+1

        elif data[index:index+1] == b'l':
            lst, index = [], index+1
            while data[index:index+1] != b'e':
                val, index = decode(index)
                lst.append(val)
            return lst, index+1

        elif data[index:index+1] == b'd':
            dct, index = {}, index+1
            while data[index:index+1] != b'e':
                key, index = decode(index)
                val, index = decode(index)
                dct[key] = val
            return dct, index+1

        elif data[index:index+1].isdigit():
            colon = data.index(b':', index)
            length = int(data[index:colon])
            start = colon + 1
            return data[start:start+length], start+length

        else:
            raise ValueError("Invalid bencode")

    result, _ = decode(0)
    return result

# -----------------------------
# Bencode encoder (for hashing)
# -----------------------------
def bencode(obj):
    if isinstance(obj, int):
        return b'i' + str(obj).encode() + b'e'

    elif isinstance(obj, bytes):
        return str(len(obj)).encode() + b':' + obj

    elif isinstance(obj, list):
        return b'l' + b''.join(bencode(i) for i in obj) + b'e'

    elif isinstance(obj, dict):
        items = sorted(obj.items())
        return b'd' + b''.join(bencode(k) + bencode(v) for k, v in items) + b'e'

    else:
        raise TypeError("Unsupported type")

# -----------------------------
# Extract magnet + name
# -----------------------------
def extract_torrent_info(file_path):
    with open(file_path, "rb") as f:
        raw = f.read()

    decoded = bdecode(raw)
    info = decoded[b'info']

    info_bencoded = bencode(info)
    infohash = hashlib.sha1(info_bencoded).hexdigest()

    name = info.get(b'name', b'UNKNOWN').decode(errors="ignore")
    name = safe_text(name)

    magnet = f"magnet:?xt=urn:btih:{infohash}&dn={name}"
    return magnet, name

# -----------------------------
# Process files
# -----------------------------
def process(directory, extension, verbose=False):
    directory = Path(directory)

    if not directory.exists():
        print(f"{Colors.RED}Directory not found: {directory}{Colors.RESET}")
        sys.exit(1)

    files = list(directory.rglob(f"*{extension}"))

    if verbose:
        print(f"{Colors.CYAN}Found {len(files)} torrent files{Colors.RESET}")

    results = []

    for file in files:
        try:
            magnet, name = extract_torrent_info(file)
            results.append(f"{magnet}")

            if verbose:
                print(f"{Colors.GREEN}OK{Colors.RESET} {file}")

        except Exception as e:
            if verbose:
                print(f"{Colors.YELLOW}SKIP{Colors.RESET} {file} ({e})")

    return results

# -----------------------------
# Save output (UTF-8 safe)
# -----------------------------
def save(data, output=None):
    # Auto-generate filename if not provided
    if not output:
        count = len(data)
        date_str = datetime.now().strftime("%d-%B-%Y")  # Day-FullMonth-Year
        # Example: 42x-MagnetList_21-April-2026.txt
        output = f"{count}x-MagnetList_{date_str}.txt"

    try:
        with open(output, "w", encoding="utf-8", errors="replace") as f:
            f.write("\n".join(data))
        print(f"{Colors.GREEN}Saved:{Colors.RESET} {output}")
    except Exception as e:
        print(f"{Colors.RED}Write error: {e}{Colors.RESET}")

# -----------------------------
# Main
# -----------------------------
def main():
    setup_terminal()
    args = parse_args()
    cfg = load_config()

    directory = args.dir or cfg["search_directory"]
    extension = cfg.get("extension", ".torrent")

    data = process(directory, extension, args.verbose)

    if not data:
        print(f"{Colors.YELLOW}No torrent files found{Colors.RESET}")
        return

    # Pass custom output if provided, else auto-name
    save(data, args.output)

if __name__ == "__main__":
    main()