from collections import defaultdict
from datetime import datetime, timezone
import logging
import random
from typing import Optional

import config
from database import Post

uri = config.FEED_URI
CURSOR_EOF = 'eof'


def handler(cursor: Optional[str], limit: int) -> dict:

    if cursor == CURSOR_EOF:
        return {
            'cursor': CURSOR_EOF,
            'feed': []
        }

    posts = _get_posts(limit)

    feed = []
    seen_at = datetime.now(timezone.utc)
    for post in posts:
        if post.type == 'repost':
            feed_item = {
                'post': post.uri,
                'reason': {
                    "$type": "app.bsky.feed.defs#skeletonReasonRepost",
                    "repost": post.repost_uri
                }
            }
        else:
            feed_item = {'post': post.uri}
        feed.append(feed_item)
        post.seen, post.seen_at = True, seen_at
        post.save()

    cursor = CURSOR_EOF
    last_post = posts[-1] if posts else None
    if last_post:
        cursor = f'{int(last_post.indexed_at.timestamp() * 1000)}::{last_post.cid}'

    return {
        'cursor': cursor,
        'feed': feed
    }


def _get_posts(limit: int) -> list[Post]:
    most_liked = list(Post.select().where(Post.seen == False).order_by(Post.likes.desc(), Post.indexed_at.desc()).limit(limit))
    #most_recent = list(Post.select().where((Post.seen == False) & (Post.reply_parent.is_null(True))).order_by(Post.indexed_at.desc()).limit(limit))
    most_recent = list(Post.select().where((Post.seen == False) & (Post.type == 'post')).order_by(Post.indexed_at.desc()).limit(limit))

    result, already_included = [], set()

    pairs = [(most_liked, limit // 2, 'a'), (most_recent, limit, 'b'), (most_liked, limit, 'c')]
    totals = defaultdict(int)
    for posts, _limit, category in pairs:
        for post in posts:
            if len(result) >= _limit:
                break
            if post.id not in already_included:
                result.append(post)
                already_included.add(post.id)
                totals[category] += 1
    for k in sorted(totals):
        logging.info(f'{k}: {totals[k]}')
    random.shuffle(result)
    return result
