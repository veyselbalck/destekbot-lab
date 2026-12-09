# destekbot-lab: AI Engineering lab

## Kim, neden
- Kullanıcı Veysel: Bilgisayar Mühendisliği mezunu (Lisans).
- Geçmişi: Python, OpenAI API ile sohbet botu, n8n, Google Cloud (API açma, anahtar alma), e-ticaret (Ticimax, Trendyol). minicuzdan-lab'da Docker, Kubernetes (minikube), CI/CD, Prometheus/Grafana kurdu.
- Kurumsal RAG, LLM ops ve ajanlar konusunda **iş deneyimi yok**; bunları burada yaparak öğreniyor.
- **Amaç:** "AI Engineer işini de yapabilirim, bak yaptım" diyebilmek. Proje bitince LinkedIn'de şu başlıkla paylaşılacak: **"From zero to production: I built and ran my own AI Engineering lab 🤖"** (minicuzdan'ın "System & Cloud Engineering lab" gönderisiyle aynı biçim: İngilizce carousel, gerçek ekran görüntüleri).
- **Kullanıcıyla Türkçe konuş.** Sade ve kısa ol. Yeni terimi ilk geçtiğinde **Terim (okunuş)(anlam)** biçiminde ver. minicuzdan'da terim yükü onu yordu, burada bundan kaçın.

## Senaryo: büyük şirkette AI Engineer
**Atlas Holding** (hayalî; perakende, tekstil fabrikası ve teknoloji şirketleri olan bir grup). Sen **Atlas Teknoloji'nin Yapay Zekâ Platform ekibinde AI Engineer**sın.

- **Görev:** holding çalışanları için **kurumsal bilgi asistanı** kurmak. Çalışanlar İK yönetmeliği, BT destek prosedürleri, satın alma kuralları gibi sorularını sorar. Asistan şirket belgelerinden kaynak göstererek cevap verir. Gerekirse BT destek kaydı açar.
- **Büyük şirket gerçekleri:**
  - Herkes her belgeyi göremez (İK belgesini sadece İK görür).
  - KVKK gereği kişisel veri loglara düşmez.
  - Her model değişikliği kalite testinden geçmeden canlıya çıkmaz.
  - Maliyet izlenir; servis Kubernetes'te çalışır.
- **Paydaşlar (Claude oynar):** ürün sahibi (İK ve BT birimleri), bilgi güvenliği, kıdemli mühendis (code review). Proje ilerlerken yeni istek ya da sorun kaydı açabilirler (büyük şirkette değişiklik talebi normaldir).

## Mimari (hedef)
Belge kaynakları (PDF/DOCX/MD) → yükleme hattı (parçalama, embedding) → Postgres + pgvector → RAG API (FastAPI):
- Hibrit arama + yeniden sıralama
- Yetki filtresi
- Kişisel veri maskeleme
- Araç çağırma: BT kaydı açma

Kullanıcı tarafı ve işletim:
- **Kullanıcı:** Keycloak ile giriş (SSO), web sohbet arayüzü.
- **İzleme:** Langfuse ile her LLM çağrısının izi (trace), maliyet ve kalite.
- **Kalite kapısı:** değerlendirme seti CI'da çalışır, düşerse merge engellenir.
- **Çalıştırma:** Docker → minicuzdan'daki Kubernetes (minikube), Prometheus/Grafana metrikleri.

## LinkedIn'de "yaptım" diyeceğin mühendislikler
- **Kurumsal RAG:** hibrit arama (BM25 + vektör), yeniden sıralama (reranking), kaynak gösterimi.
- **Belge bazlı yetkilendirme:** RBAC (rol tabanlı erişim).
- **LLM değerlendirme:** test seti, LLM-as-judge, CI'da kalite kapısı.
- **Ajan:** araç çağırma (tool calling) ile BT destek kaydı açma.
- **Güvenlik ve uyum:** kişisel veri maskeleme (KVKK), prompt injection'a karşı koruma.
- **LLM gözlemlenebilirliği:** Langfuse, token ve maliyet takibi, önbellek (cache).
- **Platform:** sağlayıcıdan bağımsız LLM katmanı (Gemini ↔ OpenAI/Azure OpenAI değiştirilebilir).
- **Altyapı:** Docker, Kubernetes, GitHub Actions, SSO (Keycloak).

## Yapılacaklar (sıralı, gün yok; ayrıntı `jira.md`'de)
1. Repo, proje iskeleti, LLM sağlayıcı katmanı (Gemini varsayılan; anahtar `.env`'de).
2. Örnek kurumsal belge seti (İK, BT, satın alma) ve yükleme hattı (pgvector).
3. RAG API: arama, cevap, kaynak gösterimi; ilk değerlendirme seti ve ilk ölçüm.
4. Arama kalitesini yükselt: hibrit arama + yeniden sıralama, değerlendirmeyle ölç.
5. Yetkilendirme: Keycloak ile giriş, belge bazlı erişim.
6. Ajan: BT destek kaydı açma aracı (sahte helpdesk API'si).
7. Güvenlik: kişisel veri maskeleme, prompt injection testleri.
8. Gözlemlenebilirlik: Langfuse, maliyet, önbellek.
9. CI kalite kapısı + Docker + Kubernetes'e dağıtım.
10. README (EN+TR), mimari çizim, demo, LinkedIn carousel.

## Çözülen sorunlar
Proje ilerlerken **gerçekten yaşanan** sorunları buraya yaz: belirti → kök neden → çözüm → önlem. LinkedIn ve mülakattaki en güçlü malzeme budur. Uydurma sorun yazılmaz.

- **AI-1, yanlış Python:** `ModuleNotFoundError: No module named 'destekbot'` → VS Code "çalıştır" düğmesi sistemdeki genel Python'u kullandı, paketler `D:\venvs\destekbot` venv'indeydi → venv'in python'u elle çağrıldı → önlem: VS Code'da interpreter olarak venv seçilir.
- **AI-1, Gemini kredisi:** `402 RESOURCE_EXHAUSTED, prepayment credits are depleted` → Google projesinin ön ödeme bakiyesi bitmişti, kodda hata yoktu → AI Studio'da faturalama düzeltildi → önlem: LLM çağrısı hatalarında önce HTTP kodu okunur (402 = para, 404 = model, 401 = anahtar).
- **AI-2, Word kilit dosyası git'e girecekti:** `git status`'ta `data/documents/~$-yillik-izin-yonetmeligi.docx` göründü → DOCX'i Word'de açınca Word geçici bir kilit dosyası (`~$...`) bırakır, `git add .` onu da topladı → `git rm --cached` ile çıkarıldı → önlem: `.gitignore`'a `~$*` eklendi; `git add .` sonrası her zaman `git status` okunur.
- **AI-1, emekli model:** `404 NOT_FOUND, gemini-2.5-flash is no longer available to new users` → model adı eskimişti → varsayılan `gemini-3.5-flash-lite` yapıldı → önlem: model adları kodda sabit değil, `.env`'den gelir; model değişimi kod değişikliği gerektirmez.

## Çalışma kuralları
- **Terminal işi az olsun.** Dosyaları Claude yazar. Kullanıcı gerekli komutları çalıştırır, her dosya ve komut için "ne işe yarar, neden" 1–2 cümleyle anlatılır. Amaç mülakatta kendi ağzıyla anlatabilmesi.
- **Büyük şirket düzeni:**
  - Her iş bir Jira kaydıdır (`AI-12`).
  - Her kayıt ayrı bir dalda yapılır, commit mesajı kayıt numarasıyla başlar.
  - Pull request ve kısa bir code review yapılır, `main` her zaman çalışır durumda kalır.
- Gizli bilgiler (API anahtarı, `.env`) repoya girmez; `.env.example` kullan.
- C:'de az yer var: büyük her şey D:'ye (WSL ve Docker zaten `D:\WSL\Ubuntu`'da). Bu lab çalışırken gereksiz servisleri durdur (16 GB RAM).
- **CV / iş başvurusu tarafına dokunma.** O iş career-ops oturumunda yürüyor. Bitmeyen şeyi "yaptım" diye yazdırma. Sayılar (doğruluk %, maliyet) yalnızca gerçekten ölçüldüyse yazılır.
- Her oturum sonunda "İlerleme" bölümünü güncelle. Her biten madde için bir **mülakat cümlesi** ekle.

## İlerleme
- 2026-12-09: Klasör, plan ve `jira.md` hazır (career-ops oturumunda açıldı). Henüz kurulum yok. Sıradaki: madde 1.
- 2026-12-09: **AI-1 kodu bitti**, duman testi gerçek Gemini ile geçti (sohbet + embedding). Venv `D:\venvs\destekbot`'te. PR review edildi ve `main`'e merge edildi (review notları AI-15/16/17 oldu). Ölçülen: Gemini embedding vektör boyutu **3072** (AI-3'te pgvector sütun boyutu buna göre). Sıradaki: AI-2.
- 2026-12-09: **AI-2 kodu bitti**: 10 hayalî belge (PDF/DOCX/MD, e-ticaret ve dış ticaret dahil), tek kaynaktan üreten betik, 10 test geçti. PR review bekliyor. Sıradaki: AI-3 (yükleme hattı, pgvector).
  - **Mülakat cümlesi (AI-2):** "Belge setini kaynak Markdown'dan betikle PDF/DOCX/MD olarak ürettim; her belgenin meta verisinde kimin görebileceği yazılı, ve değerlendirme için kasıtlı çelişkiler (eski/yeni sürüm) koydum."
  - **Mülakat cümlesi (AI-1):** "LLM'i bir arayüzün arkasına koydum; Gemini, OpenAI ve Azure OpenAI tek ayarla (`LLM_PROVIDER`) değişiyor, model adları koda gömülü değil. Gemini bir modeli emekli ettiğinde kod değil sadece ayar değişti."
