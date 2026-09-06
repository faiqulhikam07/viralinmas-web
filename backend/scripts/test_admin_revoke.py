from getpass import getpass
import httpx

op=getpass("Password OWNER: "); ap=getpass("Password admin1: ")
with httpx.Client() as owner, httpx.Client() as admin:
    print("ADMIN login:",admin.post("http://127.0.0.1:8000/api/v1/auth/login",json={"username":"admin1","password":ap}).status_code)
    print("OWNER login:",owner.post("http://127.0.0.1:8000/api/v1/auth/login",json={"username":"masvir","password":op}).status_code)
    print("ADMIN before:",admin.get("http://127.0.0.1:8000/api/v1/bots").status_code)
    print("Disable:",owner.patch("http://127.0.0.1:8000/api/v1/admins/2",json={"is_active":False}).status_code)
    print("ADMIN after:",admin.get("http://127.0.0.1:8000/api/v1/bots").status_code)
    print("Reactivate:",owner.patch("http://127.0.0.1:8000/api/v1/admins/2",json={"is_active":True}).status_code)