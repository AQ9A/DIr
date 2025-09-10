#!/usr/bin/env python3
"""
Web Interface for Directory/File Discovery Tool
واجهة ويب لأداة اكتشاف الملفات والمجلدات المخفية
"""

from flask import Flask, render_template, request, jsonify, send_file, redirect, url_for
import json
import os
import subprocess
import threading
import time
from pathlib import Path
from discovery_tools import DiscoveryTool
import uuid

app = Flask(__name__)
app.secret_key = 'discovery_tool_secret_key_2024'

# Add custom filters
@app.template_filter('timestamp')
def timestamp_filter(timestamp):
    """Convert Unix timestamp to readable format"""
    try:
        from datetime import datetime
        return datetime.fromtimestamp(int(timestamp)).strftime('%Y-%m-%d %H:%M:%S')
    except:
        return str(timestamp)

# Global variables for managing scans
active_scans = {}
scan_results = {}

class WebDiscoveryManager:
    def __init__(self):
        self.tools_available = self.check_available_tools()
        self.wordlists = self.get_available_wordlists()
        
    def check_available_tools(self):
        """Check which discovery tools are available"""
        tools = {}
        
        # Check gobuster
        try:
            import subprocess
            result = subprocess.run(['gobuster', '--help'], 
                                 capture_output=True, check=True, timeout=5)
            tools['gobuster'] = True
        except:
            tools['gobuster'] = False
        
        # Check dirb
        try:
            result = subprocess.run(['dirb'], 
                                 capture_output=True, check=True, timeout=5)
            tools['dirb'] = True
        except:
            tools['dirb'] = False
        
        # Check ffuf
        try:
            result = subprocess.run(['ffuf', '-V'], 
                                 capture_output=True, check=True, timeout=5)
            tools['ffuf'] = True
        except:
            tools['ffuf'] = False
        
        return tools
    
    def get_available_wordlists(self):
        """Get list of available wordlists"""
        wordlist_dir = Path("wordlists")
        wordlists = {}
        
        if wordlist_dir.exists():
            for file in wordlist_dir.glob("*.txt"):
                wordlists[file.stem] = str(file)
        
        return wordlists

# Initialize discovery manager
discovery_manager = WebDiscoveryManager()

@app.route('/')
def index():
    """Main page"""
    return render_template('index.html', 
                         tools=discovery_manager.tools_available,
                         wordlists=discovery_manager.wordlists,
                         active_scans=len(active_scans))

@app.route('/api/start_scan', methods=['POST'])
def start_scan():
    """Start a new discovery scan"""
    data = request.get_json()
    
    target = data.get('target', '').strip()
    wordlist = data.get('wordlist', '')
    threads = int(data.get('threads', 10))
    tool = data.get('tool', 'all')
    comprehensive = data.get('comprehensive', False)
    quick_scan = data.get('quick_scan', False)
    
    if not target:
        return jsonify({'error': 'Target URL is required'}), 400
    
    # Generate unique scan ID
    scan_id = str(uuid.uuid4())
    
    # Create scan info
    scan_info = {
        'id': scan_id,
        'target': target,
        'wordlist': wordlist,
        'threads': threads,
        'tool': tool,
        'comprehensive': comprehensive,
        'quick_scan': quick_scan,
        'status': 'starting',
        'start_time': time.time(),
        'progress': 0
    }
    
    active_scans[scan_id] = scan_info
    
    # Start scan in background thread
    scan_thread = threading.Thread(
        target=run_scan_background,
        args=(scan_id, target, wordlist, threads, tool, comprehensive, quick_scan)
    )
    scan_thread.daemon = True
    scan_thread.start()
    
    return jsonify({'scan_id': scan_id, 'message': 'Scan started successfully'})

def run_scan_background(scan_id, target, wordlist, threads, tool, comprehensive=False, quick_scan=False):
    """Run scan in background thread"""
    try:
        active_scans[scan_id]['status'] = 'running'
        active_scans[scan_id]['progress'] = 10
        
        # Create discovery instance
        output_dir = f"discovery_results/scan_{scan_id}"
        discovery = DiscoveryTool(target, output_dir)
        
        active_scans[scan_id]['progress'] = 20
        
        if comprehensive:
            # Run comprehensive scan with multiple wordlists
            results = run_comprehensive_scan(discovery, wordlist, threads, scan_id)
        elif quick_scan:
            # Run quick scan with small wordlists only
            results = run_quick_scan(discovery, wordlist, threads, scan_id)
        else:
            # Run normal discovery
            if tool == "all":
                results = discovery.run_all_tools(wordlist, threads)
            elif tool == "gobuster":
                results = discovery.run_gobuster(wordlist, threads)
            elif tool == "dirb":
                results = discovery.run_dirb(wordlist)
            elif tool == "ffuf":
                results = discovery.run_ffuf(wordlist, threads)
            else:
                results = None
        
        active_scans[scan_id]['progress'] = 90
        
        if results:
            # Save results - ensure results is at the top level for template compatibility
            scan_results[scan_id] = results.copy()
            scan_results[scan_id]['scan_info'] = active_scans[scan_id].copy()
            scan_results[scan_id]['end_time'] = time.time()
            scan_results[scan_id]['status'] = 'completed'
            
            # Ensure detailed_results exists and is properly structured
            if 'detailed_results' not in scan_results[scan_id]:
                scan_results[scan_id]['detailed_results'] = {}
            
            # If results has individual tool results, move them to detailed_results
            for tool in ['gobuster', 'dirb', 'ffuf']:
                if tool in scan_results[scan_id] and tool not in scan_results[scan_id]['detailed_results']:
                    scan_results[scan_id]['detailed_results'][tool] = scan_results[scan_id][tool]
            
            print(f"DEBUG: Saved scan {scan_id} with keys: {list(scan_results[scan_id].keys())}")
            if 'detailed_results' in scan_results[scan_id]:
                print(f"DEBUG: detailed_results keys: {list(scan_results[scan_id]['detailed_results'].keys())}")
            else:
                print("DEBUG: detailed_results missing from scan_results")
            active_scans[scan_id]['status'] = 'completed'
            active_scans[scan_id]['progress'] = 100
        else:
            active_scans[scan_id]['status'] = 'failed'
            active_scans[scan_id]['progress'] = 100
            
    except Exception as e:
        active_scans[scan_id]['status'] = 'error'
        active_scans[scan_id]['error'] = str(e)
        active_scans[scan_id]['progress'] = 100

def run_comprehensive_scan(discovery, wordlist, threads, scan_id):
    """Run comprehensive scan with multiple wordlists"""
    print(f"[+] Starting comprehensive scan for {scan_id}")
    
    # Define wordlists to use (ordered by size - smallest first)
    wordlists = [
        "wordlists/common.txt",           # 37 words - fastest
        "wordlists/files_extensions.txt", # 1,026 words
        "wordlists/backup_files.txt",     # 1,015 words
        "wordlists/robots_top1000.txt",   # 30,475 words
        "wordlists/raft_small.txt",       # 43,008 words
        "wordlists/seclists_combined.txt" # 128,623 words - largest last
    ]
    
    # If specific wordlist provided, use it
    if wordlist and wordlist != "default":
        wordlists = [wordlist]
    
    all_discovered = set()
    detailed_results = {}
    
    total_wordlists = len(wordlists)
    
    for i, wl in enumerate(wordlists):
        if not os.path.exists(wl):
            print(f"[-] Wordlist not found: {wl}")
            continue
            
        print(f"[+] Scanning with {wl} ({i+1}/{total_wordlists})")
        
        # Update progress
        progress = 20 + (i * 60 // total_wordlists)
        if scan_id in active_scans:
            active_scans[scan_id]['progress'] = progress
        
        # Run ffuf with this wordlist (with timeout)
        try:
            print(f"[+] Running ffuf with {wl}...")
            result = discovery.run_ffuf(wl, threads)
            
            if result and 'discovered' in result:
                wordlist_name = Path(wl).stem
                detailed_results[wordlist_name] = result
                
                # Extract discovered paths
                for item in result['discovered']:
                    if isinstance(item, dict):
                        url = item.get('url', '')
                        if url:
                            path = url.replace(discovery.target_url, '').lstrip('/')
                            if path:
                                all_discovered.add(path)
                    else:
                        all_discovered.add(str(item))
                
                print(f"[+] Found {len(result['discovered'])} items with {wordlist_name}")
            else:
                print(f"[-] No results with {wl}")
                
        except Exception as e:
            print(f"[-] Error with {wl}: {e}")
            continue
    
    # Generate comprehensive results
    comprehensive_results = {
        'target': discovery.target_url,
        'timestamp': discovery.timestamp,
        'summary': {
            'total_discovered': len(all_discovered),
            'tools_used': ['ffuf'],
            'all_discovered': list(all_discovered),
            'wordlists_used': len(detailed_results)
        },
        'detailed_results': detailed_results
    }
    
    print(f"[+] Comprehensive scan completed: {len(all_discovered)} total discoveries")
    return comprehensive_results

def run_quick_scan(discovery, wordlist, threads, scan_id):
    """Run quick scan with small wordlists only"""
    print(f"[+] Starting quick scan for {scan_id}")
    
    # Define small wordlists only
    wordlists = [
        "wordlists/common.txt",           # 37 words
        "wordlists/files_extensions.txt", # 1,026 words
        "wordlists/backup_files.txt"      # 1,015 words
    ]
    
    # If specific wordlist provided, use it
    if wordlist and wordlist != "default":
        wordlists = [wordlist]
    
    all_discovered = set()
    detailed_results = {}
    
    total_wordlists = len(wordlists)
    
    for i, wl in enumerate(wordlists):
        if not os.path.exists(wl):
            print(f"[-] Wordlist not found: {wl}")
            continue
            
        print(f"[+] Quick scanning with {wl} ({i+1}/{total_wordlists})")
        
        # Update progress
        progress = 20 + (i * 60 // total_wordlists)
        if scan_id in active_scans:
            active_scans[scan_id]['progress'] = progress
        
        # Run ffuf with this wordlist (with timeout)
        try:
            print(f"[+] Running ffuf with {wl}...")
            result = discovery.run_ffuf(wl, threads)
            
            if result and 'discovered' in result:
                wordlist_name = Path(wl).stem
                detailed_results[wordlist_name] = result
                
                # Extract discovered paths
                for item in result['discovered']:
                    if isinstance(item, dict):
                        url = item.get('url', '')
                        if url:
                            path = url.replace(discovery.target_url, '').lstrip('/')
                            if path:
                                all_discovered.add(path)
                    else:
                        all_discovered.add(str(item))
                
                print(f"[+] Found {len(result['discovered'])} items with {wordlist_name}")
            else:
                print(f"[-] No results with {wl}")
                
        except Exception as e:
            print(f"[-] Error with {wl}: {e}")
            continue
    
    # Generate quick scan results
    quick_results = {
        'target': discovery.target_url,
        'timestamp': discovery.timestamp,
        'summary': {
            'total_discovered': len(all_discovered),
            'tools_used': ['ffuf'],
            'all_discovered': list(all_discovered),
            'wordlists_used': len(detailed_results),
            'scan_type': 'quick'
        },
        'detailed_results': detailed_results
    }
    
    print(f"[+] Quick scan completed: {len(all_discovered)} total discoveries")
    return quick_results

@app.route('/api/scan_status/<scan_id>')
def scan_status(scan_id):
    """Get scan status"""
    if scan_id in active_scans:
        return jsonify(active_scans[scan_id])
    elif scan_id in scan_results:
        return jsonify(scan_results[scan_id]['scan_info'])
    else:
        return jsonify({'error': 'Scan not found'}), 404

@app.route('/api/scan_results/<scan_id>')
def get_scan_results(scan_id):
    """Get scan results"""
    if scan_id in scan_results:
        return jsonify(scan_results[scan_id])
    else:
        return jsonify({'error': 'Results not found'}), 404

@app.route('/api/active_scans')
def get_active_scans():
    """Get all active scans"""
    return jsonify(list(active_scans.values()))

@app.route('/api/completed_scans')
def get_completed_scans():
    """Get all completed scans"""
    completed = []
    for scan_id, result in scan_results.items():
        completed.append(result['scan_info'])
    return jsonify(completed)

@app.route('/api/download_results/<scan_id>')
def download_results(scan_id):
    """Download scan results as JSON"""
    if scan_id in scan_results:
        results = scan_results[scan_id]
        filename = f"discovery_results_{scan_id}.json"
        
        # Create temporary file
        temp_file = f"/tmp/{filename}"
        with open(temp_file, 'w') as f:
            json.dump(results, f, indent=2)
        
        return send_file(temp_file, as_attachment=True, download_name=filename)
    else:
        return jsonify({'error': 'Results not found'}), 404

@app.route('/api/stop_scan/<scan_id>', methods=['POST'])
def stop_scan(scan_id):
    """Stop an active scan"""
    if scan_id in active_scans:
        active_scans[scan_id]['status'] = 'stopped'
        return jsonify({'message': 'Scan stopped successfully'})
    else:
        return jsonify({'error': 'Scan not found'}), 404

@app.route('/api/delete_scan/<scan_id>', methods=['DELETE'])
def delete_scan(scan_id):
    """Delete a scan and its results"""
    if scan_id in active_scans:
        del active_scans[scan_id]
    if scan_id in scan_results:
        del scan_results[scan_id]
    
    return jsonify({'message': 'Scan deleted successfully'})

@app.route('/scan/<scan_id>')
def scan_details(scan_id):
    """Scan details page"""
    if scan_id in scan_results:
        result_data = scan_results[scan_id]
        print(f"DEBUG: scan_details for {scan_id}")
        print(f"DEBUG: result_data keys: {list(result_data.keys())}")
        if 'detailed_results' in result_data:
            print(f"DEBUG: detailed_results keys: {list(result_data['detailed_results'].keys())}")
        else:
            print("DEBUG: detailed_results missing from result_data")
        return render_template('scan_details.html', 
                             scan_id=scan_id,
                             results=result_data)
    else:
        return "Scan not found", 404

@app.route('/scans')
def scans_list():
    """List all scans"""
    return render_template('scans_list.html', 
                         active_scans=active_scans,
                         completed_scans=scan_results)

if __name__ == '__main__':
    # Create templates directory if it doesn't exist
    os.makedirs('templates', exist_ok=True)
    os.makedirs('static', exist_ok=True)
    
    print("Starting Directory/File Discovery Web Interface...")
    print("Available tools:", discovery_manager.tools_available)
    print("Available wordlists:", list(discovery_manager.wordlists.keys()))
    
    app.run(host='0.0.0.0', port=5000, debug=True)
