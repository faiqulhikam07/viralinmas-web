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

        print("Login status:", login_response.status_code)
        print("Cookie:", "ADA" if client.cookies.get("viralinmas_session") else "TIDAK ADA")

        me_before = client.get(
            "http://127.0.0.1:8000/api/v1/auth/me"
        )

        print("ME sebelum logout:", me_before.status_code)

        logout_response = client.post(
            "http://127.0.0.1:8000/api/v1/auth/logout"
        )

        print("Logout status:", logout_response.status_code)
        print("Logout response:", logout_response.json())

        me_after = client.get(
            "http://127.0.0.1:8000/api/v1/auth/me"
        )

        print("ME setelah logout:", me_after.status_code)
        print("ME response:", me_after.json())


if __name__ == "__main__":
    main()