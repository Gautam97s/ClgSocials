# app/main.py
from fastapi import FastAPI
from app.routers import auth, clubs

app = FastAPI(title="College Socials API")

app.include_router(auth.router)
app.include_router(clubs.router)

@app.get("/")
def root():
    return {"message": "Welcome to College Socials Backend 🚀"}
