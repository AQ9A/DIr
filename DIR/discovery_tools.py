#!/usr/bin/env python3
"""
Directory/File Discovery Tool
أداة اكتشاف الملفات والمجلدات المخفية
Supports: gobuster, dirb, dirbuster, ffuf
"""

import subprocess
import json
import os
import sys
import time
import threading
from datetime import datetime
from pathlib import Path
import argparse
from typing import List, Dict, Any

class DiscoveryTool:
    def __init__(self, target_url: str, output_dir: str = "discovery_results"):
        self.target_url = target_url.rstrip('/')
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)
        self.results = {}
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
    def check_tool_availability(self, tool_name: str) -> bool:
        """Check if a tool is available in the system"""
        try:
            if tool_name == 'gobuster':
                subprocess.run([tool_name, '--help'], 
                             capture_output=True, check=True, timeout=5)
            elif tool_name == 'dirb':
                subprocess.run([tool_name], 
                             capture_output=True, check=True, timeout=5)
            elif tool_name == 'ffuf':
                subprocess.run([tool_name, '-V'], 
                             capture_output=True, check=True, timeout=5)
            else:
                subprocess.run([tool_name, '--version'], 
                             capture_output=True, check=True, timeout=5)
            return True
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
            return False
    
    def run_gobuster(self, wordlist: str = None, threads: int = 10) -> Dict[str, Any]:
        """Run gobuster for directory and file discovery"""
        print(f"[+] Running gobuster on {self.target_url}")
        
        if not self.check_tool_availability('gobuster'):
            print("[-] gobuster not found. Please install it first.")
            return {"error": "gobuster not available"}
        
        # Default wordlist if none provided
        if not wordlist:
            wordlist = "wordlists/common.txt"
        
        output_file = self.output_dir / f"gobuster_{self.timestamp}.txt"
        
        cmd = [
            'gobuster', 'dir',
            '-u', self.target_url,
            '-w', wordlist,
            '-t', str(threads),
            '-o', str(output_file),
            '--timeout', '10s',
            '--status-codes', '200,204,301,302,307,401,403',
            '--follow-redirect'
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            # Parse results
            results = {
                "tool": "gobuster",
                "target": self.target_url,
                "timestamp": self.timestamp,
                "status": "completed",
                "output_file": str(output_file),
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode
            }
            
            # Parse discovered paths
            discovered = []
            for line in result.stdout.split('\n'):
                if line.strip() and ('Status:' in line or 'Found:' in line):
                    discovered.append(line.strip())
            
            results["discovered"] = discovered
            self.results["gobuster"] = results
            
            print(f"[+] gobuster completed. Results saved to {output_file}")
            return results
            
        except subprocess.TimeoutExpired:
            print("[-] gobuster timed out")
            return {"error": "timeout"}
        except Exception as e:
            print(f"[-] Error running gobuster: {e}")
            return {"error": str(e)}
    
    def run_dirb(self, wordlist: str = None) -> Dict[str, Any]:
        """Run dirb for directory and file discovery"""
        print(f"[+] Running dirb on {self.target_url}")
        
        if not self.check_tool_availability('dirb'):
            print("[-] dirb not found. Please install it first.")
            return {"error": "dirb not available"}
        
        output_file = self.output_dir / f"dirb_{self.timestamp}.txt"
        
        cmd = ['dirb', self.target_url]
        if wordlist:
            cmd.extend(['-w', wordlist])
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            results = {
                "tool": "dirb",
                "target": self.target_url,
                "timestamp": self.timestamp,
                "status": "completed",
                "output_file": str(output_file),
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode
            }
            
            # Parse discovered paths
            discovered = []
            for line in result.stdout.split('\n'):
                if 'CODE:' in line and 'SIZE:' in line:
                    discovered.append(line.strip())
            
            results["discovered"] = discovered
            self.results["dirb"] = results
            
            print(f"[+] dirb completed. Results saved to {output_file}")
            return results
            
        except subprocess.TimeoutExpired:
            print("[-] dirb timed out")
            return {"error": "timeout"}
        except Exception as e:
            print(f"[-] Error running dirb: {e}")
            return {"error": str(e)}
    
    def run_ffuf(self, wordlist: str = None, threads: int = 10) -> Dict[str, Any]:
        """Run ffuf for directory and file discovery"""
        print(f"[+] Running ffuf on {self.target_url}")
        
        if not self.check_tool_availability('ffuf'):
            print("[-] ffuf not found. Please install it first.")
            return {"error": "ffuf not available"}
        
        output_file = self.output_dir / f"ffuf_{self.timestamp}.json"
        
        # Default wordlist if none provided
        if not wordlist:
            wordlist = "wordlists/common.txt"
        
        cmd = [
            'ffuf',
            '-w', wordlist,
            '-u', f"{self.target_url}/FUZZ",
            '-t', str(threads),
            '-o', str(output_file),
            '-of', 'json',
            '-mc', '200,204,301,302,307,401,403,500,501,502,503',
            '-fs', '0',
            '-maxtime', '300',  # Maximum 5 minutes
            '-rate', '100'      # Rate limiting to avoid overwhelming target
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
            
            results = {
                "tool": "ffuf",
                "target": self.target_url,
                "timestamp": self.timestamp,
                "status": "completed",
                "output_file": str(output_file),
                "stdout": result.stdout,
                "stderr": result.stderr,
                "return_code": result.returncode
            }
            
            # Parse JSON results
            if os.path.exists(output_file):
                with open(output_file, 'r') as f:
                    ffuf_data = json.load(f)
                    results["discovered"] = ffuf_data.get("results", [])
            
            self.results["ffuf"] = results
            
            print(f"[+] ffuf completed. Results saved to {output_file}")
            return results
            
        except subprocess.TimeoutExpired:
            print("[-] ffuf timed out")
            return {"error": "timeout"}
        except Exception as e:
            print(f"[-] Error running ffuf: {e}")
            return {"error": str(e)}
    
    def run_all_tools(self, wordlist: str = None, threads: int = 10) -> Dict[str, Any]:
        """Run all available discovery tools"""
        print(f"[+] Starting comprehensive discovery on {self.target_url}")
        print(f"[+] Using wordlist: {wordlist or 'default'}")
        print(f"[+] Threads: {threads}")
        
        # Run tools in parallel
        threads_list = []
        
        # gobuster thread
        gobuster_thread = threading.Thread(target=self.run_gobuster, args=(wordlist, threads))
        threads_list.append(gobuster_thread)
        
        # dirb thread
        dirb_thread = threading.Thread(target=self.run_dirb, args=(wordlist,))
        threads_list.append(dirb_thread)
        
        # ffuf thread
        ffuf_thread = threading.Thread(target=self.run_ffuf, args=(wordlist, threads))
        threads_list.append(ffuf_thread)
        
        # Start all threads
        for thread in threads_list:
            thread.start()
        
        # Wait for all threads to complete
        for thread in threads_list:
            thread.join()
        
        # Generate comprehensive report
        self.generate_report()
        
        return self.results
    
    def generate_report(self):
        """Generate a comprehensive report of all discoveries"""
        report_file = self.output_dir / f"discovery_report_{self.timestamp}.json"
        
        # Collect all discovered paths
        all_discovered = set()
        for tool, result in self.results.items():
            if "discovered" in result:
                for item in result["discovered"]:
                    if isinstance(item, dict):
                        # Handle ffuf results
                        url = item.get('url', '')
                        if url:
                            path = url.replace(self.target_url, '').lstrip('/')
                            if path:
                                all_discovered.add(path)
                    else:
                        # Handle gobuster/dirb results
                        all_discovered.add(str(item))
        
        report = {
            "target": self.target_url,
            "timestamp": self.timestamp,
            "summary": {
                "total_discovered": len(all_discovered),
                "tools_used": list(self.results.keys()),
                "all_discovered": list(all_discovered)
            },
            "detailed_results": self.results
        }
        
        with open(report_file, 'w') as f:
            json.dump(report, f, indent=2)
        
        print(f"[+] Comprehensive report saved to {report_file}")
        print(f"[+] Total discovered paths: {len(all_discovered)}")
        
        return report

def main():
    parser = argparse.ArgumentParser(description="Directory/File Discovery Tool")
    parser.add_argument("target", help="Target URL to scan")
    parser.add_argument("-w", "--wordlist", help="Wordlist file path")
    parser.add_argument("-t", "--threads", type=int, default=10, help="Number of threads")
    parser.add_argument("-o", "--output", default="discovery_results", help="Output directory")
    parser.add_argument("--tool", choices=["gobuster", "dirb", "ffuf", "all"], 
                       default="all", help="Specific tool to use")
    
    args = parser.parse_args()
    
    # Create discovery tool instance
    discovery = DiscoveryTool(args.target, args.output)
    
    # Run specified tool(s)
    if args.tool == "all":
        discovery.run_all_tools(args.wordlist, args.threads)
    elif args.tool == "gobuster":
        discovery.run_gobuster(args.wordlist, args.threads)
    elif args.tool == "dirb":
        discovery.run_dirb(args.wordlist)
    elif args.tool == "ffuf":
        discovery.run_ffuf(args.wordlist, args.threads)

if __name__ == "__main__":
    main()
