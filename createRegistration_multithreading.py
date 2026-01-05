# Import Libraries
import requests
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import time
import os

# Credentials
loginData = {
    "loginName": "ashish_f1",
    "password": "Login@123",
    "domainName": "openspecimen"
}

# Load Registration Data Template from JSON file
TEMPLATE_FILE = "/home/av/Documents/Python/registration_template.json"
TOKEN_FILE = "/home/av/Documents/Python/os_token.json"

# Load the template
try:
    with open(TEMPLATE_FILE, 'r') as f:
        registrationDataTemplate = json.load(f)
    print(f"✓ Loaded registration template from: {TEMPLATE_FILE}")
except FileNotFoundError:
    print(f"✗ Error: Template file not found at {TEMPLATE_FILE}")
    exit(1)
except json.JSONDecodeError as e:
    print(f"✗ Error: Invalid JSON in template file: {e}")
    exit(1)

# Resources
baseUrl = "https://test.openspecimen.org/rest/ng/"
loginUrl = baseUrl + "sessions"
registrationUrl = baseUrl + "collection-protocol-registrations/"


# Thread-safe counter for tracking progress
lock = threading.Lock()
successful_registrations = 0
failed_registrations = 0


def get_token(force_refresh=False):
    """
    Retrieve token from file or login if necessary.
    """
    if not force_refresh and os.path.exists(TOKEN_FILE):
        try:
            with open(TOKEN_FILE, 'r') as f:
                data = json.load(f)
                return data.get("token")
        except (json.JSONDecodeError, IOError):
            pass

    # Perform Login
    print("🔑 Authenticating with OpenSpecimen...")
    try:
        response = requests.post(loginUrl, json=loginData, headers={"Content-Type": "application/json"})
        if response.status_code == 200:
            token = response.json().get("token")
            with open(TOKEN_FILE, 'w') as f:
                json.dump({"token": token, "updated_at": time.time()}, f)
            print("✓ New token saved to file.")
            return token
        else:
            print(f"✗ Login failed. Status: {response.status_code}")
            return None
    except Exception as e:
        print(f"✗ Login error: {str(e)}")
        return None


def create_registration(registration_number, cp_id, token):
    """
    Create a single participant registration using a provided token.
    """
    global successful_registrations, failed_registrations
    
    thread_id = threading.get_ident()  # Get OS thread ID
    reg_start_time = time.time()  # Track start time for this registration
    
    try:
        # Prepare registration data (copy template to avoid mutation)
        registrationData = json.loads(json.dumps(registrationDataTemplate))
        # Set the CP_ID for this registration
        registrationData["cpId"] = cp_id
        
        # Create registration
        headers = {
            "Content-Type": "application/json",
            "X-OS-API-TOKEN": token
        }
        
        # We use a single request instead of a full Session for simplicity when reusing tokens
        registrationResponse = requests.post(registrationUrl, json=registrationData, headers=headers)
            
        if registrationResponse.status_code == 200:
            reg_end_time = time.time()
            time_taken = reg_end_time - reg_start_time
            response_data = registrationResponse.json()
            ppid = response_data.get("ppid", "N/A")
            participant_id = response_data.get("id", "N/A")
            
            print(f"[{thread_id}] ✓ Registration #{registration_number} created successfully! CP_ID: {cp_id}, PPID: {ppid}, ID: {participant_id}, Time: {time_taken:.2f}s")
            
            with lock:
                successful_registrations += 1
            
            return {
                "registration_number": registration_number,
                "status": "success",
                "ppid": ppid,
                "id": participant_id,
                "thread_id": thread_id,
                "cp_id": cp_id,
                "response": response_data,
                "time_taken": time_taken
            }
        else:
            reg_end_time = time.time()
            time_taken = reg_end_time - reg_start_time
            print(f"[{thread_id}] ✗ Registration #{registration_number} failed. Status: {registrationResponse.status_code}, Time: {time_taken:.2f}s")
            
            with lock:
                failed_registrations += 1
            
            return {
                "registration_number": registration_number,
                "status": "failed",
                "thread_id": thread_id,
                "error": f"Status {registrationResponse.status_code}: {registrationResponse.text}",
                "time_taken": time_taken
            }
                
    except Exception as e:
        reg_end_time = time.time()
        time_taken = reg_end_time - reg_start_time
        print(f"[{thread_id}] ✗ Exception for registration #{registration_number}: {str(e)}, Time: {time_taken:.2f}s")
        
        with lock:
            failed_registrations += 1
        
        return {
            "registration_number": registration_number,
            "status": "failed",
            "thread_id": thread_id,
            "error": str(e),
            "time_taken": time_taken
        }


def main():
    """
    Main function to handle user input and coordinate multi-threaded registration creation.
    """
    global successful_registrations, failed_registrations
    
    print("=" * 60)
    print("OpenSpecimen Multi-Threaded Registration Creator")
    print("=" * 60)
    
    # Get user input
    try:
        num_registrations = int(input("\nEnter the number of registrations to create: "))
        num_threads = int(input("Enter the number of threads to spawn: "))
        cp_ids_input = input("Enter CP_IDs (comma-separated, e.g., 12918,12919,12920): ")
        
        # Parse CP_IDs
        cp_ids = [int(cp_id.strip()) for cp_id in cp_ids_input.split(',')]
        
        if num_registrations <= 0 or num_threads <= 0:
            print("Error: Number of registrations and threads must be positive integers.")
            return
        
        if len(cp_ids) == 0:
            print("Error: At least one CP_ID must be provided.")
            return
            
    except ValueError as e:
        print(f"Error: Please enter valid values. {str(e)}")
        return
    
    print(f"\n{'─' * 60}")
    print(f"Creating {num_registrations} registration(s) using {num_threads} thread(s)...")
    print(f"CP_IDs to use: {', '.join(map(str, cp_ids))}")
    print(f"{'─' * 60}\n")
    
    # Get valid token
    token = get_token()
    if not token:
        print("Error: Could not obtain a valid authentication token. Exiting.")
        return

    # Record start time
    start_time = time.time()
    
    # Create thread pool and execute registrations
    results = []
    with ThreadPoolExecutor(max_workers=num_threads, thread_name_prefix="Thread") as executor:
        # Submit all registration tasks with CP_IDs distributed evenly
        futures = {}
        for i in range(num_registrations):
            # Distribute CP_IDs evenly using modulo
            cp_id = cp_ids[i % len(cp_ids)]
            futures[executor.submit(create_registration, i+1, cp_id, token)] = i+1
        
        # Wait for all tasks to complete
        for future in as_completed(futures):
            result = future.result()
            results.append(result)
    
    # Show successful registrations in table format
    if successful_registrations > 0:
        print(f"\n{'=' * 60}")
        print("Successful Registrations:")
        print(f"{'=' * 60}")
        print(f"{'Thread ID':<20} {'CP_ID':<10} {'PPID':<15} {'Time (s)':<10}")
        print(f"{'─' * 60}")
        
        # Collect and sort all successful results
        successful_results = [r for r in results if r["status"] == "success"]
        # Sort by registration_number
        successful_results.sort(key=lambda x: x.get("registration_number", 0))
        
        # Display each registration in table format
        for result in successful_results:
            thread_id = result.get("thread_id", "Unknown")
            cp_id = result.get("cp_id", "N/A")
            ppid = result.get("ppid", "N/A")
            time_taken = result.get("time_taken", 0)
            print(f"{str(thread_id):<20} {str(cp_id):<10} {ppid:<15} {time_taken:<10.2f}")
        
        print()
    
    # Show details of failed registrations
    if failed_registrations > 0:
        print(f"\n{'=' * 60}")
        print("Failed Registrations Details:")
        print(f"{'=' * 60}")
        for result in results:
            if result["status"] == "failed":
                thread_id = result.get("thread_id", "Unknown")
                time_taken = result.get("time_taken", 0)
                print(f"  Thread {thread_id} - Registration #{result['registration_number']}:")
                print(f"    Error: {result.get('error', 'Unknown error')}")
                print(f"    Time: {time_taken:.2f}s")
                print()
    
    # Calculate and display total time taken
    end_time = time.time()
    total_time = end_time - start_time
    print(f"\n{'=' * 60}")
    print(f"Total Time Taken: {total_time:.2f} seconds")
    print(f"{'=' * 60}\n")


if __name__ == "__main__":
    main()
