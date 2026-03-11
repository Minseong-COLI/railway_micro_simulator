import os
import re
import csv
from collections import defaultdict

# Define paths
# Assuming the script is run from the project root
SIMULATOR_ROOT = os.getcwd()
INPUT_FILE = os.path.join(SIMULATOR_ROOT, "ref/physics_src/emul_20250306_manual.txt")
OUTPUT_DIR = os.path.join(SIMULATOR_ROOT, "rawdata/actual_history/2025-03-06")

def parse_line(line):
    """Parses a single line from the manual.txt file."""
    try:
        # Use regex to find all KEY='VALUE' pairs
        pairs = re.findall(r"(\w+)='([^']*)'", line)
        return {key: value for key, value in pairs}
    except Exception:
        return None

def main():
    """
    Parses the raw actual history file and splits it into
    per-train CSV files required by the application.
    """
    if not os.path.exists(INPUT_FILE):
        print(f"Error: Input file not found at {INPUT_FILE}")
        return

    # Group records by train number
    train_data = defaultdict(list)
    print(f"Reading and parsing {INPUT_FILE}...")
    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            
            parsed = parse_line(line)
            if parsed and 'TRN_NO' in parsed and 'CRT_DT' in parsed and 'LNCR_NM' in parsed:
                trn_no = parsed['TRN_NO']
                # The app's loader needs CRT_DT and LNCR_NM
                record = {
                    "CRT_DT": parsed['CRT_DT'],
                    "LNCR_NM": parsed['LNCR_NM']
                }
                train_data[trn_no].append(record)

    print(f"Found data for {len(train_data)} trains.")

    # Create output directory
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    print(f"Writing CSV files to {OUTPUT_DIR}...")

    # Write per-train CSV files
    for trn_no, records in train_data.items():
        if not records:
            continue
        
        output_path = os.path.join(OUTPUT_DIR, f"{trn_no}.csv")
        try:
            with open(output_path, "w", newline="", encoding="utf-8") as f:
                # The loader uses DictReader, so headers are essential.
                writer = csv.DictWriter(f, fieldnames=["CRT_DT", "LNCR_NM"])
                writer.writeheader()
                writer.writerows(records)
            print(f"  - Wrote {len(records)} records for train {trn_no} to {output_path}")
        except IOError as e:
            print(f"  - Error writing file for train {trn_no}: {e}")

    print("Preprocessing complete.")

if __name__ == "__main__":
    main()
