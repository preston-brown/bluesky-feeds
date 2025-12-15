import argparse
import os
import time

from atproto import Client
from dotenv import load_dotenv

load_dotenv()
username=os.environ['BLUESKY_USERNAME']
password=os.environ['BLUESKY_PASSWORD']

client = Client()
client.login(username, password)

uri = 'at://did:plc:fzhxmenx7hzqw4zd4mhbwezo/app.bsky.feed.post/3lhhzvkyoh22v'
resp = client.get_posts(uris=[uri])
post_view = resp.posts[0]
likes = post_view.like_count
print(likes)
