import pandas as pd
import re
import math
from datetime import datetime

# Define cleaning functions
def clean_email(email):
    if pd.isna(email) or not isinstance(email, str):
        return None
    cleaned = email.lower().strip()
    return cleaned if cleaned else None

def clean_phone(phone):
    if pd.isna(phone):
        return None
    phone_str = str(phone)
    # Remove non-digits
    cleaned = re.sub(r'\D', '', phone_str)
    # Remove leading country codes if it leaves 10 digits
    if cleaned.startswith('0') and len(cleaned) == 11:
        cleaned = cleaned[1:]
    elif cleaned.startswith('91') and len(cleaned) == 12:
        cleaned = cleaned[2:]
    return cleaned if len(cleaned) >= 10 else None

def clean_name(name):
    if pd.isna(name) or not isinstance(name, str):
        return None
    return name.title().strip()

def clean_city(city):
    if pd.isna(city) or not isinstance(city, str):
        return None
    return city.title().strip()

def clean_ctc(ctc):
    if pd.isna(ctc):
        return None
    try:
        val = float(str(ctc).replace(',', ''))
        if val < 100: # Assuming it's in Lakhs (e.g., 4.2)
            val *= 100000
        return round(val, 2)
    except ValueError:
        return None

def clean_rate(rate_str):
    if pd.isna(rate_str) or not isinstance(rate_str, str):
        return None, None
    rate_str = rate_str.lower().strip()
    # Extract number
    num_match = re.search(r'([\d\.]+)', rate_str)
    if not num_match:
        return None, None
    
    val = float(num_match.group(1))
    if 'k' in rate_str:
        val *= 1000
    
    if 'month' in rate_str or 'mo' in rate_str:
        return val, 'Monthly'
    elif 'hr' in rate_str or 'hour' in rate_str:
        return val, 'Hourly'
    return val, 'Unknown'

def clean_boolean(val):
    if pd.isna(val):
        return None
    val_str = str(val).lower().strip()
    if val_str in ['y', 'yes', 'true', '1']:
        return True
    elif val_str in ['n', 'no', 'false', '0']:
        return False
    return None

def clean_skills(skills_str):
    if pd.isna(skills_str) or not isinstance(skills_str, str):
        return set()
    skills = [s.strip().lower() for s in skills_str.split(',')]
    return set(s for s in skills if s)

def parse_date(date_str):
    if pd.isna(date_str) or not isinstance(date_str, str):
        return None
    # common formats: 24-07-2026, 2026-08-08, 7 Jul 2026, 07/13/2026
    formats = ['%d-%m-%Y', '%Y-%m-%d', '%d %b %Y', '%m/%d/%Y']
    for fmt in formats:
        try:
            return datetime.strptime(date_str.strip(), fmt).strftime('%Y-%m-%d')
        except ValueError:
            pass
    return None

def main():
    print("Loading datasets...")
    df1 = pd.read_csv('data/source1_naukri_applicants.csv')
    df2 = pd.read_csv('data/source2_gig_workers.csv')
    df3 = pd.read_csv('data/source3_cbnexus_contacts.csv')

    records = []
    
    # Process df1
    for _, row in df1.iterrows():
        records.append({
            'source': 'naukri',
            'email': clean_email(row.get('Email')),
            'phone': clean_phone(row.get('Phone')),
            'full_name': clean_name(row.get('Full Name')),
            'city': clean_city(row.get('City')),
            'experience_years': row.get('Experience (Years)'),
            'current_ctc': clean_ctc(row.get('Current CTC')),
            'applied_date': parse_date(row.get('Applied Date')),
            'skills': clean_skills(row.get('Skills'))
        })

    # Process df2
    for _, row in df2.iterrows():
        rate_val, rate_type = clean_rate(row.get('rate'))
        records.append({
            'source': 'gig',
            'email': clean_email(row.get('email_id')),
            'full_name': clean_name(row.get('worker_name')),
            'city': clean_city(row.get('location')),
            'rate_value': rate_val,
            'rate_type': rate_type,
            'status': clean_name(row.get('status')),
            'skills': clean_skills(row.get('skill_tags'))
        })

    # Process df3
    for _, row in df3.iterrows():
        records.append({
            'source': 'cbnexus',
            'phone': clean_phone(row.get('Phone Number')),
            'full_name': clean_name(row.get('Name')),
            'city': clean_city(row.get('City')),
            'is_verified': clean_boolean(row.get('Verified')),
            'projects_completed': row.get('Projects Completed')
        })

    # Graph-based matching (Connected Components)
    print("Matching records...")
    email_to_indices = {}
    phone_to_indices = {}
    
    for i, r in enumerate(records):
        email = r.get('email')
        if email:
            email_to_indices.setdefault(email, []).append(i)
        
        phone = r.get('phone')
        if phone:
            phone_to_indices.setdefault(phone, []).append(i)

    # Build adjacency list
    adj = {i: set() for i in range(len(records))}
    for indices in email_to_indices.values():
        for idx1 in indices:
            for idx2 in indices:
                adj[idx1].add(idx2)
                
    for indices in phone_to_indices.values():
        for idx1 in indices:
            for idx2 in indices:
                adj[idx1].add(idx2)

    # Find connected components (each component is one person)
    visited = set()
    components = []
    for i in range(len(records)):
        if i not in visited:
            comp = []
            stack = [i]
            while stack:
                curr = stack.pop()
                if curr not in visited:
                    visited.add(curr)
                    comp.append(curr)
                    stack.extend(adj[curr] - visited)
            components.append(comp)

    print(f"Found {len(components)} unique individuals from {len(records)} total records.")

    # Merge records
    merged_data = []
    for comp in components:
        merged_record = {
            'full_name': None,
            'email': None,
            'phone': None,
            'city': None,
            'experience_years': None,
            'current_ctc': None,
            'rate_value': None,
            'rate_type': None,
            'status': None,
            'is_verified': None,
            'projects_completed': None,
            'applied_date': None,
            'skills': set()
        }
        
        for idx in comp:
            r = records[idx]
            for key in merged_record.keys():
                if key == 'skills':
                    merged_record['skills'].update(r.get('skills', set()))
                elif r.get(key) is not None and pd.notna(r.get(key)):
                    if key == 'full_name' and merged_record['full_name']:
                        if len(str(r[key])) > len(str(merged_record['full_name'])):
                            merged_record['full_name'] = r[key]
                    else:
                        merged_record[key] = r[key]
        
        merged_record['skills'] = ', '.join(sorted(list(merged_record['skills'])))
        merged_data.append(merged_record)

    df_merged = pd.DataFrame(merged_data)
    df_merged.to_csv('merged_data.csv', index=False)
    print("Wrote merged_data.csv")

    sql_statements = [
        "CREATE TABLE IF NOT EXISTS candidates (",
        "    id INT AUTO_INCREMENT PRIMARY KEY,",
        "    full_name VARCHAR(255),",
        "    email VARCHAR(255) UNIQUE,",
        "    phone VARCHAR(20) UNIQUE,",
        "    city VARCHAR(100),",
        "    experience_years FLOAT,",
        "    current_ctc DECIMAL(10, 2),",
        "    rate_value DECIMAL(10, 2),",
        "    rate_type VARCHAR(20),",
        "    status VARCHAR(50),",
        "    is_verified BOOLEAN,",
        "    projects_completed INT,",
        "    applied_date DATE,",
        "    skills TEXT",
        ");",
        ""
    ]
    
    for _, row in df_merged.iterrows():
        cols = []
        vals = []
        for col in df_merged.columns:
            val = row[col]
            if pd.isna(val) or val == '' or val is None:
                continue
            cols.append(col)
            if isinstance(val, str):
                val_esc = val.replace("'", "''")
                vals.append(f"'{val_esc}'")
            elif isinstance(val, bool):
                vals.append('TRUE' if val else 'FALSE')
            else:
                vals.append(str(val))
        
        if cols:
            sql = f"INSERT INTO candidates ({', '.join(cols)}) VALUES ({', '.join(vals)});"
            sql_statements.append(sql)

    with open('merged_database.sql', 'w') as f:
        f.write('\n'.join(sql_statements))
    print("Wrote merged_database.sql")

if __name__ == '__main__':
    main()
