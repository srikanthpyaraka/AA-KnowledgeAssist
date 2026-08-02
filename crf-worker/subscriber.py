import os
import json
import logging
from google.cloud import pubsub_v1
import redis

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
GCP_SUBSCRIPTION_ID = os.getenv("GCP_SUBSCRIPTION_ID", "projects/adt-prod/subscriptions/agent-assist-sub")

r = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
subscriber = pubsub_v1.SubscriberClient()

def callback(message: pubsub_v1.subscriber.message.Message) -> None:
    try:
        payload = json.loads(message.data.decode("utf-8"))
        conversation_id = payload.get("conversation")
        
        if conversation_id:
            ui_event = {
                "event_type": "PROACTIVE_SUGGESTION",
                "conversation_id": conversation_id,
                "timestamp": payload.get("createTime"),
                "payload": payload.get("suggestionResults", [])
            }
            
            channel_name = f"pubsub:{conversation_id}"
            r.publish(channel_name, json.dumps(ui_event))
            
        message.ack()
    except Exception as e:
        logging.error(f"CRF Worker Error processing payload: {str(e)}")
        message.nack()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    logging.info(f"Starting CRF Worker listening on {GCP_SUBSCRIPTION_ID}")
    future = subscriber.subscribe(GCP_SUBSCRIPTION_ID, callback=callback)
    try:
        future.result()
    except KeyboardInterrupt:
        future.cancel()
