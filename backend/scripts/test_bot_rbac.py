from getpass import getpass

import httpx


def main() -> None:
    username = input("Username ADMIN: ").strip()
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

        bots_response = client.get(
            "http://127.0.0.1:8000/api/v1/bots"
        )

        print("GET bots:", bots_response.status_code)

        create_response = client.post(
            "http://127.0.0.1:8000/api/v1/bots",
            json={
                "bot_key": "media-test",
                "name": "Media Test",
                "bot_type": "media",
                "telegram_bot_id": None,
                "username": None,
            },
        )

        print("POST bots:", create_response.status_code)
        print("POST response:", create_response.json())


if __name__ == "__main__":
    main()