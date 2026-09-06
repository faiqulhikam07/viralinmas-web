from getpass import getpass

import httpx


def main() -> None:
    username = input("Username: ").strip()
    password = getpass("Password: ")

    with httpx.Client() as client:
        login_response = client.post(
            "http://127.0.0.1:8000/api/v1/auth/login",
            json={
                "username": username,
                "password": password,
            },
        )

        print("Login:", login_response.status_code)

        owner_response = client.get(
            "http://127.0.0.1:8000/api/v1/auth/owner-check"
        )

        print("Owner check:", owner_response.status_code)
        bots_response = client.get(
            "http://127.0.0.1:8000/api/v1/bots"
        )

        print("Bots status:", bots_response.status_code)
        print("Bots response:", bots_response.json())
        print("Response:", owner_response.json())

        r=client.get("http://127.0.0.1:8000/api/v1/bots/monitoring/summary")
        print("Summary:",r.status_code,r.text)

        r=client.get("http://127.0.0.1:8000/api/v1/dashboard/summary")
        print("Dashboard:",r.status_code,r.text)


if __name__ == "__main__":
    main()
