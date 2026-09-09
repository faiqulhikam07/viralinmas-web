from getpass import getpass
import httpx

u=input("ADMIN: "); p=getpass("Password: ")
with httpx.Client() as c:
    print("Login:", c.post("http://127.0.0.1:8000/api/v1/auth/login",json={"username":u,"password":p}).status_code)
    r=c.get("http://127.0.0.1:8000/api/v1/bots/1")
    print("GET:",r.status_code)
    print(r.json())
