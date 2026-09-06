from getpass import getpass
import httpx

u=input("OWNER: "); p=getpass("Password: ")
with httpx.Client() as c:
    print("Login:",c.post("http://127.0.0.1:8000/api/v1/auth/login",json={"username":u,"password":p}).status_code)

    r=c.get("http://127.0.0.1:8000/api/v1/admins")
    print("List:",r.status_code,[(x["username"],x["role"],x["is_active"]) for x in r.json()["data"]])

    for active in (False,True):
        r=c.patch("http://127.0.0.1:8000/api/v1/admins/2",json={"is_active":active})
        print("admin1 active =",active,"→",r.status_code,r.json()["data"]["is_active"])