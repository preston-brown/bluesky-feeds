import os
import time

from atproto import Client
from dotenv import load_dotenv

load_dotenv()


def get_all_follows(handle: str, username: str, password: str):
    client = Client()
    client.login(username, password)
    cursor = None

    while True:
        data = client.get_follows(
            actor=handle,
            limit=100,
            cursor=cursor
        )

        for item in data.follows:
            yield item

        cursor = data.cursor
        if not cursor:
            break
        time.sleep(0.1) 



all_follows = get_all_follows(
    handle="ebenezer-drumlin.bsky.social",
    username=os.environ.get('HANDLE'),
    password=os.environ.get('PASSWORD')
)

for x in all_follows:
    print(x['did'])
    #input()
