import os
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, status, Query, HTTPException, Header
import redis.asyncio as redis
from google.cloud import dialogflow_v2beta1 as dialogflow

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
GCP_PROJECT_ID = os.getenv("GCP_PROJECT_ID", "adt-prod")

redis_client: redis.Redis = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    redis_client = redis.Redis(
        host=REDIS_HOST, 
        port=REDIS_PORT, 
        decode_responses=True,
        max_connections=100
    )
    yield
    await redis_client.close()

app = FastAPI(title="ADT Agent Assist UI Connector", lifespan=lifespan)

@app.websocket("/ws/agent-stream")
async def websocket_agent_stream(websocket: WebSocket, ticket: str = Query(...)):
    if not ticket:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    ticket_raw = await redis_client.getdel(f"ticket:{ticket}")

    if not ticket_raw:
        logging.warning(f"Rejected invalid or expired ticket: {ticket}")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    ticket_data = json.loads(ticket_raw)
    conversation_id = ticket_data["conversation_id"]

    await websocket.accept()

    pubsub = redis_client.pubsub()
    channel_name = f"pubsub:{conversation_id}"
    await pubsub.subscribe(channel_name)

    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=0.5)
            if message and message["type"] == "message":
                payload = json.loads(message["data"])
                await websocket.send_json(payload)
    except WebSocketDisconnect:
        await pubsub.unsubscribe(channel_name)
    except Exception as e:
        logging.error(f"WebSocket Error on conversation {conversation_id}: {str(e)}")
        await pubsub.unsubscribe(channel_name)
        await websocket.close(code=status.WS_1011_INTERNAL_ERROR)

@app.post("/api/v1/gka/search")
async def gka_search(
    conversation_id: str, 
    query: str, 
    authorization: str = Header(...)
):
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing authorization header")

    try:
        client = dialogflow.ParticipantsClient()
        request = dialogflow.SearchKnowledgeRequest(
            parent=conversation_id,
            query=dialogflow.TextInput(text=query),
        )
        response = client.search_knowledge(request=request)
        
        results = []
        for answer in response.answers:
            results.append({
                "answer_text": answer.answer_text,
                "confidence": answer.match_confidence,
                "sources": [snippet.uri for snippet in answer.snippets]
            })
        return {"status": "SUCCESS", "results": results}
    except Exception as e:
        logging.error(f"GKA Search Error: {str(e)}")
        raise HTTPException(status_code=500, detail="Error executing Agent Assist search")
