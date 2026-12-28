import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routers import auth, master, inbound, repackaging, outbound

app = FastAPI(title="API WMS Toko Kemplang Dua Gading Mas")

allowed_origins = ["http://localhost:3000"]
if os.getenv("FRONTEND_URL"):
    allowed_origins.append(os.getenv("FRONTEND_URL").rstrip("/"))

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
# -----------------------------------------------------

# Daftarkan semua router (tetap pakai baris yang sudah ada di file kamu)
app.include_router(auth.router)
app.include_router(master.router)
app.include_router(inbound.router)
app.include_router(repackaging.router)
app.include_router(outbound.router)

@app.get("/")
def root():
    return {"message": "API WMS Toko Kemplang Dua Gading Mas berjalan"}