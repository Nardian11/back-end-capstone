from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from typing import List
from database import supabase

router = APIRouter(prefix="/api/repackaging", tags=["Repackaging (Konversi)"])

BERAT_PER_BAL_GRAM = 10_000  # 1 Bal = 10 kg = 10.000 gram


class HasilRepackaging(BaseModel):
    produk_id: str
    jumlah_bungkus: int = Field(..., gt=0)


class RepackagingCreate(BaseModel):
    bahan_id: str
    jumlah_bal_dipakai: int = Field(..., gt=0)
    nama_petugas: str
    hasil: List[HasilRepackaging] = Field(..., min_length=1)


@router.get("/produk/{bahan_id}")
def get_produk_by_bahan(bahan_id: str):
    res = (
        supabase.table("produk_jadi")
        .select("*")
        .eq("bahan_id", bahan_id)
        .order("berat_gram")
        .execute()
    )
    return res.data


@router.get("/logs")
def get_log_repackaging():
    res = (
        supabase.table("log_repackaging")
        .select("*, bahan_baku(nama_bahan), produk_jadi(nama_produk)")
        .order("tanggal", desc=True)
        .execute()
    )
    return res.data


@router.post("/")
def catat_repackaging(payload: RepackagingCreate):
    # 1. Cek stok bahan baku
    bahan_res = (
        supabase.table("bahan_baku")
        .select("id, nama_bahan, stok_bal")
        .eq("id", payload.bahan_id)
        .execute()
    )
    if not bahan_res.data:
        raise HTTPException(status_code=404, detail="Bahan baku tidak ditemukan")

    bahan = bahan_res.data[0]
    stok_bal_saat_ini = bahan["stok_bal"] or 0
    if stok_bal_saat_ini < payload.jumlah_bal_dipakai:
        raise HTTPException(
            status_code=400,
            detail=f"Stok {bahan['nama_bahan']} tidak cukup (tersisa {stok_bal_saat_ini} bal)",
        )

    # 2. Ambil data produk & hitung total berat hasil konversi
    kapasitas_gram = payload.jumlah_bal_dipakai * BERAT_PER_BAL_GRAM
    total_berat_gram = 0
    produk_map = {}

    for item in payload.hasil:
        p_res = (
            supabase.table("produk_jadi")
            .select("id, nama_produk, berat_gram, stok_bungkus")
            .eq("id", item.produk_id)
            .execute()
        )
        if not p_res.data:
            raise HTTPException(status_code=404, detail="Produk jadi tidak ditemukan")
        produk = p_res.data[0]
        berat = produk["berat_gram"] or 0
        if berat <= 0:
            raise HTTPException(
                status_code=400,
                detail=f"Berat gram untuk {produk['nama_produk']} belum diatur",
            )
        total_berat_gram += item.jumlah_bungkus * berat
        produk_map[item.produk_id] = produk

    if total_berat_gram != kapasitas_gram:
        selisih = kapasitas_gram - total_berat_gram
        if selisih > 0:
            raise HTTPException(
                status_code=400,
                detail=(
                    f"Masih ada sisa {selisih / 1000:.2f} kg ({selisih} g). "
                    f"Seluruh isi {payload.jumlah_bal_dipakai} bal ({kapasitas_gram / 1000:.0f} kg) wajib habis dikonversi."
                ),
            )
        raise HTTPException(
            status_code=400,
            detail=(
                f"Total berat hasil ({total_berat_gram / 1000:.2f} kg) melebihi "
                f"kapasitas {payload.jumlah_bal_dipakai} bal ({kapasitas_gram / 1000:.0f} kg)."
            ),
        )

    # 3. Kurangi stok bahan baku
    supabase.table("bahan_baku").update(
        {"stok_bal": stok_bal_saat_ini - payload.jumlah_bal_dipakai}
    ).eq("id", payload.bahan_id).execute()

    # 4. Tambah stok produk jadi & catat log
    logs_inserted = []
    for idx, item in enumerate(payload.hasil):
        produk = produk_map[item.produk_id]
        stok_baru = (produk["stok_bungkus"] or 0) + item.jumlah_bungkus
        supabase.table("produk_jadi").update({"stok_bungkus": stok_baru}).eq(
            "id", item.produk_id
        ).execute()

        log_res = (
            supabase.table("log_repackaging")
            .insert(
                {
                    "bahan_id": payload.bahan_id,
                    "jumlah_bal_dipakai": payload.jumlah_bal_dipakai if idx == 0 else 0,
                    "produk_id": item.produk_id,
                    "jumlah_bungkus_dihasilkan": item.jumlah_bungkus,
                    "nama_petugas": payload.nama_petugas,
                }
            )
            .execute()
        )
        if log_res.data:
            logs_inserted.append(log_res.data[0])

    return {
        "message": "Konversi repackaging berhasil disimpan",
        "total_berat_gram": total_berat_gram,
        "sisa_gram": 0,
        "data": logs_inserted,
    }