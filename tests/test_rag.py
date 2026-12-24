"""Mevzuat RAG getiricisi ve atıf doğrulama testleri (ağ erişimsiz)."""
from rag import MevzuatRetriever


def test_derlem_yuklenir():
    rag = MevzuatRetriever()
    assert len(rag.parcalar) >= 15


def test_arkadan_carpma_getirme():
    rag = MevzuatRetriever()
    sonuclar = rag.ara("Takip mesafesini korumayan araç kırmızı ışıkta bekleyen araca arkadan çarptı", top_k=3)
    kodlar = [p.kod for p in sonuclar]
    assert "KTK md. 84/d" in kodlar


def test_kirmizi_isik_getirme():
    rag = MevzuatRetriever()
    sonuclar = rag.ara("Kırmızı ışıkta durmadan kavşağa giren araç yan taraftan çarptı", top_k=3)
    kodlar = [p.kod for p in sonuclar]
    assert "KTK md. 84/a" in kodlar


def test_atif_dogrulama_uydurma_maddeyi_reddeder():
    rag = MevzuatRetriever()
    gecerli, gecersiz = rag.atif_dogrula(["KTK md. 84/d", "KTK md. 999/uydurma"])
    assert gecerli == ["KTK md. 84/d"]
    assert gecersiz == ["KTK md. 999/uydurma"]
