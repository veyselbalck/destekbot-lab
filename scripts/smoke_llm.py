"""Duman testi: seçili sağlayıcıya gerçek bir sohbet ve embedding isteği atar.

Çalıştır:  python scripts/smoke_llm.py
"""

from destekbot.llm import Message, get_provider


def main() -> None:
    llm = get_provider()
    print(f"Sağlayıcı: {llm.name}")

    r = llm.chat(
        [
            Message("system", "Kısa ve Türkçe cevap ver."),
            Message("user", "Kurumsal bir bilgi asistanı ne işe yarar? Tek cümle."),
        ]
    )
    print(f"Cevap: {r.text.strip()}")
    print(f"Model: {r.model} | token: {r.usage.input_tokens} giriş / {r.usage.output_tokens} çıkış")

    vecs = llm.embed(["yıllık izin", "laptop açılmıyor"])
    print(f"Embedding: {len(vecs)} metin, vektör boyutu {len(vecs[0])}")


if __name__ == "__main__":
    main()
