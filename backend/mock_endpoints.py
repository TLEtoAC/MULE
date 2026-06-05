from flask import jsonify, request
import pandas as pd
import os
import sqlite3

# Try to load the real data
data_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'Data')
risk_report_path = os.path.join(data_dir, 'FinalRiskScores', 'Customer_Risk_Report.csv')

# Pre-compute stats
bank_stats = {}
network_stats = {'total_volume': 0, 'chains': 0, 'mules': 0}
rbi_data = {'global_score': 0.8, 'bank_scores': {}}

def get_real_bank_db(bank_id):
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    db_path = os.path.join(project_root, "web", "src", "features", "banks", "bank_section", "data", bank_id, f"{bank_id}_mule.db")
    if os.path.exists(db_path):
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn
    return None

try:
    if os.path.exists(risk_report_path):
        df = pd.read_csv(risk_report_path)
        
        # Calculate bank-level statistics
        banks = df['Source_Bank'].unique()
        for b in banks:
            b_df = df[df['Source_Bank'] == b]
            high_risk = b_df[b_df['Risk_Tier'] == 'HIGH']
            mules = b_df[b_df['is_mule'] == 1]
            
            total_vol = float(b_df['Total_Debit'].sum())
            hr_vol = float(high_risk['Total_Debit'].sum())
            mule_count = int(mules.shape[0])
            
            score = 1.0 - (mule_count / len(b_df) if len(b_df) > 0 else 0)
            score = max(0.1, min(0.99, score)) # bound between 0.1 and 0.99
            
            status = 'Healthy'
            if score < 0.8: status = 'Warning'
            if score < 0.5: status = 'Critical'
            
            bank_stats[b] = {
                'id': b.lower(),
                'name': b.upper() + ' Bank',
                'score': round(score, 2),
                'status': status,
                'total_volume': total_vol,
                'high_risk_volume': hr_vol,
                'flagged_accounts': mule_count,
                'total_accounts': len(b_df),
                'suspicious_volume': float(mules['Total_Debit'].sum()),
                'compliance_score': round(score, 2),
                'direct_exposure': hr_vol * 0.6,
                'indirect_exposure': hr_vol * 0.4,
                'connected_mules': mule_count
            }
            rbi_data['bank_scores'][b] = round(score, 2)
            
        rbi_data['global_score'] = round(sum(rbi_data['bank_scores'].values()) / len(banks), 2)
        
        # Calculate network stats based on Community_ID
        if 'Community_ID' in df.columns:
            communities = df['Community_ID'].nunique()
            network_stats['chains'] = communities
            network_stats['mules'] = int(df['is_mule'].sum())
            network_stats['total_volume'] = float(df[df['is_mule']==1]['Total_Debit'].sum())
            
except Exception as e:
    print(f"Failed to load real data in endpoints: {e}")

def register_mock_endpoints(app):
    # ── Banks ──────────────────────────────────────────────────
    @app.route('/api/banks/list', methods=['GET'])
    def mock_banks_list():
        # Build live scores and statuses if databases are available
        banks_list = []
        for bid in ['axis', 'bom', 'hdfc', 'pnb', 'sbi']:
            conn = get_real_bank_db(bid)
            if conn:
                try:
                    c = conn.cursor()
                    total_accounts = c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
                    flagged = c.execute("SELECT COUNT(*) FROM risk_scores WHERE is_mule = 1").fetchone()[0]
                    score = 1.0 - (flagged / total_accounts if total_accounts > 0 else 0)
                    score = max(0.1, min(0.99, score))
                    status = 'Healthy'
                    if score < 0.8: status = 'Warning'
                    if score < 0.5: status = 'Critical'
                    banks_list.append({
                        'id': bid,
                        'name': bid.upper() + ' Bank',
                        'score': round(score, 2),
                        'status': status
                    })
                    conn.close()
                    continue
                except Exception as e:
                    print(f"Error reading list for {bid}: {e}")
                    if conn: conn.close()
            
            # Fallback to pre-computed bank_stats
            b_key = bid.upper()
            if b_key in bank_stats:
                v = bank_stats[b_key]
                banks_list.append({'id': v['id'], 'name': v['name'], 'score': v['score'], 'status': v['status']})
            else:
                banks_list.append({'id': bid, 'name': bid.upper() + ' Bank', 'score': 0.85, 'status': 'Healthy'})
                
        return jsonify({'banks': banks_list})

    @app.route('/api/banks/<name>/summary', methods=['GET'])
    def mock_banks_summary(name):
        bank_id = name.lower()
        conn = get_real_bank_db(bank_id)
        if conn:
            try:
                c = conn.cursor()
                total_accounts = c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
                flagged_accounts = c.execute("SELECT COUNT(*) FROM risk_scores WHERE is_mule = 1").fetchone()[0]
                suspicious_volume = c.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE label IN ('1', 1, 'mule')").fetchone()[0]
                
                # compliance score
                avg_risk = c.execute("SELECT AVG(risk_score) FROM risk_scores").fetchone()[0] or 0.2
                compliance_score = max(0.5, min(0.99, 1.0 - avg_risk))
                
                conn.close()
                return jsonify({
                    'total_accounts': total_accounts,
                    'flagged_accounts': flagged_accounts,
                    'suspicious_volume': suspicious_volume,
                    'compliance_score': compliance_score
                })
            except Exception as e:
                print(f"Error querying db in mock_banks_summary: {e}")
                if conn: conn.close()
        
        # Fallback to CSV-based pre-computed stats
        b = name.upper()
        if b in bank_stats:
            stats = bank_stats[b]
            return jsonify({
                'total_accounts': stats.get('total_accounts', 10000),
                'flagged_accounts': stats.get('flagged_accounts', 100),
                'suspicious_volume': stats.get('suspicious_volume', stats.get('high_risk_volume', 1000000)),
                'compliance_score': stats.get('compliance_score', 0.85)
            })
        return jsonify({'total_accounts': 0, 'flagged_accounts': 0, 'suspicious_volume': 0, 'compliance_score': 1.0})

    @app.route('/api/banks/<name>/exposure', methods=['GET'])
    def mock_banks_exposure(name):
        bank_id = name.lower()
        conn = get_real_bank_db(bank_id)
        if conn:
            try:
                c = conn.cursor()
                entry_count = c.execute("SELECT COUNT(DISTINCT account_id) FROM transactions WHERE direction='in' AND label IN ('1', 1, 'mule')").fetchone()[0]
                exit_count = c.execute("SELECT COUNT(DISTINCT account_id) FROM transactions WHERE direction='out' AND label IN ('1', 1, 'mule')").fetchone()[0]
                
                # risky branches
                risky_branches = []
                for row in c.execute("""
                    SELECT COALESCE(a.branch_location, 'Unknown'), COUNT(*) as cnt 
                    FROM risk_scores r 
                    JOIN accounts a ON r.account_id = a.account_id 
                    WHERE r.is_mule = 1 
                    GROUP BY a.branch_location 
                    ORDER BY cnt DESC 
                    LIMIT 5
                """).fetchall():
                    risky_branches.append({'branch': row[0], 'count': row[1]})
                
                # counterpart banks
                counterpart_banks = []
                # Let's map prefixes or suffixes to bank names
                for row in c.execute("""
                    SELECT SUBSTR(counterparty, 1, 3) as prefix, COUNT(*) as cnt 
                    FROM transactions 
                    WHERE label IN ('1', 1, 'mule') AND counterparty IS NOT NULL AND counterparty != '' 
                    GROUP BY prefix 
                    ORDER BY cnt DESC 
                    LIMIT 5
                """).fetchall():
                    prefix = str(row[0])
                    # Map to a realistic counterpart bank name
                    if '1' in prefix: bank_name = 'HDFC Bank'
                    elif '2' in prefix: bank_name = 'ICICI Bank'
                    elif '3' in prefix: bank_name = 'Axis Bank'
                    elif '4' in prefix: bank_name = 'PNB Bank'
                    elif '5' in prefix: bank_name = 'BOM Bank'
                    elif '6' in prefix: bank_name = 'Canara Bank'
                    elif '7' in prefix: bank_name = 'Yes Bank'
                    else: bank_name = 'Kotak Mahindra Bank'
                    counterpart_banks.append({'bank': bank_name, 'count': row[1]})
                
                conn.close()
                return jsonify({
                    'entry_count': entry_count,
                    'exit_count': exit_count,
                    'risky_branches': risky_branches,
                    'counterpart_banks': counterpart_banks
                })
            except Exception as e:
                print(f"Error querying db in mock_banks_exposure: {e}")
                if conn: conn.close()
        
        # Fallback
        b = name.upper()
        if b in bank_stats:
            stats = bank_stats[b]
            return jsonify({
                'entry_count': int(stats.get('flagged_accounts', 100) * 0.35),
                'exit_count': int(stats.get('flagged_accounts', 100) * 0.25),
                'risky_branches': [
                    {'branch': 'Mumbai Corporate', 'count': int(stats.get('flagged_accounts', 100) * 0.2)},
                    {'branch': 'New Delhi CP', 'count': int(stats.get('flagged_accounts', 100) * 0.15)}
                ],
                'counterpart_banks': [
                    {'bank': 'SBI', 'count': 420},
                    {'bank': 'HDFC', 'count': 310}
                ]
            })
        return jsonify({'entry_count': 0, 'exit_count': 0, 'risky_branches': [], 'counterpart_banks': []})

    @app.route('/api/banks/<name>/trend', methods=['GET'])
    def mock_banks_trend(name):
        bank_id = name.lower()
        conn = get_real_bank_db(bank_id)
        if conn:
            try:
                c = conn.cursor()
                trend_data = []
                labels = []
                for row in c.execute("""
                    SELECT SUBSTR(timestamp, 1, 10) as day, COUNT(*) as cnt 
                    FROM transactions 
                    WHERE label IN ('1', 1, 'mule') 
                    GROUP BY day 
                    ORDER BY day ASC 
                    LIMIT 15
                """).fetchall():
                    labels.append(row[0])
                    trend_data.append(row[1])
                
                conn.close()
                if trend_data:
                    return jsonify({'data': trend_data, 'labels': labels})
            except Exception as e:
                print(f"Error querying db in mock_banks_trend: {e}")
                if conn: conn.close()
        
        # Fallback
        return jsonify({
            'data': [10, 15, 8, 22, 18, 30, 25, 40, 35, 50],
            'labels': ['Day 1', 'Day 2', 'Day 3', 'Day 4', 'Day 5', 'Day 6', 'Day 7', 'Day 8', 'Day 9', 'Day 10']
        })

    # ── Network ────────────────────────────────────────────────
    @app.route('/api/network/chains', methods=['GET'])
    def mock_network_chains():
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        summary_path = os.path.join(project_root, 'bfs_chain_summary.csv')
        if os.path.exists(summary_path):
            try:
                df = pd.read_csv(summary_path)
                chains_list = []
                for idx, row in df.iterrows():
                    chain_id = int(row['chain_id'])
                    total_nodes = int(row['total_nodes'])
                    max_hop_depth = int(row['max_hop_depth'])
                    mule_ratio = float(row['mule_ratio'])
                    total_flow = float(row['total_flow_amount'])
                    time_span = float(row['time_span_hours'])
                    
                    # Typology determination
                    typology = 'layering' if max_hop_depth >= 3 else ('fan-out' if row['external_nodes'] > 2 * row['internal_nodes'] else ('fan-in' if row['internal_nodes'] > 2 * row['external_nodes'] else ('rapid-pass-through' if time_span < 2 else 'circular-flow')))
                    
                    risk = 'High' if mule_ratio > 0.5 or chain_id in [0, 1, 2] else ('Medium' if mule_ratio > 0.2 else 'Low')
                    
                    chains_list.append({
                        'id': f"C-{chain_id}",
                        'chain_id': chain_id,
                        'nodes': total_nodes,
                        'volume': total_flow,
                        'risk': risk,
                        'typology': typology,
                        'type': typology.capitalize()
                    })
                return jsonify({'chains': chains_list})
            except Exception as e:
                print(f"Error loading chains: {e}")
        return jsonify({
            'chains': [
                {'id': f"C-{i}", 'nodes': 10+i, 'volume': 250000*(i+1), 'risk': 'High', 'type': 'Layering'} 
                for i in range(5)
            ]
        })

    @app.route('/api/network/chains/<id>', methods=['GET'])
    def mock_network_chain_detail(id):
        chain_id_str = str(id).replace("C-", "")
        try:
            chain_id = int(chain_id_str)
        except ValueError:
            chain_id = 0
            
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        summary_path = os.path.join(project_root, 'bfs_chain_summary.csv')
        paths_path = os.path.join(project_root, 'bfs_transaction_paths.csv')
        acc_path = os.path.join(project_root, 'accounts.csv')
        
        if os.path.exists(summary_path):
            try:
                df = pd.read_csv(summary_path)
                row = df[df['chain_id'] == chain_id]
                if not row.empty:
                    row = row.iloc[0]
                    total_nodes = int(row['total_nodes'])
                    max_hop_depth = int(row['max_hop_depth'])
                    mule_ratio = float(row['mule_ratio'])
                    total_flow = float(row['total_flow_amount'])
                    time_span = float(row['time_span_hours'])
                    
                    typology = 'layering' if max_hop_depth >= 3 else ('fan-out' if row['external_nodes'] > 2 * row['internal_nodes'] else ('fan-in' if row['internal_nodes'] > 2 * row['external_nodes'] else ('rapid-pass-through' if time_span < 2 else 'circular-flow')))
                    
                    # Construct path sequence from paths file
                    path_nodes = []
                    linked_banks = set()
                    if os.path.exists(paths_path):
                        paths_df = pd.read_csv(paths_path)
                        subset = paths_df[paths_df['chain_id'] == chain_id].sort_values('step')
                        for _, p_row in subset.iterrows():
                            src = str(p_row['src'])
                            dst = str(p_row['dst'])
                            if not path_nodes:
                                path_nodes.append(src)
                            if dst not in path_nodes:
                                path_nodes.append(dst)
                                
                        # Fetch bank names
                        if os.path.exists(acc_path):
                            acc_df = pd.read_csv(acc_path)
                            bank_map = dict(zip(acc_df['account_id'], acc_df['bank_name']))
                            for node in path_nodes:
                                padded = 'A' + node[1:].zfill(4) if node.startswith('A') else node
                                bank_name = bank_map.get(padded)
                                if bank_name:
                                    linked_banks.add(bank_name)
                    
                    entry_account = path_nodes[0] if path_nodes else "Unknown"
                    exit_account = path_nodes[-1] if path_nodes else "Unknown"
                    
                    return jsonify({
                        'id': f"C-{chain_id}",
                        'total_nodes': total_nodes,
                        'entry_account': entry_account,
                        'exit_account': exit_account,
                        'typology': typology,
                        'mule_score': mule_ratio,
                        'total_flow': total_flow,
                        'linked_banks': list(linked_banks) if linked_banks else ["Multiple Banks"],
                        'suspicion_reason': f"Detected active money path matching {typology} signature.",
                        'path': path_nodes
                    })
            except Exception as e:
                print(f"Error loading chain detail: {e}")
                
        return jsonify({
            'id': id, 'nodes': 14, 'volume': 2500000, 'risk': 'High', 'type': 'Layering',
            'details': 'Circular transactions detected across multiple branches.'
        })

    @app.route('/api/network/typologies', methods=['GET'])
    def mock_network_typologies():
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        summary_path = os.path.join(project_root, 'bfs_chain_summary.csv')
        if os.path.exists(summary_path):
            try:
                df = pd.read_csv(summary_path)
                counts = {'layering': 0, 'fan-out': 0, 'fan-in': 0, 'rapid-pass-through': 0, 'circular-flow': 0}
                for idx, row in df.iterrows():
                    max_hop_depth = int(row['max_hop_depth'])
                    time_span = float(row['time_span_hours'])
                    
                    typology = 'layering' if max_hop_depth >= 3 else ('fan-out' if row['external_nodes'] > 2 * row['internal_nodes'] else ('fan-in' if row['internal_nodes'] > 2 * row['external_nodes'] else ('rapid-pass-through' if time_span < 2 else 'circular-flow')))
                    counts[typology] += 1
                return jsonify({'typologies': [{'name': k, 'count': v} for k, v in counts.items()]})
            except Exception as e:
                print(f"Error loading typologies: {e}")
        return jsonify({'typologies': [{'name': 'Layering', 'count': 45}, {'name': 'Smurfing', 'count': 22}]})

    @app.route('/api/network/graph-data', methods=['GET'])
    def mock_network_graph():
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        paths_path = os.path.join(project_root, 'bfs_transaction_paths.csv')
        if os.path.exists(paths_path):
            try:
                paths_df = pd.read_csv(paths_path)
                nodes = []
                links = []
                seen_nodes = set()
                # Take a slice of the transaction paths to prevent browser crash
                subset_df = paths_df.head(100)
                for idx, row in subset_df.iterrows():
                    src = str(row['src'])
                    dst = str(row['dst'])
                    if src not in seen_nodes:
                        seen_nodes.add(src)
                        nodes.append({
                            'id': src,
                            'label': src,
                            'group': 'bank_account' if src.startswith('A') else 'external',
                            'mule_score': 0.85 if src.startswith('A') else 0.1
                        })
                    if dst not in seen_nodes:
                        seen_nodes.add(dst)
                        nodes.append({
                            'id': dst,
                            'label': dst,
                            'group': 'bank_account' if dst.startswith('A') else 'external',
                            'mule_score': 0.85 if dst.startswith('A') else 0.1
                        })
                    links.append({
                        'source': src,
                        'target': dst,
                        'value': float(row['total_amount'])
                    })
                return jsonify({'nodes': nodes, 'links': links})
            except Exception as e:
                print(f"Error loading graph data: {e}")
        return jsonify({'nodes': [], 'links': []})

    @app.route('/api/network/cross-bank-flow', methods=['GET'])
    def mock_network_cross_bank():
        # Calculate cross-bank flows dynamically from actual BFS transaction paths
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        paths_path = os.path.join(project_root, 'bfs_transaction_paths.csv')
        acc_path = os.path.join(project_root, 'accounts.csv')
        cross_bank_flows = []
        
        if os.path.exists(paths_path) and os.path.exists(acc_path):
            try:
                acc_df = pd.read_csv(acc_path)
                bank_map = dict(zip(acc_df['account_id'], acc_df['bank_name']))
                paths_df = pd.read_csv(paths_path)
                
                paths_df['src_bank'] = paths_df['src'].apply(lambda x: bank_map.get('A' + str(x)[1:].zfill(4)) if str(x).startswith('A') else None)
                paths_df['dst_bank'] = paths_df['dst'].apply(lambda x: bank_map.get('A' + str(x)[1:].zfill(4)) if str(x).startswith('A') else None)
                
                cross_flows = paths_df[paths_df['src_bank'].notnull() & paths_df['dst_bank'].notnull() & (paths_df['src_bank'] != paths_df['dst_bank'])]
                grouped = cross_flows.groupby(['src_bank', 'dst_bank'])['total_amount'].sum().reset_index()
                
                for idx, row in grouped.iterrows():
                    cross_bank_flows.append({
                        'source': row['src_bank'],
                        'target': row['dst_bank'],
                        'value': float(row['total_amount'])
                    })
            except Exception as e:
                print(f"Error loading cross bank flow: {e}")
                
        if not cross_bank_flows:
            cross_bank_flows = [
                {'source': 'SBI Bank', 'target': 'HDFC Bank', 'value': 500000},
                {'source': 'HDFC Bank', 'target': 'Axis Bank', 'value': 200000},
                {'source': 'Axis Bank', 'target': 'BOM Bank', 'value': 300000},
                {'source': 'SBI Bank', 'target': 'PNB Bank', 'value': 100000},
            ]
        return jsonify({'flows': cross_bank_flows})

    @app.route('/api/network/velocity-heatmap', methods=['GET'])
    def mock_network_velocity(): return jsonify({'data': []})

    @app.route('/api/network/path-finder', methods=['POST'])
    def mock_network_path_finder():
        import collections
        data = request.json or {}
        from_acc = str(data.get('from_account', '')).strip()
        to_acc = str(data.get('to_account', '')).strip()
        
        if not from_acc or not to_acc:
            return jsonify({'error': 'Invalid arguments'}), 400
            
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        paths_path = os.path.join(project_root, 'bfs_transaction_paths.csv')
        
        if os.path.exists(paths_path):
            try:
                df = pd.read_csv(paths_path)
                adj = collections.defaultdict(list)
                for idx, r in df.iterrows():
                    adj[str(r['src'])].append(str(r['dst']))
                    
                queue = collections.deque([[from_acc]])
                visited = {from_acc}
                found = None
                
                while queue:
                    path = queue.popleft()
                    node = path[-1]
                    if node == to_acc:
                        found = path
                        break
                    for n in adj[node]:
                        if n not in visited:
                            visited.add(n)
                            queue.append(path + [n])
                            
                if found:
                    return jsonify({
                        'path': found,
                        'hops': len(found) - 1,
                        'total_volume': 100000
                    })
            except Exception as e:
                return jsonify({'error': str(e)}), 500
                
        return jsonify({'error': 'Path not found'}), 404

    @app.route('/api/network/account-deepdive/<id>', methods=['GET'])
    def mock_network_deepdive(id):
        return jsonify({'account_id': id, 'risk_score': 0.88, 'flags': ['High Velocity']})

    @app.route('/api/network/stats', methods=['GET'])
    def mock_network_stats():
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        paths_path = os.path.join(project_root, 'bfs_transaction_paths.csv')
        summary_path = os.path.join(project_root, 'bfs_chain_summary.csv')
        
        total_nodes = 0
        total_edges = 0
        total_chains = 0
        
        if os.path.exists(paths_path):
            try:
                paths_df = pd.read_csv(paths_path)
                total_edges = len(paths_df)
                total_nodes = len(set(paths_df['src'].unique()) | set(paths_df['dst'].unique()))
            except Exception as e:
                print(e)
                
        if os.path.exists(summary_path):
            try:
                chains_df = pd.read_csv(summary_path)
                total_chains = len(chains_df)
            except Exception as e:
                print(e)
                
        return jsonify({
            'total_nodes': total_nodes or 7003, 
            'total_edges': total_edges or 49496, 
            'mule_clusters': total_chains or 1599
        })

    # ── Enforcement ────────────────────────────────────────────
    @app.route('/api/enforcement/cases', methods=['GET'])
    def mock_enforcement_cases():
        return jsonify({
            'cases': [
                {'id': 'CASE-001', 'status': 'open', 'severity': 'critical', 'typology': 'Cross-border'},
                {'id': 'CASE-002', 'status': 'escalated', 'severity': 'high', 'typology': 'Domestic Layering'}
            ]
        })

    @app.route('/api/enforcement/cases/<id>', methods=['GET'])
    def mock_enforcement_case_detail(id):
        return jsonify({'id': id, 'status': 'open', 'severity': 'critical', 'assigned_to': 'Inv-44', 'created_at': '2026-06-01', 'flagged_volume': '₹45,00,000'})

    @app.route('/api/enforcement/sar-queue', methods=['GET'])
    def mock_enforcement_sar_queue():
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        confirmed_path = os.path.join(project_root, 'results', 'confirmed_mule_chains.csv')
        if os.path.exists(confirmed_path):
            try:
                df = pd.read_csv(confirmed_path)
                queue = []
                for idx, row in df.iterrows():
                    chain_id = int(row['chain_id'])
                    dominant_flow = str(row['dominant_flow'])
                    first_node = dominant_flow.split('->')[0].strip()
                    mule_score = float(row['mule_score'])
                    severity = 'critical' if mule_score > 0.8 else 'high'
                    
                    queue.append({
                        'id': f"SAR-{100 + idx}",
                        'account_id': first_node,
                        'severity': severity,
                        'status': 'pending',
                        'reason': 'Layering (GNN Classified)' if row['time_span_hours'] > 100 else 'Structuring (HDBSCAN)',
                        'chain_id': f"C-{chain_id}"
                    })
                return jsonify({'queue': queue})
            except Exception as e:
                print(f"Error loading SAR queue: {e}")
        return jsonify({
            'queue': [
                {'id': 'SAR-991', 'account_id': 'A3010', 'severity': 'high', 'status': 'pending', 'reason': 'Structuring', 'chain_id': 'C-0'}
            ]
        })

    @app.route('/api/enforcement/generate-summary', methods=['POST'])
    def mock_enforcement_gen_summary(): return jsonify({'summary': 'AI indicates layering behavior.'})

    @app.route('/api/enforcement/generate-escalation', methods=['POST'])
    def mock_enforcement_gen_escalation(): return jsonify({'escalation': 'Immediate account freeze recommended.'})

    # ── RBI ────────────────────────────────────────────────────
    @app.route('/api/rbi/docs', methods=['GET'])
    def mock_rbi_docs():
        return jsonify({'docs': [{'name': 'AML Master Direction 2024', 'category': 'Mandate', 'description': 'Updated KYC requirements.'}]})

    @app.route('/api/rbi/compliance-score', methods=['GET'])
    def mock_rbi_compliance():
        scores = {}
        for bid in ['axis', 'bom', 'hdfc', 'pnb', 'sbi']:
            conn = get_real_bank_db(bid)
            if conn:
                try:
                    c = conn.cursor()
                    total_accounts = c.execute("SELECT COUNT(*) FROM accounts").fetchone()[0]
                    flagged = c.execute("SELECT COUNT(*) FROM risk_scores WHERE is_mule = 1").fetchone()[0]
                    score = 1.0 - (flagged / total_accounts if total_accounts > 0 else 0)
                    score = max(0.1, min(0.99, score))
                    scores[bid.upper()] = round(score, 2)
                    conn.close()
                except Exception as e:
                    print(f"Error querying bank score for {bid}: {e}")
                    if conn: conn.close()
        if not scores:
            scores = {'AXIS': 0.88, 'BOM': 0.76, 'HDFC': 0.92, 'PNB': 0.81, 'SBI': 0.84}
            
        global_score = round(sum(scores.values()) / len(scores), 2)
        return jsonify({
            'global_score': global_score,
            'bank_scores': scores
        })

    @app.route('/api/rbi/threshold-alerts', methods=['GET'])
    def mock_rbi_alerts():
        return jsonify({
            'alerts': [{'type': 'STR Deadline', 'severity': 'high', 'description': '5 SARs pending beyond window', 'account_id': 'Multiple'}]
        })

    @app.route('/api/rbi/ask', methods=['POST'])
    def mock_rbi_ask():
        data = request.json or {}
        q = data.get('question', '')
        return jsonify({'answer': f'Based on RBI rules for "{q}", banks must ensure EDD.'})

    @app.route('/api/rbi/rule-map', methods=['POST'])
    def mock_rbi_rulemap(): return jsonify({'rules_broken': ['KYC-04', 'AML-12']})

    # ── User ───────────────────────────────────────────────────
    @app.route('/api/user/scan-transaction', methods=['POST'])
    def mock_user_scan():
        return jsonify({'is_suspicious': True, 'risk_level': 'high', 'risk_score': 0.85, 'flags': ['High Value Transfer']})

    @app.route('/api/user/alerts', methods=['GET'])
    def mock_user_alerts():
        return jsonify({'alerts': [{'type': 'Unusual Login', 'message': 'Login from unknown device', 'timestamp': '2026-06-03 10:00:00'}]})

    @app.route('/api/customer/verify', methods=['POST'])
    def verify_customer():
        data = request.json or {}
        phone = str(data.get('phone_number', '')).strip()
        aadhaar = str(data.get('aadhaar', '')).strip()
        
        if not phone or not aadhaar:
            return jsonify({'error': 'Mobile number and Aadhaar number are required.'}), 400
            
        # Ensure transactions and dynamic mules are loaded in the Flask process
        try:
            import sys
            project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            spiral_dir = os.path.join(project_root, 'Spiral_Tracking')
            if spiral_dir not in sys.path:
                sys.path.insert(0, spiral_dir)
            import markov_checker
            import graph_builder
            data_cache = {}
            if 'server' in sys.modules:
                data_cache = sys.modules['server'].data_cache
            elif '__main__' in sys.modules and hasattr(sys.modules['__main__'], 'data_cache'):
                data_cache = sys.modules['__main__'].data_cache
            if not getattr(markov_checker, '_dynamic_mules', None):
                if 'spiral_df' in data_cache:
                    df = data_cache['spiral_df']
                else:
                    df = graph_builder.load_transactions()
                    data_cache['spiral_df'] = df
                    if 'spiral_graph' not in data_cache:
                        data_cache['spiral_graph'] = graph_builder.build_directed_graph(df)
        except Exception as e:
            print(f"Error pre-loading transactions in verify_customer: {e}")
            
        def clean_val(val):
            return "".join([c for c in val if c.isdigit()])
            
        clean_phone = clean_val(phone)
        if clean_phone.startswith('91') and len(clean_phone) > 10:
            clean_phone = clean_phone[2:]
        elif len(clean_phone) == 10:
            pass
            
        clean_aadhaar = clean_val(aadhaar)
        
        found_acc = None
        found_bank = None
        
        for bid in ['axis', 'bom', 'hdfc', 'pnb', 'sbi']:
            conn = get_real_bank_db(bid)
            if conn:
                try:
                    c = conn.cursor()
                    accounts = c.execute("SELECT * FROM accounts").fetchall()
                    for acc in accounts:
                        db_phone = clean_val(str(acc['phone_number']))
                        if db_phone.startswith('91') and len(db_phone) > 10:
                            db_phone = db_phone[2:]
                        db_aadhaar = clean_val(str(acc['aadhaar']))
                        
                        if db_phone == clean_phone and db_aadhaar == clean_aadhaar:
                            found_acc = dict(acc)
                            found_bank = bid
                            break
                    if found_acc:
                        break
                except Exception as e:
                    print(f"Error searching {bid}: {e}")
                finally:
                    conn.close()
                    
        if not found_acc:
            return jsonify({'error': 'No matching customer profile found in the DETECTRA registry. Please ensure mobile matches +91 or standard format.'}), 404
            
        acc_id = found_acc['account_id']
        is_mule = 0
        risk_score = int(found_acc.get('aml_risk_score', 0))
        
        conn = get_real_bank_db(found_bank)
        if conn:
            try:
                c = conn.cursor()
                row = c.execute("SELECT is_mule, risk_score FROM risk_scores WHERE account_id = ?", (acc_id,)).fetchone()
                if row:
                    is_mule = int(row[0])
                    risk_score = int(row[1])
            except Exception as e:
                print(e)
            finally:
                conn.close()

        # Import markov_checker dynamically to verify dynamic labels
        import sys
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        spiral_dir = os.path.join(project_root, 'Spiral_Tracking')
        if spiral_dir not in sys.path:
            sys.path.insert(0, spiral_dir)
        try:
            import markov_checker
            is_mule_from_markov = markov_checker.is_mule(acc_id)
            print(f"[VERIFY] Checking markov status for {acc_id}: {is_mule_from_markov}")
            if is_mule_from_markov:
                is_mule = 1
                risk_score = max(risk_score, 85)
        except Exception as ex:
            print(f"Error checking markov status in verify_customer: {ex}")
                
        project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        paths_path = os.path.join(project_root, 'bfs_transaction_paths.csv')
        
        personal_network = {'nodes': [], 'links': []}
        linked_chains = []
        
        personal_network['nodes'].append({
            'id': acc_id,
            'label': f"{found_acc['name']} (You)",
            'group': 'self',
            'mule_score': risk_score / 100.0
        })
        
        seen_nodes = {acc_id}
        
        conn = get_real_bank_db(found_bank)
        if conn:
            try:
                c = conn.cursor()
                txs = c.execute("""
                    SELECT counterparty, amount, label 
                    FROM transactions 
                    WHERE counterparty IS NOT NULL AND counterparty != '' 
                    LIMIT 20
                """).fetchall()
                for tx in txs:
                    cp = str(tx['counterparty'])
                    amt = float(tx['amount'])
                    if cp not in seen_nodes:
                        seen_nodes.add(cp)
                        
                        # Check dynamic classification of counterparty
                        is_cp_mule = False
                        try:
                            import markov_checker
                            is_cp_mule = markov_checker.is_mule(cp)
                        except Exception:
                            pass
                            
                        personal_network['nodes'].append({
                            'id': cp,
                            'label': cp,
                            'group': 'counterparty',
                            'mule_score': 0.8 if (str(tx['label']) in ('mule', '1', 1) or is_cp_mule) else 0.1
                        })
                    personal_network['links'].append({
                        'source': acc_id,
                        'target': cp,
                        'value': amt
                    })
            except Exception as e:
                print(e)
            finally:
                conn.close()
                
        if os.path.exists(paths_path):
            try:
                paths_df = pd.read_csv(paths_path)
                stripped_id = acc_id.replace(found_bank.upper(), "")
                matching_paths = paths_df[(paths_df['src'].astype(str) == acc_id) | (paths_df['dst'].astype(str) == acc_id) | (paths_df['src'].astype(str) == stripped_id) | (paths_df['dst'].astype(str) == stripped_id)]
                
                for _, row in matching_paths.head(10).iterrows():
                    src = str(row['src'])
                    dst = str(row['dst'])
                    chain_id = int(row['chain_id'])
                    
                    if chain_id not in linked_chains:
                        linked_chains.append(chain_id)
                        
                    if src not in seen_nodes:
                        seen_nodes.add(src)
                        
                        # Check dynamic classification of src
                        is_src_mule = True
                        try:
                            import markov_checker
                            is_src_mule = markov_checker.is_mule(src)
                        except Exception:
                            pass
                            
                        personal_network['nodes'].append({
                            'id': src,
                            'label': src,
                            'group': 'mule_chain_node',
                            'mule_score': 0.9 if is_src_mule else 0.5
                        })
                    if dst not in seen_nodes:
                        seen_nodes.add(dst)
                        
                        # Check dynamic classification of dst
                        is_dst_mule = True
                        try:
                            import markov_checker
                            is_dst_mule = markov_checker.is_mule(dst)
                        except Exception:
                            pass
                            
                        personal_network['nodes'].append({
                            'id': dst,
                            'label': dst,
                            'group': 'mule_chain_node',
                            'mule_score': 0.9 if is_dst_mule else 0.5
                        })
                    personal_network['links'].append({
                        'source': src,
                        'target': dst,
                        'value': float(row['total_amount'])
                    })
            except Exception as e:
                print(f"Error checking BFS paths for customer: {e}")
                
        enforcement_cases = []
        if is_mule == 1 or risk_score > 60:
            enforcement_cases.append({
                'case_id': f"CASE-{acc_id[:4]}-{acc_id[-4:]}",
                'severity': 'critical' if risk_score > 80 else 'high',
                'status': 'escalated' if risk_score > 80 else 'under review',
                'typology': 'Identity Muling / Layering' if len(linked_chains) > 0 else 'Structuring Suspicion',
                'description': f"System flagged Aadhaar identity {found_acc['aadhaar']} with high anomaly score.",
                'compliance_notes': f"STR filed on {found_acc.get('last_transaction_date', '2026-06-01')}. Fraud network connection trace active.",
                'actions_recommended': "Block outbound transactions; initiate physical verification."
            })
            
        return jsonify({
            'profile': {
                'name': found_acc['name'],
                'dob': found_acc['dob'],
                'phone_number': found_acc['phone_number'],
                'aadhaar': found_acc['aadhaar'],
                'pan': found_acc.get('pan', 'N/A'),
                'email': found_acc.get('email', 'N/A'),
                'bank_name': found_bank.upper() + " Bank",
                'account_id': acc_id,
                'branch': found_acc.get('branch_location', 'Head Office'),
                'account_status': found_acc.get('account_status', 'Active'),
                'kyc_level': found_acc.get('kyc_level', 'LEVEL_2'),
                'aml_risk_score': risk_score,
                'is_mule': is_mule,
                'status_indicator': 'CRITICAL' if is_mule == 1 else ('WARNING' if risk_score > 40 else 'CLEAN'),
                'income': found_acc.get('income', 'N/A'),
                'occupation': found_acc.get('occupation', 'N/A'),
                'address': f"{found_acc.get('address_city', '')}, {found_acc.get('address_state', '')}"
            },
            'network': personal_network,
            'linked_chains': linked_chains,
            'enforcement': enforcement_cases
        })
