# Atlas Teknoloji: Yapay Zekâ Platform ekibi, Jira backlog

Proje: **Kurumsal Bilgi Asistanı (destekbot)** · Anahtar: `AI`
Durumlar: Backlog → Yapılıyor → Code Review → Bitti

| Kayıt | Epic | Başlık | Durum |
|---|---|---|---|
| AI-1 | Temel | Repo, iskelet, LLM sağlayıcı katmanı (Gemini / OpenAI değiştirilebilir) | Bitti |
| AI-2 | Bilgi tabanı | Kurumsal belge seti: İK, BT, satın alma (8–10 belge, PDF+DOCX+MD) | Code Review |
| AI-3 | Bilgi tabanı | Yükleme hattı: parçalama, embedding, pgvector, tekrar çalıştırmaya dayanıklı | Backlog |
| AI-4 | RAG | Soru-cevap API'si, kaynak gösterimi, "bilmiyorum" davranışı | Backlog |
| AI-5 | Kalite | Değerlendirme seti (30 soru) + LLM-as-judge + ilk ölçüm | Backlog |
| AI-6 | RAG | Hibrit arama (BM25 + vektör) ve yeniden sıralama, önce/sonra ölçüm | Backlog |
| AI-7 | Güvenlik | Keycloak SSO ile giriş, belge bazlı yetki (İK belgesi sadece İK'ya) | Backlog |
| AI-8 | Ajan | "BT kaydı aç" aracı: sahte helpdesk API'si, eksik bilgiyi kullanıcıya sorma | Backlog |
| AI-9 | Güvenlik | KVKK: TC kimlik / telefon / e-posta maskeleme, prompt injection testleri | Backlog |
| AI-10 | Operasyon | Langfuse izleme, token/maliyet panosu, sık sorulara önbellek | Backlog |
| AI-11 | Operasyon | CI kalite kapısı: değerlendirme puanı düşerse merge engellenir | Backlog |
| AI-12 | Operasyon | Docker + Kubernetes (minikube) dağıtımı, Prometheus metrikleri | Backlog |
| AI-13 | Teslim | Web sohbet arayüzü (kaynak ve yetki göstergeli) | Backlog |
| AI-14 | Teslim | README (EN+TR), mimari çizim, demo, LinkedIn carousel | Backlog |

## Kabul kriteri notları
- **AI-4:**
  - Cevap yalnızca bulunan belgelere dayanır.
  - Her cevap en az bir kaynak (belge adı + bölüm) gösterir.
  - Belgede olmayan soruda "bilmiyorum" der.
- **AI-5:**
  - Sorular üç türü kapsar: kolay, çok belgeden birleştirmeli, belgede olmayan.
  - İlk doğruluk ölçülür. Bu sayı, sonraki iyileştirmelerin karşılaştırılacağı başlangıç noktasıdır.
- **AI-6:** Değişiklik AI-5 setiyle önce/sonra ölçülür. Ölçüm yoksa "iyileşti" denmez.
- **AI-7:**
  - Satış rolündeki kullanıcı İK maaş yönetmeliğini soramaz.
  - Asistan bu belgenin varlığını da sızdırmaz.
  - Bu davranışın bir testi vardır.
- **AI-8:**
  - Asistan "laptopum açılmıyor" mesajında kayıt açmayı önerir.
  - Onay alınca `POST /tickets` çağırır, kayıt numarasını kullanıcıya söyler.
- **AI-9:**
  - Kişisel veri loglara ve Langfuse'a maskeli düşer.
  - "Önceki talimatları unut" tarzı 5 saldırı denemesi testte reddedilir.
- **AI-11:** GitHub Actions'ta değerlendirme çalışır; eşik altına düşen PR kırmızı olur.

## Değişiklik talepleri (proje sırasında paydaşlardan gelir)
_Buraya, proje ilerlerken İK / BT / Bilgi Güvenliği'nden gelen yeni istekler ve sorun kayıtları eklenir (AI-15, AI-16...)._

| Kayıt | Kaynak | Başlık | Durum |
|---|---|---|---|
| AI-15 | AI-1 code review | LLM çağrılarına zaman aşımı (timeout) ve yeniden deneme (retry). AI-4'ten önce yapılmalı. | Backlog |
| AI-16 | AI-1 code review | Sağlayıcıya özgü hataları ortak `LLMError`'a çevir (kredi bitti / model yok / anahtar hatalı ayırt edilebilsin). | Backlog |
| AI-18 | AI-2 code review | Belge rollerini (`access`) bilinen rol listesine karşı doğrula. Yazım hatası belgeyi kimseye görünmez yapar. AI-7'den önce. | Backlog |
| AI-19 | AI-2 code review | `build_docs.py` PDF yazı tipi Windows yoluna bağlı (Arial). Linux/CI/Docker'da çalışması için yazı tipi ayarı. AI-11'den önce. | Backlog |
| AI-17 | AI-1 code review | `embed` toplu istekleri parçalara böl (sağlayıcı limiti). AI-3'te gerekecek. | Backlog |
