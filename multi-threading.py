import threading
import time


#Import Libraries
from collections import defaultdict
import requests
import csv

# Credintials
loginData = {
    "loginName": "av",
    "password": "ashishOpen1@",
    "domainName": "openspecimen"
}

# CP Id to extract Participants
getCprs = {
    "cpId": 4,
    "maxResults": 10
}

# Resources
baseUrl = "https://test.openspecimen.org/rest/ng/"
loginUrl = baseUrl + "sessions"



# Get Participant ID and Visits data
with requests.Session() as session:
    loginResponse = session.post(loginUrl, json=loginData, headers={"Content-Type": "application/json"})
    
    # Check if login is successful
    if loginResponse.status_code != 200:
        print("Login failed. Status code:", loginResponse.status_code)
        exit()
        
    token = loginResponse.json()["token"]



def worker(task_name, duration):
    thread_name = threading.current_thread().name
    print(f"[START] {thread_name} → {task_name}")
    time.sleep(duration)
    print(f"[END]   {thread_name} → {task_name}")

threads = []

# Create 3 threads
for i in range(3):
    t = threading.Thread(
        target=worker,
        args=(f"Task-{i+1}", 2),
        name=f"Thread-{i+1}"
    )
    threads.append(t)
    t.start()

# Wait for all threads to finish
for t in threads:
    t.join()

print("All threads completed.")

