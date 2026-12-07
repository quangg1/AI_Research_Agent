"""Property-based tests cho merge_unique_evidence.

Khac voi test thong thuong (nghi ra vi du roi kiem tra ket qua), o day ta
phat bieu TINH CHAT luon dung, va de Hypothesis tu sinh hang tram dau vao
di tim phan vi du.
"""

from hypothesis import given, settings, strategies as st

from app.graph.state import merge_unique_evidence


# ---------------------------------------------------------------------------
# STRATEGY: cong thuc de Hypothesis sinh du lieu ngau nhien
# ---------------------------------------------------------------------------

# URL co chu dich: co ban trung nhau, co ban khac dau "/" o cuoi, co ban
# khac hoa thuong -> ep ham phai chuan hoa dung.
url_st = st.sampled_from([
    "https://a.org/paper",
    "https://a.org/paper/",      # same URL, co dau / o cuoi
    "https://A.ORG/paper",       # same URL, viet hoa
    "https://b.org/doc",
    "",                          # URL rong
])

# id: chuoi ngan, hoac rong
id_st = st.sampled_from(["e1", "e2", "e3", ""])

evidence_st = st.fixed_dictionaries({
    "id": id_st,
    "url": url_st,
    "snippet": st.text(max_size=12),
    "full_text": st.text(max_size=12),
})

evidence_list_st = st.lists(evidence_st, max_size=6)


def norm(u: str) -> str:
    """Chuan hoa URL dung het nhu ham that lam."""
    return (u or "").rstrip("/").lower()


def identity_keys(rows: list[dict]) -> set[str]:
    """Tap dinh danh cua mot danh sach: id hoac URL da chuan hoa."""
    keys = set()
    for r in rows:
        if r.get("id"):
            keys.add(r["id"])
        if norm(r.get("url", "")):
            keys.add(norm(r["url"]))
    return keys


# ---------------------------------------------------------------------------
# TINH CHAT 1 — Gop voi rong thi khong doi
# ---------------------------------------------------------------------------
@given(evidence_list_st)
def test_gop_voi_rong_hai_chieu_nhu_nhau(xs):
    """merge(xs, []) phai bang merge([], xs)."""
    assert merge_unique_evidence(xs, []) == merge_unique_evidence([], xs)


# ---------------------------------------------------------------------------
# TINH CHAT 2 — Khong bao gio mat dinh danh
# ---------------------------------------------------------------------------
@given(evidence_list_st, evidence_list_st)
def test_khong_mat_dinh_danh(xs, ys):
    """Moi id/URL co trong dau vao phai con trong ket qua."""
    out = merge_unique_evidence(xs, ys)
    assert identity_keys(xs + ys) <= identity_keys(out)


# ---------------------------------------------------------------------------
# TINH CHAT 3 — Khong con URL trung sau khi gop
# ---------------------------------------------------------------------------
@given(evidence_list_st, evidence_list_st)
def test_khong_trung_url(xs, ys):
    """Hai dong trong ket qua khong duoc cung mot URL (sau chuan hoa)."""
    out = merge_unique_evidence(xs, ys)
    urls = [norm(r["url"]) for r in out if norm(r.get("url", ""))]
    assert len(urls) == len(set(urls))


# ---------------------------------------------------------------------------
# TINH CHAT 4 — Idempotent: gop hai lan bang gop mot lan
# ---------------------------------------------------------------------------
@given(evidence_list_st)
def test_idempotent(xs):
    """Chay lai tren ket qua da gop thi khong duoc doi nua."""
    once = merge_unique_evidence(xs, [])
    twice = merge_unique_evidence(once, [])
    assert once == twice


# ---------------------------------------------------------------------------
# TINH CHAT 5 — Khong phinh to
# ---------------------------------------------------------------------------
@given(evidence_list_st, evidence_list_st)
def test_khong_dai_hon_dau_vao(xs, ys):
    """Gop chi co the giu nguyen hoac rut ngan, khong bao gio dai them."""
    out = merge_unique_evidence(xs, ys)
    assert len(out) <= len(xs) + len(ys)


# ---------------------------------------------------------------------------
# TINH CHAT 6 — Du lieu "co gia tri" khong bi ghi de boi rong
# ---------------------------------------------------------------------------
@given(st.text(min_size=1, max_size=20))
@settings(max_examples=50)
def test_truong_rong_khong_xoa_du_lieu_cu(full_text):
    """Day la ly do ton tai cua ham: enrich tai full_text ve sau, khong
    duoc xoa mat snippet ma collector lay truoc do."""
    cu = [{"id": "e1", "url": "https://a.org/p", "snippet": "doan ngan", "full_text": ""}]
    moi = [{"id": "e1", "url": "https://a.org/p", "snippet": "", "full_text": full_text}]

    out = merge_unique_evidence(cu, moi)

    assert len(out) == 1
    assert out[0]["snippet"] == "doan ngan"      # khong duoc mat
    assert out[0]["full_text"] == full_text      # phai nhan cai moi
