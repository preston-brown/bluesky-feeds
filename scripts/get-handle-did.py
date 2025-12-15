import argparse
import os
import time

from atproto import Client
from dotenv import load_dotenv

argparser = argparse.ArgumentParser()
argparser.add_argument('user_handle')
args = argparser.parse_args()

load_dotenv()
username=os.environ['HANDLE']
password=os.environ['PASSWORD']

client = Client()
client.login(username, password)

#user_handle = "gremlin9278.bsky.social"
#print(user_handle, type(user_handle))

resp = client.resolve_handle(args.user_handle)
did = resp["did"]

print(f"DID: {did}")
