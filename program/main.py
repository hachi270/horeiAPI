from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
import requests
import datetime
from concurrent.futures import ThreadPoolExecutor
import asyncio
from program.law_service import router as laws_router
from program.law_data import router as law_data_router
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="Law Lookup API",
    description="公布日を指定して該当する法律名を取得するAPI",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ルーター登録
app.include_router(laws_router)
app.include_router(law_data_router)