from getpass import getpass

import httpx


def main() -> None:
    username = input("Username OWNER: ").strip()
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

        if login_response.status_code != 200:
            print(login_response.json())
            return

        create_response = client.post(
            "http://127.0.0.1:8000/api/v1/bots",
            json={
                "bot_key": "payment",
                "name": "VIRALINMAS Payment Bot",
                "bot_type": "payment",
                "telegram_bot_id": None,
                "username": None,
            },
        )

        print("Create bot:", create_response.status_code)
        print("Response:", create_response.json())

        bots_response = client.get(
            "http://127.0.0.1:8000/api/v1/bots"
        )

        print("List bots:", bots_response.status_code)
        print("Bots:", bots_response.json())


if __name__ == "__main__":
    main()