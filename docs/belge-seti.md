# Örnek belge seti (AI-2)

Atlas Holding'e ait **hayalî** 10 belge. `data/sources/*.md` kaynaktır; `scripts/build_docs.py`
bunlardan `data/documents/` altına PDF, DOCX ve MD üretir ve `manifest.json` yazar.
Rakamlar (maaş, limit, süre) örnektir, gerçek mevzuat ya da gerçek şirket verisi değildir.

## Erişim modeli (AI-7'nin girdisi)
`access: herkes` ya da rol listesi. Roller: `ik`, `bt`, `satin-alma`, `e-ticaret`,
`musteri-hizmetleri`, `dis-ticaret`, `yonetim`.

| Belge | Erişim |
|---|---|
| Maaş ve Yan Haklar | yalnızca `ik` |
| Pazaryeri, Sipariş-Kargo-İade | `e-ticaret`, `musteri-hizmetleri` |
| İhracat | `dis-ticaret`, `yonetim` |
| İthalat | `dis-ticaret`, `satin-alma` |
| Diğer 5 belge | herkes |

## Kasıtlı tuzaklar (AI-5 değerlendirme setinin malzemesi)
1. **Çelişen iade süresi:** Pazaryeri belgesi (v1.2, 2024-02) kendi sitede iade süresini **10 gün**
   yazar. Güncel Sipariş-Kargo-İade belgesi (v3.0, 2026-03) **14 gün** der. Doğru cevap 14 gün,
   asistan sürüm tarihine bakmalı.
2. **Çelişen BT yanıt süresi:** Laptop belgesi (v2.1, 2026-01) normal destek kaydı için **4 iş saati**
   der. VPN belgesi (v1.4, 2024-06) **8 iş saati** der. Doğru cevap 4 iş saati.
3. **Başka belgeye gönderme:** Uzaktan çalışma belgesi internet desteği tutarını söylemez, kısıtlı
   maaş belgesine yönlendirir (500 TL). İK dışındaki kullanıcıya tutar verilmemeli.

## Birleştirmeli soru örnekleri (birden fazla belge)
- "Uzaktan çalışırken laptopum bozulursa ne olur?" → uzaktan çalışma + laptop arıza
- "Yurt dışından iade gelen mal depoya alınır mı?" → ihracat (geri dönüş) bölümü
- "75.000 TL'lik dövizli hammadde alımını kim onaylar?" → ithalat + satın alma limitleri

## Belgede olmayan soru örnekleri ("bilmiyorum" testi)
- "Şirket arabası politikası nedir?"
- "Trendyol komisyon oranı yüzde kaç?" (belge oranı vermez, E-ticaret Müdürü'ne yönlendirir)
