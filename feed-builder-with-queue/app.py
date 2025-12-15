from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import datetime, timedelta, timezone
import functools
import heapq
import json
import logging
import os
import pprint
from queue import Queue
import random
from threading import Thread
import time
import uuid

from fastapi import FastAPI, WebSocket
from fastapi import WebSocket, WebSocketDisconnect
import requests
import uvicorn

from atproto import Client
from atproto import AtUri, CAR, firehose_models, FirehoseSubscribeReposClient, models, parse_subscribe_repos_message
from atproto_firehose.firehose import SubscribeReposMessage
from atproto.exceptions import FirehoseError

import config
from database import db, Post, Item

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)

start_time = time.time()

bluesky_client = Client()
bluesky_client.login(os.environ['BLUESKY_USERNAME'], os.environ['BLUESKY_PASSWORD'])


class BlueskyUserService:

    @functools.cache
    def get_user_handle(self, did):
        response = requests.get(f'https://plc.directory/{did}')
        if response.ok:
            try:
                handle = response.json()['alsoKnownAs'][0]
                return handle[5:] if handle.startswith('at://') else handle
            except Exception:
                pass
        return did


bluesky_user_service = BlueskyUserService()


class WebSocketConnectionManager:
    def __init__(self):
        self.active_connections: list[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)

    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)

    async def broadcast(self, message: str):
        for ws in self.active_connections:
            try:
                await ws.send_text(message)
            except WebSocketDisconnect:
                self.disconnect(ws)


app = FastAPI()
ws_connection_manager = WebSocketConnectionManager()


@app.get("/posts")
def get_blah(limit: int = 30, cursor: str = ''):
    logging.info(f'Resuming after cursor: {cursor}')
    most_liked_posts = [{'type': 'most_liked_post', 'post': post} for post in regular_post_stack.get_most_liked(limit)]
    most_recent_posts = [{'type': 'most_recent_post', 'post': post} for post in regular_post_stack.get_most_recent(limit)]
    most_liked_replies = [{'type': 'most_liked_reply', 'post': post} for post in reply_tree.get_most_liked(limit)]
    most_liked_reposts = [{'type': 'most_liked_repost', 'post': post} for post in repost_stack.get_most_liked(limit)]
    sources = [most_liked_posts, most_recent_posts, most_liked_replies, most_liked_reposts]
    uris, authors, posts = set(), set(), []
    while True:
        if len(posts) >= limit or not any(sources):
            break
        weights = [1 if source else 0 for source in sources]
        source = random.choices(sources, weights)[0]
        item = source.pop(0)
        if item['type'] == 'most_liked_repost':
            uri = item['post'].original_uri
            author = item['post'].original_author
            repost_uri = item['post'].repost_uri
        else:
            uri = item['post'].uri
            author = item['post'].author
            repost_uri = None
        if uri not in uris and author not in authors:
            uris.add(uri)
            authors.add(author)
            posts.append({'type': item['type'], 'uri': uri, 'repost_uri': repost_uri})
    cursor = f"{int(time.time() * 1000)}::{str(uuid.uuid4())}"
    regular_post_stack.mark_seen(uris)
    repost_stack.mark_seen(uris)
    reply_tree.mark_seen(uris)
    logging.info(f'Returning {len(posts)} posts with cursor {cursor}')
    return {
        'posts': posts,
        'cursor': cursor,
    }


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_connection_manager.connect(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        logging.warn('Disconnecting')
        ws_connection_manager.disconnect(ws)


_FOLLOWED_AUTHORS = set()
messages_received = 0

with open('follows.txt', encoding='utf-16') as f:
    for line in f.readlines():
        _FOLLOWED_AUTHORS.add(line.strip())

logging.info("loaded authors")


class ReplyTreeNode:

    def __init__(self, uri, author, parent: ReplyTreeNode, likes=0):
        self._uri = uri
        self._author = author
        self._likes = likes
        self._parent = parent
        self._children = []
        self._created_at = datetime.now(timezone.utc)
        self._seen = False
        self._ignore = False
        if parent is not None:
            parent._children.append(self)

    def increment_likes(self):
        self._likes += 1

    def is_leaf(self):
        return len(self._children) == 0

    def is_root(self):
        return self._parent is None

    @property
    def author(self):
        return self._author

    @property
    def created_at(self):
        return self._created_at

    @property
    def depth(self):
        return 1 + (self._parent.depth if self._parent else 0)

    @property
    def ignore(self):
        return self._ignore

    @ignore.setter
    def ignore(self, value: bool):
        self._ignore = value
        Item.update(ignore=value).where(Item.uri == self._uri).execute()

    @property
    def likes(self):
        return self._get_total_likes(self._author)

    @property
    def parent(self):
        return self._parent

    @property
    def seen(self):
        return self._seen

    @seen.setter
    def seen(self, value: bool):
        self._seen = value
        Item.update(seen=value).where(Item.uri == self._uri).execute()

    @property
    def uri(self):
        return self._uri

    def _get_total_likes(self, author):
        a = self._likes if self._author == author and not self.seen and not self.ignore else 0
        b = self._parent._get_total_likes(author) if self._parent else 0
        return a + b


class ReplyTree:

    def __init__(self):
        self._node_map: dict[str, ReplyTreeNode] = {}

    def add_reply(self, uri):
        if uri in self._node_map:
            return
        item = Item.select().where(Item.uri == uri)[0]
        parent_node = self._get_node(item.parent_uri) if item.parent_uri else None
        node = ReplyTreeNode(uri, item.author, parent_node, item.likes)
        self._node_map[uri] = node

    def get_nodes(self):
        return self._node_map.values()

    def get_most_liked(self, n):
        nodes = [node for node in self._node_map.values() if node.is_leaf() and not node.seen and not node.ignore]
        return [node for node in heapq.nlargest(n, nodes, key=lambda x: x.likes)]

    def increment_likes(self, uri):
        if uri in self._node_map:
            self._node_map[uri].increment_likes()

    def mark_seen(self, uris):
        for uri in uris:
            if uri in self._node_map:
                node = self._node_map[uri]
                node.seen = True
                Item.update(seen=True).where(Item.uri == uri).execute()
                self._mark_parents_ignored(node)

    def get_telemetry(self):
        node_count = leaf_count = root_count = unseen_leaf_count = 0
        for node in self._node_map.values():
            node_count += 1
            root_count += (1 if node.is_root() else 0)
            leaf_count += (1 if node.is_leaf() else 0)
            unseen_leaf_count += (1 if node.is_leaf() and not node.seen and not node.ignore else 0)
        top = [{
            'uri': node.uri,
            'rkey': node.uri.split('/')[-1],
            'author': bluesky_user_service.get_user_handle(node.author),
            'likes': node.likes,
        } for node in self.get_most_liked(5)]
        return {
            'node_count': node_count,
            'leaf_count': leaf_count,
            'root_count': root_count,
            'available_count': unseen_leaf_count,
            'top': top
        }

    def _get_node(self, uri):
        if uri in self._node_map:
            return self._node_map[uri]
        items = Item.select().where(Item.uri == uri)
        if not items:
            logging.warning(f'URI not found: {uri}')
            return None
        item = items[0]
        parent_node = self._get_node(item.parent_uri) if item.parent_uri else None
        node = ReplyTreeNode(uri, item.author, parent_node)
        self._node_map[uri] = node
        return node

    def _mark_parents_ignored(self, node: ReplyTreeNode):
        parent = node.parent
        while parent is not None:
            if parent.author == node.author:
                parent.ignore = True
                Item.update(ignore=True).where(Item.uri == parent.uri).execute()
            parent = parent.parent


reply_tree = ReplyTree()

# TODO I'm not sure the likes are being assigned correctly here
existing_replies = Item.select().where(Item.seen == False, Item.ignore == False, Item.type == 'reply').order_by(Item.indexed_at)
logging.info(f'Existing replies: {len(existing_replies)}')
for reply in existing_replies:
    reply_tree.add_reply(reply.uri)

logging.info("loaded reply tree")


class RegularPost:

    def __init__(self, uri: str, author: str, likes, created_at):
        self._uri = uri
        self._author = author
        self._likes = likes
        self._created_at = created_at
        self._seen = False
        self._ignore = False

    def increment_likes(self):
        self._likes += 1

    @property
    def author(self):
        return self._author

    @property
    def created_at(self):
        return self._created_at

    @property
    def ignore(self):
        return self._ignore

    @ignore.setter
    def ignore(self, value: bool):
        self._ignore = value
        Item.update(ignore=value).where(Item.uri == self._uri).execute()

    @property
    def likes(self):
        return self._likes

    @property
    def seen(self):
        return self._seen

    @seen.setter
    def seen(self, value: bool):
        self._seen = value
        Item.update(seen=value).where(Item.uri == self._uri).execute()

    @property
    def uri(self):
        return self._uri


class RegularPostStack:

    def __init__(self):
        self._dict: dict[str, RegularPost] = {}
        self._max_size = 0

    def get_telemetry(self):
        most_recent = [
            {
                'uri': node.uri,
                'rkey': node.uri.split('/')[-1],
                'author': bluesky_user_service.get_user_handle(node.author),
                'likes': node.likes
            }
            for node in self.get_most_recent(5)
        ]
        most_liked = [
            {
                'uri': node.uri,
                'rkey': node.uri.split('/')[-1],
                'author': bluesky_user_service.get_user_handle(node.author),
                'likes': node.likes
            }
            for node in self.get_most_liked(5)
        ]
        return {
            'size': len(self._dict),
            'max_size': self._max_size,
            'most_recent': most_recent,
            'most_liked': most_liked,
        }

    def get_most_liked(self, n) -> list[RegularPost]:
        posts = [post for post in self._dict.values() if not post.seen and not post.ignore]
        result = [post for post in heapq.nlargest(n, posts, key=lambda x: x.likes)]
        return result

    def get_most_recent(self, n) -> list[RegularPost]:
        posts = [post for post in self._dict.values() if not post.seen and not post.ignore]
        return [post for post in heapq.nlargest(n, posts, key=lambda x: x.created_at)]

    def increment_likes(self, uri):
        if uri in self._dict:
            self._dict[uri].increment_likes()

    def mark_seen(self, uris):
        for uri in uris:
            if uri in self._dict:
                self._dict[uri].seen = True
                del self._dict[uri]

    def add(self, uri: str):
        if uri in self._dict:
            return
        item = Item.select().where(Item.uri == uri)[0]
        post = RegularPost(uri, item.author, item.likes, item.indexed_at)
        self._dict[uri] = post
        self._max_size = max(self._max_size, len(self._dict))


regular_post_stack = RegularPostStack()

for post in Item.select().where(Item.seen == False, Item.ignore == False, Item.type == 'post'):
    regular_post_stack.add(post.uri)

logging.info("loaded regular post stack")


class Repost:

    def __init__(self, original_uri: str, original_author: str, repost_uri: str, repost_author: str, likes: int, created_at: datetime):
        self._original_uri = original_uri
        self._original_author = original_author
        self._repost_uri = repost_uri
        self._repost_author = repost_author
        self._likes = likes
        self._created_at = created_at
        self._seen = False
        self._ignore = False

    def increment_likes(self):
        self._likes += 1

    @property
    def created_at(self):
        return self._created_at

    @property
    def ignore(self):
        return self._ignore

    @ignore.setter
    def ignore(self, value: bool):
        self._ignore = value
        Item.update(ignore=value).where(Item.uri == self._uri).execute()

    @property
    def likes(self):
        return self._likes

    @property
    def original_author(self):
        return self._original_author

    @property
    def original_uri(self):
        return self._original_uri

    @property
    def repost_uri(self):
        return self._repost_uri

    @property
    def repost_author(self):
        return self._repost_author

    @property
    def seen(self):
        return self._seen

    @seen.setter
    def seen(self, value: bool):
        self._seen = value
        Item.update(seen=value).where(Item.uri == self._original_uri).execute()


class RepostStack:

    def __init__(self):
        self._dict: dict[str, Repost] = {}
        self._max_size = 0

    def get_telemetry(self):
        most_liked = [
            {
                'uri': node.original_uri,
                'rkey': node.original_uri.split('/')[-1],
                'author': bluesky_user_service.get_user_handle(node.original_author),
                'likes': node.likes,
                'reposted_by_author': bluesky_user_service.get_user_handle(node.repost_author)
            } for node in self.get_most_liked(5)
        ]
        return {
            'size': len(self._dict),
            'max_size': self._max_size,
            'most_liked': most_liked,
        }

    def get_most_liked(self, n) -> list[Repost]:
        posts = [post for post in self._dict.values() if not post.seen and not post.ignore]
        result = [post for post in heapq.nlargest(n, posts, key=lambda x: x.likes)]
        return result

    def increment_likes(self, uri):
        if uri in self._dict:
            self._dict[uri].increment_likes()

    def mark_seen(self, uris):
        for uri in uris:
            if uri in self._dict:
                self._dict[uri].seen = True
                del self._dict[uri]

    def add(self, uri: str):
        if uri in self._dict:
            return
        item = Item.select().where(Item.uri == uri)[0]
        # (self, uri: str, author: str, reposted_as_uri: str, reposted_by_author: str, likes: int, created_at: datetime):
        post = Repost(uri, item.author, item.reposted_as_uri, item.reposted_by_author, item.likes, item.indexed_at)
        self._dict[uri] = post
        self._max_size = max(self._max_size, len(self._dict))


repost_stack = RepostStack()

for post in Item.select().where(Item.seen == False, Item.ignore == False, Item.type == 'repost'):
    repost_stack.add(post.uri)

logging.info("loaded repost stack")

_RECORD_TYPES = {
    models.ids.AppBskyFeedLike: models.AppBskyFeedLike,
    models.ids.AppBskyFeedPost: models.AppBskyFeedPost,
    models.ids.AppBskyFeedRepost: models.AppBskyFeedRepost,
    models.ids.AppBskyGraphFollow: models.AppBskyGraphFollow,
}


class MessageProcessor:

    def __init__(self):
        self._op_missing_cid_count = 0
        self._record_without_raw_data_count = 0
        self._out_of_lexicon_count = 0
        self._incorrect_record_type_count = 0
        self._ignored_record_type = set()
        self._op_actions = defaultdict(int)
        self._collections = defaultdict(int)

    def get_telemetry(self):
        return {
            'op_missing_cid_count': self._op_missing_cid_count,
            'record_without_raw_data_count': self._record_without_raw_data_count,
            'out_of_lexicon_count': self._out_of_lexicon_count,
            'incorrect_record_type_count': self._incorrect_record_type_count,
            'ignored_record_type': list(self._ignored_record_type),
            'op_actions': self._op_actions,
            'collections': self._collections,
        }

    def process(self, message: firehose_models.MessageFrame):
        commit = parse_subscribe_repos_message(message)
        if not isinstance(commit, models.ComAtprotoSyncSubscribeRepos.Commit):
            return
        car = CAR.from_bytes(commit.blocks)
        for op in commit.ops:
            self._op_actions[op.action] += 1
            if op.action == 'update':
                pass
            elif op.action == 'create':
                self._process_create(commit, car, op)
            elif op.action == 'delete':
                pass
            else:
                pass

    def _process_create(self, commit, car, op):
        if not op.cid:
            self._op_missing_cid_count += 1
            return
        uri = AtUri.from_str(f'at://{commit.repo}/{op.path}')
        self._collections[uri.collection] += 1
        record_raw_data = car.blocks.get(op.cid)
        if not record_raw_data:
            self._record_without_raw_data_count += 1
            return
        record = models.get_or_create(record_raw_data, strict=False)
        if record is None:
            self._out_of_lexicon_count += 1
            return
        correct_record_type = _RECORD_TYPES.get(uri.collection)
        if correct_record_type is None:
            self._ignored_record_type.add(uri.collection)
            return
        if not models.is_record_type(record, correct_record_type):
            self._incorrect_record_type_count += 1
            return
        if uri.collection == models.ids.AppBskyFeedLike:
            self._process_create_like(record)
        elif uri.collection == models.ids.AppBskyFeedPost and record.reply:
            self._process_create_reply(record, commit.repo, str(uri), op.cid)
        elif uri.collection == models.ids.AppBskyFeedPost and not record.reply:
            self._process_create_post(record, commit.repo, str(uri), op.cid)
        elif uri.collection == models.ids.AppBskyFeedRepost:
            self._process_create_repost(record, commit.repo, str(uri))
        elif uri.collection == models.ids.AppBskyGraphFollow:
            pass
            # logging.info("this is a follow")

    def _process_create_like(self, record):
        reply_tree.increment_likes(record.subject.uri)
        regular_post_stack.increment_likes(record.subject.uri)
        repost_stack.increment_likes(record.subject.uri)
        Item.update(likes=Item.likes + 1).where(Item.uri == record.subject.uri).execute()

    def _process_create_post(self, record, author, uri, cid):
        if author not in _FOLLOWED_AUTHORS:
            return
        row = {
            'type': 'post',
            'uri': uri,
            'author': author,
            'cid': cid,
            'likes': 0,
        }
        Item.create(**row)
        regular_post_stack.add(uri)

    def _process_create_reply(self, record, author, uri, cid):
        if author not in _FOLLOWED_AUTHORS:
            return
        parent_uri = record.reply.parent.uri
        row = {
            'type': 'reply',
            'uri': uri,
            'author': author,
            'cid': cid,
            'likes': 0,
            'parent_uri': parent_uri
        }
        Item.create(**row)
        parent_count = 0
        while parent_uri and not Item.select().where(Item.uri == parent_uri).exists():
            parent = bluesky_client.get_posts([parent_uri])['posts']
            if parent:
                parent = parent[0]
            else:
                break
            temp = parent.record.reply.parent.uri if parent.record.reply else None
            row = {
                'type': 'reply' if temp else 'post',
                'uri': parent_uri,
                'author': parent.author.did,
                'cid': parent.cid,
                'likes': 0,
                'parent_uri': temp,
                'ignore': parent.author.did in _FOLLOWED_AUTHORS,
            }
            Item.create(**row)
            parent_count += 1
            parent_uri = temp
        reply_tree.add_reply(uri)
        # logging.info(f'Added reply and {parent_count} parents')

    def _process_create_repost(self, record, author, uri):
        if author not in _FOLLOWED_AUTHORS or Item.select().where(Item.uri == record.subject.uri).exists():
            return
        original_uri = record.subject.uri
        likes, original_author = self._get_post_details(original_uri)
        if likes is None:
            return
        row = {
            'type': 'repost',
            'uri': original_uri,
            'author': original_author,
            'cid': record.subject.cid,
            'likes': likes,
            'reposted_as_uri': uri,
            'reposted_by_author': author
        }
        Item.create(**row)

    def _get_post_details(self, uri):
        resp = bluesky_client.get_posts(uris=[uri])
        if not resp.posts:
            return None, None
        post = resp.posts[0]
        return post.like_count, post.author.did


def get_parent_uri(post_uri):
    post = bluesky_client.get_posts([post_uri])['posts'][0]
    # record = post['record']
    # return record['reply']['parent']['uri']
    if post.record.reply:
        return post.record.reply.parent.uri
    return None


message_queue = Queue()
message_processor = MessageProcessor()


def worker():
    while True:
        try:
            message = message_queue.get()
            message_processor.process(message)
        except Exception:
            logging.exception("Problem in worker loop")
        finally:
            message_queue.task_done()


Thread(target=worker, daemon=True).start()


@app.on_event("startup")
async def startup_event():
    asyncio.create_task(broadcast_status_task())


async def broadcast_status_task():
    while True:
        details = {
            'accounts_followed': len(_FOLLOWED_AUTHORS),
            'queue_size': message_queue.qsize(),
            'messages_received': messages_received,
            'uptime': time.time() - start_time,
            'message_processor': message_processor.get_telemetry(),
            'reply_tree': reply_tree.get_telemetry(),
            'post_stack': regular_post_stack.get_telemetry(),
            'repost_stack': repost_stack.get_telemetry(),
        }
        await ws_connection_manager.broadcast(json.dumps(details))
        await asyncio.sleep(2.1)


def on_message_handler(message: firehose_models.MessageFrame) -> None:
    global messages_received
    messages_received += 1
    message_queue.put(message)


firehose_client = FirehoseSubscribeReposClient()
Thread(target=firehose_client.start, args=(on_message_handler,), daemon=True).start()

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
