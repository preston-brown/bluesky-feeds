from collections import defaultdict
from datetime import datetime, timedelta, timezone
import logging
import os
import pprint
import time

import config
from database import db, Post

from atproto import Client
from atproto import AtUri, CAR, firehose_models, FirehoseSubscribeReposClient, models, parse_subscribe_repos_message
from atproto.exceptions import FirehoseError

logging.basicConfig(level=logging.INFO)
logging.getLogger("httpx").setLevel(logging.WARNING)

_INTERESTED_RECORDS = {
    models.AppBskyFeedLike: models.ids.AppBskyFeedLike,
    models.AppBskyFeedPost: models.ids.AppBskyFeedPost,
    models.AppBskyFeedRepost: models.ids.AppBskyFeedRepost,
}


_INTERESTED_AUTHORS = set()

client = Client()
client.login(config.BLUESKY_USERNAME, config.BLUESKY_PASSWORD)
cursor = None

while True:
    data = client.get_follows(
        actor=config.BLUESKY_ACCOUNT_TO_FOLLOW,
        limit=100,
        cursor=cursor
    )

    _INTERESTED_AUTHORS.update([item.did for item in data.follows])
    cursor = data.cursor
    if not cursor:
        break
    time.sleep(0.1)

#with open('follows.txt', encoding='utf-8') as f:
#    for line in f.readlines():
#        _INTERESTED_AUTHORS.add(line.strip())


_INTERESTED_POSTS = set()

for post in Post.select().where(Post.seen == False):
    _INTERESTED_POSTS.add(post.uri)


class DetailsLogger:

    def __init__(self, log_frequency):
        self._log_frequency = log_frequency
        self._totals = defaultdict(int)
        self._count = 0

    def add(self, key, value=1):
        self._totals[key] += value
        self._count += 1
        if self._count % self._log_frequency == 0:
            self.log()

    def log(self):
        authors_followed = self._totals['authors_followed']
        messages_scanned = self._totals['messages_scanned']
        posts_saved = self._totals['posts_saved']
        likes_added = self._totals['likes_added']
        posts_deleted = self._totals['posts_deleted']
        logging.info(f'Authors followed: {authors_followed:,} | Messages scanned: {messages_scanned:,} | Posts saved: {posts_saved:,} | Likes added: {likes_added:,} | Posts deleted: {posts_deleted:,}')

    def set(self, key, value):
        self._totals[key] = value
        self.log()


details_logger = DetailsLogger(10000)
details_logger.set('authors_followed', len(_INTERESTED_AUTHORS))


def _get_ops_by_type(commit: models.ComAtprotoSyncSubscribeRepos.Commit) -> defaultdict:
    operation_by_type = defaultdict(lambda: {'created': [], 'deleted': []})

    car = CAR.from_bytes(commit.blocks)
    for op in commit.ops:
        if op.action == 'update':
            # we are not interested in updates
            continue

        uri = AtUri.from_str(f'at://{commit.repo}/{op.path}')

        if op.action == 'create':
            if not op.cid:
                continue

            create_info = {'uri': str(uri), 'cid': str(op.cid), 'author': commit.repo}

            record_raw_data = car.blocks.get(op.cid)
            if not record_raw_data:
                continue

            record = models.get_or_create(record_raw_data, strict=False)
            if record is None:  # unknown record (out of bsky lexicon)
                continue

            for record_type, record_nsid in _INTERESTED_RECORDS.items():
                if uri.collection == record_nsid and models.is_record_type(record, record_type):
                    operation_by_type[record_nsid]['created'].append({'record': record, **create_info})
                    break

        if op.action == 'delete':
            operation_by_type[uri.collection]['deleted'].append({'uri': str(uri)})

    return operation_by_type


def operations_callback(ops: defaultdict) -> None:
    _process_posts_created(ops)
    _process_reposts(ops)
    _process_posts_liked(ops)
    _process_posts_deleted(ops)
    # TODO we need to delete reposts 

def _process_posts_created(ops: defaultdict) -> None:
    rows_to_insert = []
    for post in ops[models.ids.AppBskyFeedPost]['created']:
        details_logger.add('messages_scanned')
        author = post['author']
        record = post['record']

        if should_ignore_post(post):
            continue

        if author in _INTERESTED_AUTHORS:
            details_logger.add('posts_saved')
            type, reply_root, reply_parent = 'post', None, None
            if record.reply:
                type = 'reply'
                reply_root = record.reply.root.uri
                reply_parent = record.reply.parent.uri

            row = {
                'uri': post['uri'],
                'cid': post['cid'],
                'reply_parent': reply_parent,
                'reply_root': reply_root,
                'author': author,
                'type': type
            }
            rows_to_insert.append(row)
            _INTERESTED_POSTS.add(post['uri'])

    if rows_to_insert:
        with db.atomic():
            for row in rows_to_insert:
                Post.create(**row)


def _process_reposts(ops: defaultdict) -> None:
    rows_to_insert = []
    for post in ops[models.ids.AppBskyFeedRepost]['created']:
        details_logger.add('messages_scanned')
        author = post['author']
        record = post['record']

        if should_ignore_post(post):
            continue

        if author in _INTERESTED_AUTHORS:
            details_logger.add('posts_saved')
            type = 'repost'
            row = {
                'uri': post['uri'],
                'cid': post['cid'],
                'author': author,
                'type': type,
                'reposted_uri': record['subject']['uri']
            }
            rows_to_insert.append(row)
            _INTERESTED_POSTS.add(post['uri'])

    if rows_to_insert:
        with db.atomic():
            for row in rows_to_insert:
                Post.create(**row)


def _process_posts_liked(ops: defaultdict) -> None:
    for post in ops[models.ids.AppBskyFeedLike]['created']:
        details_logger.add('messages_scanned')
        post_uri = post['record']['subject']['uri']
        if post_uri in _INTERESTED_POSTS:
            details_logger.add('likes_added')
            Post.update(likes=Post.likes + 1).where(Post.uri == post_uri).execute()


def _process_posts_deleted(ops: defaultdict) -> None:
    posts_to_delete = ops[models.ids.AppBskyFeedPost]['deleted']
    uris_to_delete = [post['uri'] for post in posts_to_delete if post['uri'] in _INTERESTED_POSTS]
    if uris_to_delete:
        Post.delete().where(Post.uri.in_(uris_to_delete))
        details_logger.add('posts_deleted', len(uris_to_delete))


def is_archive_post(record: 'models.AppBskyFeedPost.Record') -> bool:
    # Sometimes users will import old posts from Twitter/X which con flood a feed with
    # old posts. Unfortunately, the only way to test for this is to look an old
    # created_at date. However, there are other reasons why a post might have an old
    # date, such as firehose or firehose consumer outages. It is up to you, the feed
    # creator to weigh the pros and cons, amd and optionally include this function in
    # your filter conditions, and adjust the threshold to your liking.
    #
    # See https://github.com/MarshalX/bluesky-feed-generator/pull/21

    archived_threshold = timedelta(days=1)
    created_at = datetime.fromisoformat(record.created_at)
    now = datetime.now(timezone.utc)

    return now - created_at > archived_threshold


def should_ignore_post(created_post: dict) -> bool:
    record = created_post['record']

    if is_archive_post(record):
        return True

    return False


def on_message_handler(message: firehose_models.MessageFrame) -> None:
    commit = parse_subscribe_repos_message(message)
    if not isinstance(commit, models.ComAtprotoSyncSubscribeRepos.Commit):
        return
    ops = _get_ops_by_type(commit)
    operations_callback(ops)


client = FirehoseSubscribeReposClient()

client.start(on_message_handler)
