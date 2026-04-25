"""
Data Converter: RBA Dataset → Authentication Schema
Converts Login Data Set for RBA CSV to compatible JSON format
"""

import pandas as pd
import numpy as np
import json
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import hashlib
import uuid

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class RBAConverter:
    """Convert RBA dataset to authentication event schema."""

    # RBA field mapping to our schema
    RBA_FIELD_MAPPING = {
        'Timestamp': 'timestamp',           # Unix timestamp or ISO 8601
        'SourceIP': 'source_ip',
        'UserId': 'username',
        'LoginSuccessful': 'login_result',  # true/false → success/failure
        'UserAgent': 'user_agent',
        'Country': 'country',
        'Region': 'region',
        'City': 'city',
        'DeviceType': 'device_type',
        'ASN': 'asn',
    }

    def __init__(self, rba_csv_path: str):
        """Initialize converter with RBA CSV path."""
        self.rba_csv_path = Path(rba_csv_path)
        self.df = None
        logger.info(f"RBAConverter initialized for {self.rba_csv_path}")

    def load_rba_csv(self) -> pd.DataFrame:
        """Load RBA CSV file."""
        logger.info(f"Loading RBA CSV: {self.rba_csv_path}")
        self.df = pd.read_csv(self.rba_csv_path, low_memory=False)
        logger.info(f"  Loaded: {len(self.df)} rows, {len(self.df.columns)} columns")
        logger.info(f"  Columns: {list(self.df.columns[:10])}")
        return self.df

    def validate_columns(self) -> bool:
        """Check if required columns exist (flexible matching)."""
        if self.df is None:
            raise ValueError("DataFrame not loaded")

        required_patterns = ['timestamp', 'ip', 'user', 'success', 'agent']
        found = []

        for col in self.df.columns:
            col_lower = col.lower()
            for pattern in required_patterns:
                if pattern in col_lower:
                    found.append(col)
                    break

        logger.info(f"Found {len(found)}/{len(required_patterns)} required field patterns")
        return len(found) >= 3  # At least timestamp, IP, user

    def convert_batch(self, sample_size: Optional[int] = None,
                     output_path: Optional[str] = None) -> List[Dict]:
        """
        Convert RBA batch to authentication events.

        Args:
            sample_size: Limit rows (None = all)
            output_path: Optional path to save JSON
        """
        if self.df is None:
            self.load_rba_csv()

        df = self.df.copy()

        # Sample if requested
        if sample_size:
            df = df.sample(n=min(sample_size, len(df)), random_state=42)
            logger.info(f"Sampled {len(df)} rows")

        events = []

        # Detect actual column names (case-insensitive)
        col_map = self._detect_columns(df.columns)

        for idx, row in df.iterrows():
            try:
                event = self._convert_row(row, col_map)
                if event:
                    events.append(event)
            except Exception as e:
                logger.warning(f"Skipping row {idx}: {e}")
                continue

            if (idx + 1) % 10000 == 0:
                logger.info(f"  Processed {idx + 1}/{len(df)} rows")

        logger.info(f"Converted {len(events)} valid events")

        # Save if path provided
        if output_path:
            self._save_jsonl(events, output_path)

        return events

    def _detect_columns(self, columns: List[str]) -> Dict[str, str]:
        """Auto-detect column names (case-insensitive)."""
        col_map = {}

        # Define detection patterns
        patterns = {
            'timestamp': ['timestamp', 'time', 'eventtime', 'datetime'],
            'source_ip': ['sourceip', 'src_ip', 'ip', 'ipaddress'],
            'username': ['userid', 'user', 'username', 'account', 'id'],
            'login_result': ['successful', 'success', 'result', 'status'],
            'user_agent': ['useragent', 'user_agent', 'agent'],
            'country': ['country', 'geo_country'],
            'city': ['city', 'geo_city'],
            'device_type': ['device', 'devicetype', 'device_type'],
            'asn': ['asn', 'autonomous_system'],
            'rtt_ms': ['roundtrip', 'round-trip', 'rtt', 'latency'],
        }

        # Build map of lowercase col names to actual names
        col_name_map = {col.lower(): col for col in columns}

        # Match patterns (pattern must be contained in column name, not exact match)
        for field, patterns_list in patterns.items():
            for col_lower, col_actual in col_name_map.items():
                for pattern in patterns_list:
                    if pattern in col_lower:
                        col_map[field] = col_actual
                        break
                if field in col_map:
                    break

        logger.info(f"Detected columns: {col_map}")
        logger.info(f"  Input columns: {list(columns)}")
        return col_map

    def _convert_row(self, row: pd.Series, col_map: Dict[str, str]) -> Optional[Dict]:
        """Convert single RBA row to authentication event."""

        # Required fields
        timestamp = self._parse_timestamp(row.get(col_map.get('timestamp')))
        if not timestamp:
            return None

        source_ip = str(row.get(col_map.get('source_ip'), '')).strip()
        if not source_ip or source_ip == 'nan':
            return None

        username = str(row.get(col_map.get('username'), '')).strip()
        if not username or username == 'nan':
            username = f"user_{hashlib.md5(source_ip.encode()).hexdigest()[:8]}"

        # Login result
        success_val = row.get(col_map.get('login_result'))
        if isinstance(success_val, bool):
            login_result = 'success' if success_val else 'failure'
        else:
            success_str = str(success_val).lower()
            login_result = 'success' if 'true' in success_str or success_str == '1' else 'failure'

        # Optional fields
        user_agent = str(row.get(col_map.get('user_agent'), 'Mozilla/5.0')).strip()
        country = str(row.get(col_map.get('country'), '')).strip()
        city = str(row.get(col_map.get('city'), '')).strip()
        device_type = str(row.get(col_map.get('device_type'), 'unknown')).strip()
        asn = str(row.get(col_map.get('asn'), '')).strip()

        # Round-Trip Time (latency)
        rtt_val = row.get(col_map.get('rtt_ms'))
        rtt_ms = None
        if rtt_val is not None and not (isinstance(rtt_val, float) and pd.isna(rtt_val)):
            try:
                rtt_ms = float(rtt_val)
            except:
                pass

        # Synthesized fields
        status_code = 200 if login_result == 'success' else 401
        session_id = self._generate_session_id(username, timestamp)
        request_id = str(uuid.uuid4())

        # Build event
        event = {
            'timestamp': timestamp,
            'source_ip': source_ip,
            'username': username.lower(),
            'login_result': login_result,
            'http_method': 'POST',
            'path': '/oauth/token',
            'status_code': status_code,
            'user_agent': user_agent,
            'session_id': session_id,
            'request_id': request_id,
        }

        # Add optional fields if present
        if country and country != 'nan':
            event['country'] = country
        if city and city != 'nan':
            event['city'] = city
        if device_type and device_type != 'nan':
            event['device_type'] = device_type
        if asn and asn != 'nan':
            event['asn'] = asn
        if rtt_ms is not None:
            event['rtt_ms'] = rtt_ms

        return event

    def _parse_timestamp(self, ts) -> Optional[str]:
        """Parse timestamp to ISO 8601."""
        if ts is None or (isinstance(ts, float) and pd.isna(ts)):
            return None

        ts_str = str(ts).strip()

        try:
            # Try Unix timestamp (seconds or milliseconds)
            ts_float = float(ts_str)
            if ts_float > 1e10:  # Milliseconds
                ts_float /= 1000
            dt = datetime.utcfromtimestamp(ts_float)
            return dt.isoformat() + 'Z'
        except:
            pass

        try:
            # Try ISO format
            if 'T' in ts_str or '-' in ts_str:
                dt = pd.to_datetime(ts_str)
                return dt.isoformat() + 'Z'
        except:
            pass

        return None

    def _generate_session_id(self, username: str, timestamp: str) -> str:
        """Generate deterministic session ID."""
        combined = f"{username}:{timestamp}"
        hash_obj = hashlib.md5(combined.encode())
        return f"sess_{hash_obj.hexdigest()[:12]}"

    def _save_jsonl(self, events: List[Dict], output_path: str):
        """Save events as JSON lines."""
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        with open(output_file, 'w') as f:
            for event in events:
                f.write(json.dumps(event) + '\n')

        logger.info(f"Saved {len(events)} events to {output_path}")

    def _save_json_batch(self, events: List[Dict], output_path: str):
        """Save events as JSON batch."""
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)

        batch = {
            'training_metadata': {
                'dataset': 'Login Data Set for RBA',
                'source': 'Real SSO service, Norwegian universities',
                'total_records': len(events),
                'period': self._get_period(events),
                'normal_ratio': self._compute_ratio(events, 'success'),
                'anomaly_ratio': self._compute_ratio(events, 'failure'),
            },
            'events': events
        }

        with open(output_file, 'w') as f:
            json.dump(batch, f, indent=2)

        logger.info(f"Saved batch of {len(events)} events to {output_path}")

    def _get_period(self, events: List[Dict]) -> str:
        """Get date range from events."""
        if not events:
            return "unknown"
        timestamps = [e['timestamp'] for e in events]
        timestamps.sort()
        return f"{timestamps[0]} to {timestamps[-1]}"

    def _compute_ratio(self, events: List[Dict], status: str) -> float:
        """Compute ratio of events with given status."""
        if not events:
            return 0.0
        count = sum(1 for e in events if e['login_result'] == status)
        return count / len(events)


# ============================================================================
# MAIN: CLI USAGE
# ============================================================================

def main():
    """Command-line interface for data conversion."""

    import argparse

    parser = argparse.ArgumentParser(
        description='Convert RBA dataset to authentication event schema'
    )
    parser.add_argument('csv_path', help='Path to RBA CSV file')
    parser.add_argument('--output', '-o', help='Output JSON file path', required=True)
    parser.add_argument('--sample', '-s', type=int, help='Sample N rows (default: all)')
    parser.add_argument('--format', '-f', choices=['jsonl', 'json'], default='jsonl',
                       help='Output format (default: jsonl)')

    args = parser.parse_args()

    # Convert
    converter = RBAConverter(args.csv_path)
    converter.load_rba_csv()
    converter.validate_columns()

    events = converter.convert_batch(sample_size=args.sample)

    # Save
    if args.format == 'jsonl':
        converter._save_jsonl(events, args.output)
    else:
        converter._save_json_batch(events, args.output)

    print(f"\n✅ Conversion complete!")
    print(f"   Input: {args.csv_path}")
    print(f"   Output: {args.output}")
    print(f"   Events: {len(events)}")


if __name__ == '__main__':
    # Example usage (uncomment to test with actual data)
    # converter = RBAConverter('./data/dataverse_files/eclog_1day.csv')
    # converter.load_rba_csv()
    # events = converter.convert_batch(sample_size=1000, output_path='./data/events.jsonl')

    main()
