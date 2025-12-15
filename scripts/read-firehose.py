import logging
import pprint


from atproto import AtUri, CAR, firehose_models, FirehoseSubscribeReposClient, models, parse_subscribe_repos_message

logging.basicConfig(level=logging.INFO)


def on_message_handler(message: firehose_models.MessageFrame) -> None:
    #logging.info(type(message))
    commit = parse_subscribe_repos_message(message)
    #logging.info(commit)
    car = CAR.from_bytes(commit.blocks)
    for op in commit.ops:
        #logging.info(op.action)
        #logging.info(op.path)
        #logging.info(op.cid)
        record_raw_data = car.blocks.get(op.cid)
        record = models.get_or_create(record_raw_data, strict=False)
        if models.is_record_type(record, models.AppBskyFeedLike):
            logging.info(record)
            input()
            print()

client = FirehoseSubscribeReposClient()


client.start(on_message_handler)
