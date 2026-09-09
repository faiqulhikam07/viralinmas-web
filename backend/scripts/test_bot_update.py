from getpass import getpass
import httpx

u=input("OWNER: "); p=getpass("Password: ")
with httpx.Client() as c:
    c.post("http://127.0.0.1:8000/api/v1/auth/login",json={"username":u,"password":p})
    for active in (False,True):
        r=c.patch("http://127.0.0.1:8000/api/v1/bots/1",json={"is_active":active})
        print("active =",active,"→",r.status_code,r.json()["data"]["is_active"])