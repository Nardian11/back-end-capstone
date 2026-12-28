from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import Literal
from database import supabase

router = APIRouter(prefix="/api/outbound", tags=["Outbound (Barang Keluar)"])


class OutboundCreate(BaseModel):
    tipe_barang: Literal["bahan_baku", "produk_jadi"]
    item_id: str
    jumlah_keluar: int = Field(..., gt=0, description="Jumlah keluar harus lebih dari 0")
    kategori_keluar: str = Field(..., examples=["Distribusi Toko", "Penjualan Grosir", "Rusak / Hancur"])
    nama_petugas: str


@router.get("/items")
def get_all_items_for_outbound():
    """Mengambil daftar bahan baku & produk jadi untuk dropdown barang keluar."""
    bahan = supabase.table("bahan_baku").select("id, kode_sku, nama_bahan, stok_bal, foto_url").order("nama_bahan").execute()
    produk = supabase.table("produk_jadi").select("id, kode_sku, nama_produk, stok_bungkus, foto_url").order("nama_produk").execute()
    return {"bahan_baku": bahan.data, "produk_jadi": produk.data}


@router.get("/logs")
def get_log_barang_keluar():
    res = supabase.table("log_barang_keluar").select("*").order("tanggal", desc=True).execute()
    return res.data


@router.post("/")
def catat_barang_keluar(payload: OutboundCreate):
    tabel = payload.tipe_barang
    kolom_stok = "stok_bal" if tabel == "bahan_baku" else "stok_bungkus"
    kolom_nama = "nama_bahan" if tabel == "bahan_baku" else "nama_produk"
    satuan = "bal" if tabel == "bahan_baku" else "bungkus"

    # 1. Cek data & ketersediaan stok
    item_res = supabase.table(tabel).select(f"id, {kolom_nama}, {kolom_stok}").eq("id", payload.item_id).execute()
    if not item_res.data:
        raise HTTPException(status_code=404, detail="Item tidak ditemukan")

    item = item_res.data[0]
    stok_saat_ini = item[kolom_stok] or 0
    if stok_saat_ini < payload.jumlah_keluar:
        raise HTTPException(
            status_code=400,
            detail=f"Stok {item[kolom_nama]} tidak cukup (tersisa {stok_saat_ini} {satuan})",
        )

    # 2. Kurangi stok
    supabase.table(tabel).update({kolom_stok: stok_saat_ini - payload.jumlah_keluar}).eq("id", payload.item_id).execute()

    # 3. Simpan riwayat ke log_barang_keluar
    log_res = (
        supabase.table("log_barang_keluar")
        .insert(
            {
                "tipe_barang": payload.tipe_barang,
                "item_id": payload.item_id,
                "nama_item": item[kolom_nama],
                "jumlah_keluar": payload.jumlah_keluar,
                "kategori_keluar": payload.kategori_keluar,
                "nama_petugas": payload.nama_petugas,
            }
        )
        .execute()
    )

    return {"message": "Barang keluar berhasil dicatat", "data": log_res.data}