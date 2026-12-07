import re, secrets, string
import sqlite3
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl, Field
from app import db

router=APIRouter()
class CreateURL(BaseModel):
    url: HttpUrl
    custom_code: str|None=Field(default=None,min_length=4,max_length=32)

@router.post("/api/v1/shorten",status_code=201)
def shorten(body:CreateURL, request:Request):
    code=body.custom_code
    if code is not None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{4,32}",code):
            raise HTTPException(422,"Invalid short code")
        try:
            db.create(code,str(body.url))
        except sqlite3.IntegrityError:
            raise HTTPException(409,"Short code already exists")
    else:
        for _ in range(5):
            code = ''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(7))
            try:
                db.create(code,str(body.url))
                break
            except sqlite3.IntegrityError:
                continue
        else:
            raise HTTPException(503,"Could not allocate a unique short code")
    return {"short_code":code,"short_url":str(request.base_url).rstrip("/")+"/"+code,"original_url":str(body.url)}

@router.get("/{code}")
def redirect(code:str,request:Request):
    row=db.lookup(code)
    if not row: raise HTTPException(404,"Short URL not found or inactive")
    db.click(code,request.headers.get("user-agent"),request.headers.get("referer"))
    return RedirectResponse(row["url"],status_code=307)

@router.get("/api/v1/analytics/{code}")
def analytics(code:str):
    result=db.stats(code)
    if not result: raise HTTPException(404,"Short code not found")
    return result

@router.delete("/api/v1/shorten/{code}",status_code=204)
def delete(code:str):
    if not db.deactivate(code): raise HTTPException(404,"Short code not found")
    return None
