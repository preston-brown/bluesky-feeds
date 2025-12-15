import logging
import uuid

import config

from flask import Flask, jsonify, request
import requests

from auth import validate_auth, AuthorizationError
from algos import algos

logging.basicConfig(level=logging.INFO)

app = Flask(__name__)


@app.route('/')
def index():
    return 'ATProto Feed Generator powered by The AT Protocol SDK for Python (https://github.com/MarshalX/atproto).'


@app.route('/.well-known/did.json', methods=['GET'])
def did_json():
    if not config.SERVICE_DID.endswith(config.HOSTNAME):
        return '', 404

    return jsonify({
        '@context': ['https://www.w3.org/ns/did/v1'],
        'id': config.SERVICE_DID,
        'service': [
            {
                'id': '#bsky_fg',
                'type': 'BskyFeedGenerator',
                'serviceEndpoint': f'https://{config.HOSTNAME}'
            }
        ]
    })


@app.route('/xrpc/app.bsky.feed.describeFeedGenerator', methods=['GET'])
def describe_feed_generator():
    feeds = [{'uri': uri} for uri in algos.keys()]
    response = {
        'encoding': 'application/json',
        'body': {
            'did': config.SERVICE_DID,
            'feeds': feeds
        }
    }
    return jsonify(response)


@app.route('/xrpc/app.bsky.feed.getFeedSkeleton', methods=['GET'])
def get_feed_skeleton_v2():
    if config.FEED_URI != request.args.get('feed', default=None, type=str):
        return 'Unsupported algorithm', 400
    if config.AUTHORIZE_SKELETON_FEED_USER:
        try:
            requester_did = validate_auth(request)
            if requester_did not in config.AUTHORIZED_SKELETON_FEED_USERS:
                return 'Unauthorized', 401
        except AuthorizationError:
            return 'Unauthorized', 401
    params = {
        'limit': request.args.get('limit', default=30, type=int),
        'cursor': request.args.get('cursor', '')
        }
    response = requests.get('http://localhost:8001/posts', params=params).json()
    cursor = response['cursor']
    feed = []
    for item in response['posts']:
        post = {'post': item['uri']}
        if item.get('repost_uri') is not None:
            post['reason'] = {
                "$type": "app.bsky.feed.defs#skeletonReasonRepost",
                'repost': item['repost_uri']
            }
        feed.append(post)
    return jsonify({"cursor": cursor, "feed": feed})


# @app.route('/xrpc/app.bsky.feed.getFeedSkeleton', methods=['GET'])
def get_feed_skeleton_v1():
    feed = request.args.get('feed', default=None, type=str)
    algo = algos.get(feed)
    if not algo:
        return 'Unsupported algorithm', 400

    # Example of how to check auth if giving user-specific results:
    # from auth import AuthorizationError, validate_auth
    if config.AUTHORIZE_SKELETON_FEED_USER:
        try:
            requester_did = validate_auth(request)
            if requester_did not in config.AUTHORIZED_SKELETON_FEED_USERS:
                return 'Unauthorized', 401
        except AuthorizationError:
            return 'Unauthorized', 401

    try:
        cursor = request.args.get('cursor', default=None, type=str)
        logging.info(f'Cursor: {cursor}')
        limit = request.args.get('limit', default=30, type=int)
        body = algo(cursor, limit)
    except ValueError:
        return 'Malformed cursor', 400

    return jsonify(body)


if __name__ == '__main__':
    app.run(host="0.0.0.0", port=8000, debug=True)
