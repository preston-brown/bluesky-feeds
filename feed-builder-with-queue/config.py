import os
import logging

from dotenv import load_dotenv

load_dotenv('local.env')

SERVICE_DID = os.environ.get('SERVICE_DID')
#HOSTNAME = os.environ['FEED_HOSTNAME']
#FLASK_RUN_FROM_CLI = os.environ.get('FLASK_RUN_FROM_CLI')

#if FLASK_RUN_FROM_CLI:
#    logging.setLevel(logging.DEBUG)

#if not HOSTNAME:
#    raise RuntimeError('You should set "HOSTNAME" environment variable first.')

#if not SERVICE_DID:
#    SERVICE_DID = f'did:web:{HOSTNAME}'


#FEED_URI = os.environ.get('FEED_URI')
#if not FEED_URI:
#    raise RuntimeError('Publish your feed first (run publish_feed.py) to obtain Feed URI. '
#                       'Set this URI to "FEED_URI" environment variable.')


def _get_bool_env_var(value: str) -> bool:
    if value is None:
        return False

    normalized_value = value.strip().lower()
    if normalized_value in {'1', 'true', 't', 'yes', 'y'}:
        return True

    return False


IGNORE_ARCHIVED_POSTS = _get_bool_env_var(os.environ.get('IGNORE_ARCHIVED_POSTS'))
IGNORE_REPLY_POSTS = _get_bool_env_var(os.environ.get('IGNORE_REPLY_POSTS'))

BLUESKY_USERNAME = os.environ['BLUESKY_USERNAME']
BLUESKY_PASSWORD = os.environ['BLUESKY_PASSWORD']
BLUESKY_ACCOUNT_TO_FOLLOW = os.environ['BLUESKY_ACCOUNT_TO_FOLLOW']
