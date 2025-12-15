from datetime import datetime, timezone
import os

import peewee

host = os.environ['DATABASE_HOST']
port = int(os.environ['DATABASE_PORT'])
database_name = os.environ['DATABASE_NAME']
username = os.environ['DATABASE_USER']
password = os.environ['DATABASE_PASSWORD']

db = peewee.PostgresqlDatabase(database_name, host=host, port=port, user=username, password=password)


def utcnow():
    return datetime.now(timezone.utc)


class BaseModel(peewee.Model):
    class Meta:
        database = db


class Post(BaseModel):
    uri = peewee.CharField(index=True)
    cid = peewee.CharField()
    reply_parent = peewee.CharField(null=True, default=None)
    reply_root = peewee.CharField(null=True, default=None)
    indexed_at = peewee.DateTimeField(default=utcnow)
    seen = peewee.BooleanField(default=False)
    likes = peewee.IntegerField(default=0)
    reposts = peewee.IntegerField(default=0)
    author = peewee.CharField()
    type = peewee.CharField()
    repost_uri = peewee.CharField()


class Item(BaseModel):
    type = peewee.CharField()
    uri = peewee.CharField(index=True)
    author = peewee.CharField()
    cid = peewee.CharField()
    indexed_at = peewee.DateTimeField(default=utcnow)
    seen = peewee.BooleanField(default=False)
    ignore = peewee.BooleanField(default=False)
    likes = peewee.IntegerField(default=0)
    parent_uri = peewee.CharField(null=True, default=None)
    reposted_as_uri = peewee.CharField()
    reposted_by_author = peewee.CharField()

class SubscriptionState(BaseModel):
    service = peewee.CharField(unique=True)
    cursor = peewee.BigIntegerField()


if db.is_closed():
    db.connect()
