import os

from dotenv import load_dotenv

load_dotenv('local.env')


FEED_URI = os.environ.get('FEED_URI')
if not FEED_URI:
    raise RuntimeError('Publish your feed first (run publish_feed.py) to obtain Feed URI. '
                       'Set this URI to "FEED_URI" environment variable.')

HOSTNAME = os.environ['FEED_HOSTNAME']
SERVICE_DID = f'did:web:{HOSTNAME}'

def _get_bool_env_var(value: str) -> bool:
    if value is None:
        return False

    normalized_value = value.strip().lower()
    if normalized_value in {'1', 'true', 't', 'yes', 'y'}:
        return True

    return False


IGNORE_ARCHIVED_POSTS = _get_bool_env_var(os.environ.get('IGNORE_ARCHIVED_POSTS'))
IGNORE_REPLY_POSTS = _get_bool_env_var(os.environ.get('IGNORE_REPLY_POSTS'))

AUTHORIZE_SKELETON_FEED_USER = _get_bool_env_var(os.environ.get('SECURE_SKELETON_FEED'))
AUTHORIZED_SKELETON_FEED_USERS = set(os.environ.get('ALLOWED_SKELETON_FEED_USERS', '').split(','))
