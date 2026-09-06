from getpass import getpass
import httpx

p=getpass("Password admin1: ")
with httpx.Client() as c:
    c.post("http://127.0.0.1:8000/api/v1/auth/login",json={"username":"admin1","password":p})
    r=c.get("http://127.0.0.1:8000/api/v1/admins")
    print(r.status_code,r.json())