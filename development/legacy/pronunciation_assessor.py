import pandas as pd

def load_and_parse_logs(file_path, file_type):
    """
    Load and parse log files with robust fallback mechanisms.
    """
    try:
        if file_type == "csv":
            df = pd.read_csv(file_path)
        elif file_type == "jsonl":
            try:
                df = pd.read_json(file_path, lines=True)
            except ValueError:
                df = pd.read_json(file_path)
        elif file_type == "json":
            df = pd.read_json(file_path)
        elif file_type in ["txt", "log"]:
            with open(file_path, 'r', encoding='utf-8') as f:
                lines = [line.strip() for line in f if line.strip()]
            df = pd.DataFrame({
                'line_number': range(1, len(lines) + 1),
                'raw_log': lines
            })
        else:
            raise ValueError(f"File type '{file_type}' is not supported.")
        
        # Data Cleaning Steps
        required_columns = [col for col in ['timestamp', 'event_id', 'raw_log', 'severity'] if col in df.columns]
        if required_columns:
            df = df.dropna(subset=required_columns)
        
        # Sort by timestamp if the column exists
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
            df = df.sort_values(by='timestamp').reset_index(drop=True)
            
        return df
        
    except Exception as e:
        raise Exception(f"Failed to process {file_type} file: {str(e)}")


def filter_and_prepare_logs(df, max_rows=15):
    """
    Filter logs by severity and prepare data for AI analysis.
    Priority: CRITICAL > HIGH > MEDIUM > LOW
    """
    if 'severity' in df.columns:
        filtered_df = df[df['severity'].str.upper().isin(['CRITICAL', 'HIGH'])]
        if len(filtered_df) < 10:
            filtered_df = df[df['severity'].str.upper().isin(['CRITICAL', 'HIGH', 'MEDIUM'])]
        if len(filtered_df) == 0:
            filtered_df = df
    else:
        filtered_df = df
    
    # Select only forensic-relevant columns to reduce token usage
    forensic_columns = ['timestamp', 'event_id', 'event_type', 'severity', 'source', 'raw_log']
    available_columns = [col for col in forensic_columns if col in filtered_df.columns]
    
    if available_columns:
        filtered_df = filtered_df[available_columns]
    
    return filtered_df.head(max_rows).reset_index(drop=True)


def format_logs_for_ai(df):
    """
    Format DataFrame into raw log lines to force AI to analyze instead of summarizing.
    """
    cols_to_keep = ['timestamp', 'event_type', 'severity', 'raw_log']
    available_cols = [c for c in cols_to_keep if c in df.columns]
    df_clean = df[available_cols]

    text_logs = ""
    for index, row in df_clean.iterrows():
        # Format like raw log stream
        ts = row.get('timestamp', 'N/A')
        etype = row.get('event_type', 'N/A')
        sev = row.get('severity', 'N/A')
        raw = row.get('raw_log', 'N/A')
        
        text_logs += f"[{ts}] {etype.upper()} | {sev.upper()} | {raw}\n"
    
    return text_logs


def get_log_statistics(df):
    """
    Generate statistics from the loaded logs for dashboard visualization (Pie/Bar charts).
    """
    stats = {
        'total_logs': len(df),
        'severity_distribution': {},
        'event_type_distribution': {},
        'time_range': {}
    }
    
    if 'severity' in df.columns:
        stats['severity_distribution'] = df['severity'].value_counts().to_dict()
    if 'event_type' in df.columns:
        stats['event_type_distribution'] = df['event_type'].value_counts().to_dict()
    if 'timestamp' in df.columns:
        stats['time_range'] = {
            'start': str(df['timestamp'].min()),
            'end': str(df['timestamp'].max())
        }
    
    return stats

def select_logs_for_ai(df, max_logs=15):
    """
    Smart log selection for AI analysis:
    - Prioritize critical/high severity logs
    - Include first/last logs for timeline context
    - Random sample of medium/low for pattern detection
    - Max 15 logs total for efficiency
    """
    if df is None or len(df) == 0:
        return df
    
    SEVERITY_CANDIDATE_COLS = ['severity', 'severity_level', 'level', 'priority', 'risk_level', 'risk']
    sev_col = next((c for c in SEVERITY_CANDIDATE_COLS if c in df.columns), None)
    
    selected_indices = set()
    
    # Priority 1: Critical & High severity (always include)
    if sev_col:
        df_sorted = df.copy()
        df_sorted[sev_col] = df_sorted[sev_col].astype(str).str.lower()
        
        critical_mask = df_sorted[sev_col].isin(['critical', 'emergency', 'high'])
        critical_logs = df_sorted[critical_mask]
        
        if len(critical_logs) > 0:
            selected_indices.update(critical_logs.index[:10])  # Max 10 critical
    
    # Priority 2: First & last logs (timeline context)
    if len(df) > 0:
        selected_indices.add(df.index[0])
        selected_indices.add(df.index[-1])
        if len(df) > 2:
            selected_indices.add(df.index[1])
            selected_indices.add(df.index[-2])
    
    # Priority 3: Random sample of remaining logs
    remaining_indices = set(df.index) - selected_indices
    if len(remaining_indices) > 0:
        remaining_count = max_logs - len(selected_indices)
        if remaining_count > 0:
            sample_size = min(remaining_count, len(remaining_indices))
            sampled = pd.Series(list(remaining_indices)).sample(n=sample_size, random_state=42)
            selected_indices.update(sampled.tolist())
    
    # Return selected logs in original order
    selected_df = df.loc[list(selected_indices)].sort_index()
    
    print(f"[LOG SELECT] Selected {len(selected_df)} logs from {len(df)} total (critical: {len(critical_logs) if sev_col else 'N/A'})", flush=True)
    
    return selected_df