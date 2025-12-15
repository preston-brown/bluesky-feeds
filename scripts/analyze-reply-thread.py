from __future__ import annotations

from collections import namedtuple
from dataclasses import dataclass
import os
import time

from atproto import Client

import config
from database import Post


class Node:

    def __init__(self, value):
        self._value = value
        self._parent = None
        self._children = []

    @property
    def value(self):
        return self._value

    @property
    def parent(self):
        return self._parent

    @property
    def children(self):
        return self._children

    def add_child(self, child: Node):
        if child._parent is not None:
            raise Exception("Node already has a parent")
        child._parent = self
        self._children.append(child)


bluesky_client = Client()
bluesky_client.login(os.environ['BLUESKY_USERNAME'], os.environ['BLUESKY_PASSWORD'])


def get_parent_uri(post_uri):
    post = bluesky_client.get_posts([post_uri])['posts'][0]
    # record = post['record']
    # return record['reply']['parent']['uri']
    if post.record.reply:
        return post.record.reply.parent.uri
    return None


@dataclass
class Reply:
    uri: str
    author: str

replies = {}


def process_post(post_uri):
    if post_uri in replies:
        return
    posts = bluesky_client.get_posts([post_uri])['posts']
    if posts:
        post = posts[0]
        print(post)
        exit()
        author = post['author']['did']
        replies[post_uri] = Node(Reply(post_uri, author))
        parent_uri = get_parent_uri(post_uri)
        if parent_uri is not None:
            process_post(parent_uri)
            replies[parent_uri].add_child(replies[post_uri])
    else:
        print(f'Post not found: {post_uri}')


def print_tree(node: Node, indent=0):
    tabs = '\t' * indent
    print(f'{tabs}{node.value.uri}')
    for child in node.children:
        print_tree(child, indent + 1)



uri = 'at://did:plc:4kxfchcbnl7keoyybkoy7i32/app.bsky.feed.post/3m7fxd4o64k2t'
post = bluesky_client.get_posts([uri])['posts'][0]

while uri:
    post = bluesky_client.get_posts([uri])['posts'][0]
    parent_uri = post.record.reply.parent.uri if post.record.reply else None
    print(post.author.did)
    print(post.uri)
    print(post.cid)
    print(parent_uri)
    print('---------------')
    uri = parent_uri