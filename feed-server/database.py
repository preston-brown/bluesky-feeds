from datetime import datetime, timezone
import os

import peewee

host = os.environ['DATABASE_HOST']
port = int(os.environ['DATABASE_PORT'])
database_name = os.environ['DATABASE_NAME']
username = os.environ['DATABASE_USER']
password = os.environ['DATABASE_PASSWORD']

db = peewee.PostgresqlDatabase(database_name, host=host, port=port, user=username, password=password)


class BaseModel(peewee.Model):
    class Meta:
        database = db


class Post(BaseModel):
    uri = peewee.CharField(index=True)
    cid = peewee.CharField()
    reply_parent = peewee.CharField(null=True, default=None)
    reply_root = peewee.CharField(null=True, default=None)
    indexed_at = peewee.DateTimeField(default=datetime.now(timezone.utc))
    seen = peewee.BooleanField()
    seen_at = peewee.DateTimeField()
    likes = peewee.IntegerField(default=0)
    reposts = peewee.IntegerField(default=0)
    author = peewee.CharField()
    type = peewee.CharField()
    reposted_uri = peewee.CharField()

class SubscriptionState(BaseModel):
    service = peewee.CharField(unique=True)
    cursor = peewee.BigIntegerField()


if db.is_closed():
    db.connect()
