from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from database import supabase

router = APIRouter(prefix="/api/inbound", tags=["Inbound (Barang Masuk)"])


class InboundCreate(BaseModel):
    bahan_id: str
    jumlah_bal: int = Field(..., gt=0, description="Jumlah bal harus lebih dari 0")
    keterangan: Optional[str] = ""
    nama_petugas: str


@router.get("/bahan")
def get_bahan_baku():
    res = supabase.table("bahan_baku").select("*").order("nama_bahan").execute()
    return res.data


@router.get("/logs")
def get_log_barang_masuk():
    res = (
        supabase.table("log_barang_masuk")
        .select("*, bahan_baku(kode_sku, nama_bahan)")
        .order("tanggal", desc=True)
        .execute()
    )
    return res.data


@router.post("/")
def catat_barang_masuk(payload: InboundCreate):
    # 1. Cek apakah bahan baku ada
    bahan_res = (
        supabase.table("bahan_baku")
        .select("id, stok_bal")
        .eq("id", payload.bahan_id)
        .execute()
    )
    if not bahan_res.data:
        raise HTTPException(status_code=404, detail="Bahan baku tidak ditemukan")

    stok_baru = (bahan_res.data[0]["stok_bal"] or 0) + payload.jumlah_bal

    # 2. Update stok bahan_baku
    supabase.table("bahan_baku").update({"stok_bal": stok_baru}).eq(
        "id", payload.bahan_id
    ).execute()

    # 3. Simpan riwayat ke log_barang_masuk
    log_res = (
        supabase.table("log_barang_masuk")
        .insert(
            {
                "bahan_id": payload.bahan_id,
                "jumlah_bal": payload.jumlah_bal,
                "keterangan": payload.keterangan,
                "nama_petugas": payload.nama_petugas,
            }
        )
        .execute()
    )

    return {"message": "Barang masuk berhasil dicatat", "data": log_res.data}