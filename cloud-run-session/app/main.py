import os
import json
import uuid
import logging
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, HTTPException, Header, Depends, status
from pydantic import BaseModel, Field
import redis.asyncio as redis

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))
RIBBON_SBC_API_URL = os.getenv("RIBBON_SBC_API_URL", "https://sbc.adt.internal/api/v1/dialogflow/stream")
RIBBON_API_KEY = os.getenv("RIBBON_API_KEY", "secret-sbc-key")
SF_USERINFO_URL = os.getenv("SF_USERINFO_URL", "https://adt.my.salesforce.com/services/oauth2/userinfo")

redis_client: redis.Redis = None

@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client
    redis_client = redis.Redis(
        host=REDIS_HOST, 
        port=REDIS_PORT, 
        decode_responses=True,
        max_connections=20
    )
    yield
    await redis_client.close()

app = FastAPI(title="ADT Agent Assist Session Manager", lifespan=lifespan)

class CTISessionInitRequest(BaseModel):
    ucid: str = Field(..., example="UCID-20260801-00921")
    agent_id: str = Field(..., example="SF_AGENT_4421")
    ani: str = Field(..., example="+18005550199")
    dnis: str = Field(..., example="+18005559999")
    agent_assist_flag: int = Field(1, example=1)

async def verify_salesforce_token(authorization: str = Header(...)) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Invalid authorization header format"
        )
    
    token = authorization.split(" ")[1]
    async with httpx.AsyncClient(timeout=5.0) as client:
        response = await client.get(
            SF_USERINFO_URL,
            headers={"Authorization": f"Bearer {token}"}
        )
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Salesforce OAuth token validation failed"
            )
        return response.json()

async def trigger_ribbon_sbc(payload: CTISessionInitRequest, conversation_id: str):
    sbc_payload = {
        "ucid": payload.ucid,
        "conversation_id": conversation_id,
        "ani": payload.ani,
        "dnis": payload.dnis,
        "agent_id": payload.agent_id,
        "conversation_profile": "projects/adt-prod/locations/us-central1/conversationProfiles/adt-default-profile"
    }
    async with httpx.AsyncClient(timeout=3.0) as client:
        try:
            resp = await client.post(
                RIBBON_SBC_API_URL,
                json=sbc_payload,
                headers={"X-API-KEY": RIBBON_API_KEY}
            )
            resp.raise_for_status()
        except Exception as e:
            logging.error(f"Failed to signal Ribbon SBC: {str(e)}")
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to initialize media stream on Ribbon SBC"
            )

@app.post("/api/v1/session/initialize", status_code=status.HTTP_200_OK)
async def initialize_session(
    request: CTISessionInitRequest,
    user_info: dict = Depends(verify_salesforce_token)
):
    if request.agent_assist_flag != 1:
        return {"status": "DISABLED", "message": "Agent Assist flag is set to 0"}

    ucid_key = f"ucid_map:{request.ucid}"
    existing_conv = await redis_client.get(ucid_key)

    if existing_conv:
        conversation_id = existing_conv
    else:
        conversation_id = f"projects/adt-prod/locations/us-central1/conversations/conv-{request.ucid}"
        await trigger_ribbon_sbc(request, conversation_id)
        await redis_client.set(ucid_key, conversation_id, ex=28800)

    ticket = str(uuid.uuid4())
    ticket_data = {
        "conversation_id": conversation_id,
        "agent_id": request.agent_id,
        "ucid": request.ucid,
        "sf_user_id": user_info.get("user_id")
    }
    
    await redis_client.set(f"ticket:{ticket}", json.dumps(ticket_data), ex=30)

    return {
        "status": "SUCCESS",
        "conversation_id": conversation_id,
        "ticket": ticket,
        "expires_in_seconds": 30
    }
