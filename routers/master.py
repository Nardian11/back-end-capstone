from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Optional
from database import supabase

router = APIRouter(prefix="/api/master", tags=["Master SKU & Dashboard"])


class BahanCreate(BaseModel):
    kode_sku: str
    nama_bahan: str
    stok_bal: int = Field(0, ge=0)
    foto_url: Optional[str] = None


class ProdukCreate(BaseModel):
    kode_sku: str
    nama_produk: str
    kategori: Optional[str] = "Selain itu"
    berat_gram: Optional[int] = None
    stok_bungkus: int = Field(0, ge=0)
    foto_url: Optional[str] = None
    bahan_id: Optional[str] = None


@router.get("/dashboard")
def get_dashboard_summary():
    bahan = supabase.table("bahan_baku").select("id, kode_sku, nama_bahan, stok_bal").execute().data
    produk = supabase.table("produk_jadi").select("id, kode_sku, nama_produk, stok_bungkus").execute().data

    total_bal = sum(b["stok_bal"] or 0 for b in bahan)
    total_bungkus = sum(p["stok_bungkus"] or 0 for p in produk)
    bahan_menipis = [b for b in bahan if (b["stok_bal"] or 0) <= 2]
    produk_menipis = [p for p in produk if (p["stok_bungkus"] or 0) <= 5]

    return {
        "total_sku_bahan": len(bahan),
        "total_stok_bal": total_bal,
        "total_sku_produk": len(produk),
        "total_stok_bungkus": total_bungkus,
        "bahan_menipis": bahan_menipis,
        "produk_menipis": produk_menipis,
    }


@router.get("/bahan")
def list_bahan():
    return supabase.table("bahan_baku").select("*").order("nama_bahan").execute().data


@router.post("/bahan")
def create_bahan(payload: BahanCreate):
    try:
        res = supabase.table("bahan_baku").insert(payload.model_dump()).execute()
        return {"message": "Bahan baku ditambahkan", "data": res.data}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/bahan/{bahan_id}")
def delete_bahan(bahan_id: str):
    supabase.table("bahan_baku").delete().eq("id", bahan_id).execute()
    return {"message": "Bahan baku dihapus"}


@router.get("/produk")
def list_produk():
    return (
        supabase.table("produk_jadi")
        .select("*, bahan_baku(kode_sku, nama_bahan)")
        .order("nama_produk")
        .execute()
        .data
    )


@router.post("/produk")
def create_produk(payload: ProdukCreate):
    try:
        res = supabase.table("produk_jadi").insert(payload.model_dump()).execute()
        return {"message": "Produk jadi ditambahkan", "data": res.data}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.delete("/produk/{produk_id}")
def delete_produk(produk_id: str):
    supabase.table("produk_jadi").delete().eq("id", produk_id).execute()
    return {"message": "Produk jadi dihapus"}