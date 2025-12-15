import os

from dotenv import load_dotenv

from atproto import Client

load_dotenv()

client = Client()
client.login(os.environ['BLUESKY_USERNAME'], os.environ['BLUESKY_PASSWORD'])

uri = 'at://did:plc:7vj2towokzui3hgna5u5u46f/app.bsky.feed.post/3m7elhycpd22h'
response = client.get_posts([uri])
#for v in vars(response.posts[0]):
#    print(v)
print(response.posts[0].uri)