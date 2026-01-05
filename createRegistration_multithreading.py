import requests
import json
import threading
import time
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from requests.adapters import HTTPAdapter
from urllib3.util import Retry
# --- CONFIGURATION (Move to Env Vars in Prod) ---
LOGIN_DATA = {"loginName": "ashish_f1", "password": "Login@123", "domainName": "openspecimen"}
BASE_URL = "https://test.openspecimen.org/rest/ng/"
TEMPLATE_FILE = "/home/av/Documents/Python/registration_template.json"
TOKEN_FILE = "/home/av/Documents/Python/os_token.json"
class OpenSpecimenClient:
    def __init__(self):
        self.session = requests.Session()
        
        # Configure Retries
        retry_strategy = Retry(
            total=3,                          # Number of retries
            backoff_factor=10,                # Wait times: 1s, 2s, 4s
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["POST"]          # Allow retrying POST for registrations
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("https://", adapter)
        self.session.mount("http://", adapter)
        
        self.session.headers.update({"Content-Type": "application/json"})
        self.token = self.load_or_login()
        with open(TEMPLATE_FILE, 'r') as f:
            self.template = json.load(f)
    def load_or_login(self, force=False):
        if not force and os.path.exists(TOKEN_FILE):
            try:
                with open(TOKEN_FILE, 'r') as f:
                    return json.load(f).get("token")
            except: pass
        
        print("🔑 Authenticating...")
        resp = self.session.post(f"{BASE_URL}sessions", json=LOGIN_DATA)
        if resp.status_code == 200:
            token = resp.json().get("token")
            with open(TOKEN_FILE, 'w') as f:
                json.dump({"token": token, "ts": time.time()}, f)
            return token
        raise Exception(f"Login Failed: {resp.status_code}")
    def create_reg(self, reg_num, cp_id):
        start = time.time()
        thread_name = threading.current_thread().name
        payload = {**self.template, "cpId": cp_id}
        headers = {"X-OS-API-TOKEN": self.token}
        
        try:
            resp = self.session.post(f"{BASE_URL}collection-protocol-registrations/", json=payload, headers=headers)
            
            if resp.status_code == 401:
                self.token = self.load_or_login(force=True)
                return self.create_reg(reg_num, cp_id)
                
            success = resp.status_code == 200
            data = resp.json()
            print(f"[{thread_name}] {'✓' if success else '✗'} Reg #{reg_num} (CP:{cp_id}) - {resp.status_code}")
            
            return {
                "num": reg_num, "cp_id": cp_id, "success": success, "thread": thread_name,
                "ppid": data.get("ppid", "N/A") if success and isinstance(data, dict) else "N/A", 
                "time": time.time() - start, 
                "err": f"Status {resp.status_code}: {resp.text}" if not success else None
            }
        except Exception as e:
            return {"num": reg_num, "cp_id": cp_id, "success": False, "thread": thread_name, "err": str(e), "time": time.time() - start}
def main():
    print("="*60 + "\nOpenSpecimen Optimized Creator\n" + "="*60)
    try:
        count = int(input("Registrations: "))
        threads = int(input("Threads: "))
        cp_ids = [int(x.strip()) for x in input("CP_IDs (comma-sep): ").split(',')]
    except: return print("Invalid input.")
    client = OpenSpecimenClient()
    start_time = time.time()
    with ThreadPoolExecutor(max_workers=threads, thread_name_prefix="Worker") as exec:
        futures = [exec.submit(client.create_reg, i+1, cp_ids[i % len(cp_ids)]) for i in range(count)]
        results = [f.result() for f in as_completed(futures)]
    # Summary Reporting
    successes = [r for r in results if r['success']]
    failures = [r for r in results if not r['success']]
    if successes:
        print(f"\n{'Reg #':<8} {'Thread':<15} {'CP_ID':<10} {'PPID':<15} {'Time':<10}")
        print("-" * 60)
        for r in sorted(successes, key=lambda x: x['num']):
            print(f"{r['num']:<8} {r['thread']:<15} {r['cp_id']:<10} {r['ppid']:<15} {r['time']:<10.2f}")
    if failures:
        print("\nFailures:")
        for r in failures: print(f"  #{r['num']}: {r['err']}")
    print(f"\nTotal Time: {time.time() - start_time:.2f}s | Success: {len(successes)} | Failed: {len(failures)}")
if __name__ == "__main__":
    main()
