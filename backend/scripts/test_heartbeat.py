from getpass import getpass
import httpx

s=getpass("Heartbeat secret: ")
r=httpx.post("http://127.0.0.1:8000/api/v1/bots/payment/heartbeat",
    headers={"X-Heartbeat-Secret":s},json={"status":"online"})
print("Status:",r.status_code)
print(r.json())