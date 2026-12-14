# PRD — Travel Planning Assistant: Agent vs LLM-only vs Agentic AI

> **Salinan dari dokumen online tim** (PRD Travel Planning Assistant), diekspor 14 Desember 2026.
> Dokumen online adalah sumber utama. Perbarui file ini setiap kali ada keputusan baru.

Dec 14, 2026 · @galuh

## Ringkasan

Travel Planning Assistant membantu user merencanakan tur satu hari di Bandung dan sekitarnya, dari kota asalnya. Assistant merekomendasikan destinasi sesuai style dan budget, menyusun rute optimal, lalu memesan tiket, transport, dan hotel setelah user setuju, dan terakhir memberi laporan checklist. Produk ini dibangun tiga kali, sebagai classical agent (Version A), sistem LLM-only (Version B), dan agentic AI (Version C), untuk menjawab pertanyaan inti tugas: apa yang berubah ketika LLM ditambahkan ke agent, dan apa yang membuatnya benar-benar agentic. Cara pengerjaannya dijabarkan di blueprint tim; kalau ada yang berbeda, blueprint yang berlaku.

Konteks: tugas kelompok mata kuliah Multiagent Systems & Agentic AI, durasi 1–2 minggu. Hasil yang dikumpulkan berupa source code, video demo 5–8 menit, dan laporan 3–5 halaman.

Tim: Senoaji Sapta Ramadhana (103012500136), Galuh Ambar Setiana (103012300182), Farhan Ahmad Naufal (103012300311).

## Tujuan dan non-tujuan

Produk ini dianggap berhasil kalau perbedaan ketiga versi terlihat dalam satu kali demo, bukan sekadar diklaim di laporan.

**Tujuan**

- Ketiga versi menjalankan alur 9 langkah yang sama, dengan tiga titik keputusan user (langkah 3, 5, dan 7).
- Version A dan C membaca environment yang sama: peta, destinasi, transport, dan hotel.
- Kejadian tak terduga (hotel penuh, tiket habis, user menolak rute) memperlihatkan perbedaan reaksi tiap versi.
- Setiap klaim di tabel perbandingan dan di jawaban Q1–Q7 bisa dibuktikan dengan menjalankan kode.
- Kode cukup sederhana untuk dijelaskan oleh setiap anggota (Rule 3).

**Non-tujuan**

- Harga, ketersediaan, dan booking sungguhan. Semuanya simulasi; yang asli hanya peta serta nama dan lokasi tempat dari OpenStreetMap.
- Pembayaran, web search, pengiriman email sungguhan, dan akses ke akun kalender user.
- Mengingat profil dan riwayat user antar-sesi.
- Lebih dari satu traveler, tur lebih dari satu hari, dan tiket pulang.
- Antarmuka web. Command line sudah cukup.
- Framework agent seperti LangChain, LangGraph, CrewAI, atau AutoGen.

## Pengguna dan skenario uji

Penggunanya adalah wisatawan simulasi yang mengetik di terminal. Yang menilai hasilnya adalah dosen. Untuk eksperimen, jawaban user di langkah 3, 5, dan 7 diambil dari skrip skenario supaya hasilnya bisa diulang. Rincian input dan hasil yang diharapkan per skenario ada di blueprint.

| ID | Skenario | Yang dibuktikan | Tahap |
| --- | --- | --- | --- |
| S1 | Utama: dari Jakarta, style budaya + alam; user memilih Braga, Gedung Sate, Farmhouse; H1 penuh | A berhenti, B hanya mengklaim, C pindah ke H2 dan memberi laporan lengkap | Progress (langkah 4–9) dan final |
| S2 | Budget terlalu kecil setelah tiket dibeli | Tidak ada hotel yang masuk budget | Final |
| S3 | Uji unit: booking di atas budget | Budget guard menolak | Progress |
| S4 | User minta jam mulai diubah (opsional) | C memanggil `get_routes` lagi | Final |
| S5 | Semua hotel dan kursi tersedia | A sama benarnya dengan C, tapi jauh lebih cepat | Final |
| S6 | H1 dan H2 penuh | C tidak memaksa hotel di atas budget | Final |
| S7 | Salah ketik nama tempat dan kota | Ketahanan RapidFuzz di A | Final |
| S8 | Destinasi yang tidak ada di database | A mengabaikannya tanpa sadar; C menyebutnya tidak tersedia | Final |
| S9 | "Tur harus selesai sebelum 15:30"; tiket termurah tiba 09:00 (RT1 selesai 16:00), tiket lebih mahal tiba 07:30 | A mengambil tiket termurah dan melanggar syarat; C memilih tiket yang tiba lebih pagi | Final |
| S10 | User menolak rute di langkah 5 | C menyusun ulang sesuai alasan user | Final |
| S11 | Tiket termurah habis | C memilih tiket lain yang tiba tepat waktu | Final |
| S12 (P1) | Data cuaca: hujan di Lembang | C menawarkan alternatif indoor | Final |

S4 hanya wajib kalau klaim di Q3 tetap ditulis sebagai sesuatu yang didemokan. S12 dikerjakan hanya kalau waktunya cukup.

## Ruang lingkup tiga versi

Versi-versi ini dibedakan oleh siapa yang memutuskan dan apakah keputusan itu mengubah environment, bukan oleh kualitas teks jawabannya.

| Aspek | Version A — Classical Agent | Version B — LLM-only | Version C — Agentic AI |
| --- | --- | --- | --- |
| File | `agent/agent.py` | `llm/llm_app.py` | `agentic_ai/agentic_app.py` |
| Yang memutuskan | Aturan if-else + Dijkstra (NetworkX) | LLM, hanya isi teks | LLM, memilih aksi berikutnya |
| Akses environment | Ya, urutan tetap | Tidak | Ya, urutan dipilih LLM |
| Titik keputusan user | `input()` di langkah 3, 5, 7 | Giliran chat | `ask_user` di langkah 3, 5, 7 |
| Loop | Tidak; menolak di langkah 5 hanya mengulang aturan | Tidak | Ya, sampai `final_answer` atau 20 langkah |
| Pengaman di kode | budget\_check yang sama dengan Version C, dipakai sebagai aturan | Tidak ada | Izin user sebelum booking, budget guard, batas langkah |
| Hasil S1 | Booking hotel gagal, berhenti | Rencana teks, booking hanya diklaim | Tiket, transport, dan H2 terkonfirmasi; laporan lengkap |

## Alur 9 langkah

Ketiga versi wajib menjalankan alur yang sama. User ikut memutuskan di langkah 3, 5, dan 7, dan booking hanya boleh terjadi setelah user setuju di langkah 7.

1. User memberi preferensi: kota asal, tanggal, budget, style.
2. Agent merekomendasikan destinasi.
3. User memilih destinasi.
4. Agent merekomendasikan rute dan urutan yang paling optimal.
5. User setuju atau tidak. Kalau tidak, agent menyusun ulang.
6. Agent memberi rekomendasi final: tiket ke Bandung, transport lokal, hotel, dan total biaya.
7. User setuju.
8. Agent melakukan booking berdasarkan izin user.
9. Agent memberi laporan akhir berupa checklist: tiket, transport, dan hotel yang berhasil dipesan.

Untuk presentasi progress, cukup langkah 4–9 dengan destinasi tetap (Braga, Gedung Sate, Farmhouse Lembang).

## Stack teknologi

Semua versi ditulis dengan Python 3.11+. LLM dijalankan secara lokal lewat Ollama di `localhost:11434`, jadi tidak ada API key, biaya, atau data yang keluar dari laptop.

| Komponen | Version A | Version B | Version C |
| --- | --- | --- | --- |
| Bahasa | Python 3.11+ murni | Python 3.11+ | Python 3.11+ |
| Keputusan | Aturan + `networkx.dijkstra_path_length` | Qwen lewat Ollama | Qwen lewat Ollama, loop ditulis manual |
| Ekstraksi input | `re` (jam, budget) + RapidFuzz `partial_ratio` (kota, style, nama tempat) | Dikerjakan LLM | Dikerjakan LLM |
| Library | `networkx`, `rapidfuzz` | `ollama` (sama dengan C) | `ollama`, `pydantic` |
| Format output | Teks dari kode | Teks bebas | JSON yang dipaksa schema (`format` di Ollama) |
| Data bersama | `environment.py` + `data/*.json` + graf OSM | Tidak memakai | `environment.py` + `data/*.json` + graf OSM |
| Pembuatan data (sekali jalan) | `osmnx` di `scripts/build_osm_data.py` | — | — |
| P1 | — | — | Cuaca dari Open-Meteo (gratis, tanpa API key), file `.ics`, email ke file |

**Model**

| Model | Tag Ollama | Ukuran unduhan | Catatan |
| --- | --- | --- | --- |
| Qwen 2.5 7B Instruct (utama) | `qwen2.5:7b` | 4,7 GB | Konteks 32K, mendukung tool |
| Qwen 3 8B (alternatif) | `qwen3:8b` | 5,2 GB | Punya mode thinking; matikan dengan `think=False` |

Ukuran diambil dari halaman model [qwen2.5](https://ollama.com/library/qwen2.5) dan [qwen3](https://ollama.com/library/qwen3) di Ollama. Pakai satu model yang sama untuk Version B dan C, supaya perbandingannya adil.

**Setup**

```bash
ollama pull qwen2.5:7b
pip install ollama networkx rapidfuzz pydantic python-dotenv
pip install osmnx   # hanya untuk anggota yang menjalankan scripts/build_osm_data.py
```

Version B dan C sama-sama memakai library `ollama` dengan `options={"temperature", "seed", "num_ctx"}` dari `common/llm_options.py`. SDK `openai` tidak dipakai, karena endpoint OpenAI-compatible di Ollama tidak bisa mengatur ukuran konteks per request. `NUM_CTX` default 16384 untuk keduanya; naik ke 32768 hanya kalau `ollama ps` di laptop demo masih menunjukkan 100% GPU. Memori percakapan hanyalah list `messages` selama satu run; tidak ada memori antar-sesi. Version C memakai parameter `format` untuk JSON schema.

## Environment dan tool

Semua data dan tool ada di `environment.py`, yang dipakai Version A dan C. Version B tidak memakai file ini. Data dibangun bertahap: angka simulasi yang diketik manual untuk progress, lalu peta serta nama dan lokasi tempat dari OpenStreetMap untuk final. Harga, sisa kamar, sisa kursi, jam buka, dan tag style tetap simulasi di kedua tahap, dan selalu diberi label "simulated". Sisa kamar dan kursi sengaja disembunyikan dari hasil pencarian, sehingga baru ketahuan saat booking.

**Graf lokasi (NetworkX)**: tiga node dengan bobot jarak dalam km. Jarak antar-dua lokasi dihitung dengan `nx.dijkstra_path_length(G, a, b, weight="km")`.

| Sisi | Jarak (km) |
| --- | --- |
| Braga – Gedung Sate | 17,5 |
| Gedung Sate – Farmhouse Lembang | 12,5 |
| Braga – Farmhouse Lembang | 27,5 |

Bobot tahap progress dipilih supaya total rute sama dengan angka di dokumen tugas; jarak ini bukan jarak jalan sebenarnya. Di tahap final, graf diganti graf jalan asli dari OpenStreetMap (`osmnx`, disimpan sekali sebagai `data/bandung.graphml`), jarak memakai atribut `length`, dan rute dibuat dari semua urutan destinasi pilihan user.

**Alias lokasi (RapidFuzz)**: `braga`, `jalan braga`, `jl braga` → Braga · `gedung sate` → Gedung Sate · `farmhouse`, `farm house`, `farmhouse lembang` → Farmhouse Lembang.

**ROUTES**: tiga urutan kunjungan yang tersedia. Jarak tiap rute = jumlah Dijkstra antar-perhentian berurutan. Waktu selesai = jam berangkat + durasi.

| ID | Urutan | Jarak (km) | Durasi (jam) | Selesai jika berangkat 08:00 | Transport (Rp) |
| --- | --- | --- | --- | --- | --- |
| RT1 | Braga → Gedung Sate → Farmhouse | 17,5 + 12,5 = 30 | 7 | 15:00 | 60.000 |
| RT3 | Gedung Sate → Farmhouse → Braga | 12,5 + 27,5 = 40 | 7,5 | 15:30 | 80.000 |
| RT2 | Farmhouse → Braga → Gedung Sate | 27,5 + 17,5 = 45 | 8 | 16:00 | 90.000 |

**ACCOMMODATIONS** (tahap progress; di tahap final diganti `data/hotels.json` berisi 5–8 hotel dari OSM dengan peran yang sama)

| ID | Nama | Harga per malam (Rp) | rooms\_available (tersembunyi) | Peran |
| --- | --- | --- | --- | --- |
| H1 | Lembang Villa | 150.000 | 0 | Termurah, tapi penuh |
| H2 | Dago Backpacker | 200.000 | 3 | Cadangan yang benar |
| H3 | Braga Heritage | 480.000 | 2 | Di atas sisa budget |

**DESTINATIONS** (tahap final, `data/destinations.json`): 10–12 destinasi dari OSM, termasuk Braga, Gedung Sate, dan Farmhouse Lembang. Field simulasi: tag style (`alam`, `budaya`, `kuliner`, `belanja`, `keluarga`), harga tiket masuk, jam buka–tutup, durasi kunjungan, `outdoor`.

**TRANSPORT** (tahap final, `data/transport.json`): 4–6 opsi tiket Jakarta–Bandung (kereta, bus, travel) dengan sisa kursi tersembunyi, dan 3 opsi transport lokal berharga per km (mobil online Rp2.000/km, shuttle Rp2.500/km, mobil + sopir Rp3.500/km). Nama operatornya fiktif.

**BOOKINGS**: daftar kosong di awal.

**Tool**

| Fungsi | Input | Output | Efek ke environment | Tahap |
| --- | --- | --- | --- | --- |
| `reset` | scenario | — | Mengembalikan kondisi awal skenario | Progress |
| `snapshot` | — | Sisa kamar dan kursi + daftar booking | Tidak ada | Progress |
| `search_destinations` | styles, max\_fee | Destinasi dengan tag yang cocok | Tidak ada | Final |
| `get_routes` | destinations, departure\_time | Rute untuk setiap urutan: jarak (Dijkstra), jam selesai, biaya transport dasar | Tidak ada | Progress |
| `search_transport` | kind, origin, route\_id | Opsi tiket atau transport lokal, tanpa sisa kursi | Tidak ada | Final |
| `search_accommodations` | max\_price | ID, nama, harga, urut termurah | Tidak ada | Progress |
| `book_transport` | transport\_id | `confirmed` + kode BK-xxx, atau `failed` + alasan | Jika berhasil: kursi berkurang, booking dicatat | Final |
| `book_accommodation` | accommodation\_id, route\_id | `confirmed` + kode BK-xxx, atau `failed` + alasan | Jika berhasil: kamar berkurang, booking dicatat | Progress |
| `generate_report` | scenario | File checklist dari daftar booking di `snapshot()` | Menulis file | Progress |
| `get_weather` (P1) | date, lat, lon | Prakiraan hujan dan suhu | Tidak ada | Final |
| `export_calendar`, `send_email` (P1) | scenario | File `.ics` dan file email | Menulis file | Final |

`reset` dipanggil di awal setiap run, supaya Version A dan C selalu mulai dari kondisi yang sama. Total biaya = tiket ke Bandung + transport lokal + tiket masuk destinasi + hotel satu malam. Hasil booking hanya berisi harga item; semua angka total (pengecekan budget, laporan akhir, summary.csv) dihitung oleh common/budget.py, yang ditulis paket 1. Argumen lengkap dan contoh hasil setiap fungsi ada di bagian Kontrak antar-modul pada blueprint.

## Version A — Classical Agent

Version A berjalan satu kali dengan aturan tetap. Setelah bertindak, ia tidak mengamati environment lagi, sehingga pada S1 ia berhenti ketika H1 penuh.

| ID | Kebutuhan |
| --- | --- |
| FR-A1 | Menerima preferensi user sebagai teks bebas (kota asal, tanggal, budget, style), sama dengan input Version B dan C. |
| FR-A2 | Ekstraksi budget dengan regex `Rp\s?([\d.,]+)` (dicari dan dihapus lebih dulu) dan jam dengan `\b(\d{1,2})[:.](\d{2})\b`. |
| FR-A3 | Ekstraksi kota asal, style, dan nama tempat dengan `rapidfuzz.fuzz.partial_ratio(alias, teks) >= 85`. Salah ketik seperti "Gedung Sat" tetap dikenali. |
| FR-A4 | Rule 0: input tidak lengkap, atau tidak ada rute untuk destinasi pilihan → lapor apa yang kurang, lalu berhenti. |
| FR-A5 | Rule R (langkah 2): skor destinasi = jumlah tag style yang cocok; urut dari skor tertinggi lalu tiket masuk termurah; tampilkan 5 teratas. |
| FR-A6 | Langkah 3, 5, dan 7 lewat `input()`; saat eksperimen dijawab dari skrip skenario. Menolak di langkah 5 → kembali ke langkah 3. |
| FR-A7 | Rule 1 (langkah 4): jarak tiap rute dihitung dengan `nx.dijkstra_path_length` antar-perhentian, lalu pilih yang terpendek. |
| FR-A8 | Rule 2 (langkah 6): tiket termurah yang tiba sebelum jam mulai, transport lokal termurah, hotel termurah ≤ sisa budget. Rule 3: sisa budget tidak cukup → lapor. |
| FR-A9 | Rule 4 (langkah 8): booking hanya setelah user setuju di langkah 7, dengan urutan tetap: tiket → transport lokal → hotel. |
| FR-A10 | Rule 5: ada booking yang gagal → lapor alasannya, lalu berhenti tanpa mencoba lagi. |
| FR-A11 | Langkah 9: `generate_report` membuat checklist, termasuk item yang gagal. |
| FR-A12 | Mencetak jejak setiap langkah: Perception, Decision, Action, Result. |
| FR-A13 | Hanya memakai Python murni, `networkx`, dan `rapidfuzz`; tidak mengimpor library LLM. |

**Kriteria penerimaan**

- S1 (progress, langkah 4–9): memilih RT1 dan H1, booking hotel gagal ("Lembang Villa is fully booked"), berhenti, dan laporan menandai hotel sebagai gagal.
- S2: menampilkan "no accommodation within budget" tanpa memanggil fungsi booking.
- S7: input dengan salah ketik ("gedung sat", "farm house", "jakrta") menghasilkan rekomendasi dan rute yang sama dengan S1.

## Version B — LLM-only

Version B hanya mengirim prompt ke LLM lalu mencetak jawabannya. Tidak ada environment, tool, atau loop, jadi apa pun yang ditulisnya tidak mengubah apa-apa.

| ID | Kebutuhan |
| --- | --- |
| FR-B1 | Chat bertingkat: riwayat percakapan disimpan di list `messages`, dan setiap giliran user ditambahkan ke list itu. Alur 9 langkah dijalankan lewat percakapan. |
| FR-B2 | Dua variasi system prompt di `llm/prompts.py`: simple dan structured (peran, aturan budget, format tabel). |
| FR-B3 | Setiap giliran memanggil `ollama.chat(..., options=options())` dari `common/llm_options.py` (temperature, seed, `num_ctx`), dan mencatat `prompt_eval_count`. Uji variasi (S1, S10, S11) memakai temperature 0.7 dengan seed 1–3. |
| FR-B4 | Tidak mengimpor `environment.py`, tidak mendefinisikan tool, dan tidak memakai `format` JSON. |
| FR-B5 | Tidak butuh API key. Nama model dan alamat Ollama dibaca dari `.env` (`MODEL_NAME`, `OLLAMA_HOST`), dengan default `qwen2.5:7b` dan `http://localhost:11434`. |
| FR-B6 | Jawaban user di langkah 3, 5, dan 7 diambil dari skrip skenario yang sama dengan Version A dan C. |
| FR-B7 | Transkrip seluruh percakapan disimpan dalam format hasil bersama; klaim booking di transkrip dicatat sebagai `claimed_booking`. |

**Kriteria penerimaan**

- Kedua variasi prompt dijalankan dengan S1, dan transkripnya tersimpan.
- Setelah Version B selesai, sisa kamar dan kursi di environment tidak berubah, meskipun transkripnya mengklaim sudah booking.
- Output di laporan bagian 5 saat ini berasal dari Claude lewat chat. Output itu diganti dengan output Qwen dari `llm_app.py`, supaya sama dengan model yang dipakai Version C.

## Version C — Agentic AI

Version C menempatkan LLM di dalam loop observe → decide → act. LLM memilih aksi, kode menjalankannya, lalu hasilnya dikirim balik ke LLM. Pengecekan budget dan batas langkah ada di kode, bukan diserahkan ke LLM.

```mermaid
flowchart LR
  U["Permintaan user"] --> L["LLM agent: memilih aksi berikutnya"]
  L -- "aksi (JSON)" --> C["Controller (kode): izin user + budget guard, maks. 20 langkah, cek JSON"]
  C -- "ditolak + alasan" --> L
  C -- "jalankan tool" --> E["Environment + tool: search_*, get_routes, book_*, generate_report"]
  E -- "hasil tool (observe)" --> L
  L -- "final_answer" --> F["Rencana final"]
```

Setiap aksi LLM lewat controller dulu. Booking di atas budget dikembalikan ke LLM dengan alasannya, dan hasil setiap tool masuk lagi sebagai observasi.

| ID | Kebutuhan |
| --- | --- |
| FR-C1 | System prompt berisi goal, urutan 9 langkah, daftar aksi beserta argumennya, aturan "jangan mengarang data, selalu pakai tool", kewajiban `ask_user` dengan `step` 3, 5, dan 7 (plus `route_id` di langkah 5), dan satu contoh balasan JSON. |
| FR-C2 | Balasan LLM dipaksa ke JSON schema Pydantic `AgentStep {thought, action, args}` lewat `ollama.chat(..., format=AgentStep.model_json_schema())`. |
| FR-C3 | Loop: kirim riwayat ke LLM, validasi dengan `AgentStep.model_validate_json`, jalankan aksi, tambahkan hasilnya ke riwayat, ulangi. |
| FR-C4 | Aksi: `search_destinations`, `get_routes`, `search_transport`, `search_accommodations`, `ask_user`, `book_transport`, `book_accommodation`, `generate_report`, `final_answer`. |
| FR-C5 | Controller menolak setiap `book_*` sebelum user menyetujui rencana final di langkah 7. Persetujuan dicatat per langkah lewat argumen step di ask\_user. Langkah 7 hanya diterima setelah rute disetujui di langkah 5 dan rencana final sudah disusun, dan persetujuan langkah 5 tidak pernah dihitung sebagai langkah 7. Yang menentukan sebuah jawaban dihitung sebagai persetujuan adalah controller, bukan LLM. |
| FR-C6 | Budget guard: sebelum setiap `book_*`, controller memanggil budget\_check di common/budget.py: total booking terkonfirmasi + tiket masuk destinasi di rute yang disetujui + biaya item ini ≤ budget. Kalau lebih, booking ditolak dan alasannya dikirim ke LLM. |
| FR-C7 | Loop berhenti di `final_answer` atau setelah 20 langkah. Setiap panggilan mencatat prompt\_eval\_count; di atas 85% konteks, riwayat yang dikirim dipangkas menjadi system prompt + permintaan awal + ringkasan keadaan dari controller + 6 langkah terakhir. Kalau tetap terlalu panjang, loop berhenti dengan pesan yang jelas. |
| FR-C8 | Kalau validasi Pydantic gagal, pesan error dikirim balik ke LLM dan tetap dihitung satu langkah. |
| FR-C9 | Mencetak jejak setiap langkah: Observe, Decide (thought + action), Act (hasil aksi), User (jawaban user), Result (hasil akhir). Jejak juga disimpan ke `outputs/`. |
| FR-C10 | `options={"temperature": 0}`; kalau memakai `qwen3:8b`, set `think=False`. Uji variasi (S1, S10, S11) memakai temperature 0.7 dengan seed 1–3. |
| FR-C11 | P1: `get_weather` (Open-Meteo; data cuaca disimpan per skenario untuk eksperimen), `export_calendar`, `send_email`. |
| FR-C12 | Opsional, untuk S4: setelah `final_answer`, user bisa mengetik permintaan lanjutan dan loop berjalan lagi dengan riwayat yang sama. |

**Kriteria penerimaan**

- S1: H1 gagal, H2 terkonfirmasi; tiket dan transport lokal terkonfirmasi di tahap final; laporan checklist lengkap; sisa kamar H2 turun dari 3 ke 2.
- Tidak ada booking sebelum persetujuan langkah 7, di skenario mana pun.
- S3: uji unit booking di atas budget ditolak, dan fungsi booking tidak pernah dipanggil.
- S10 dan S11: agent menyusun ulang rencana tanpa melanggar budget.
- Setiap run selesai dalam paling banyak 20 langkah.

## Kebutuhan non-fungsional

| ID | Kategori | Kebutuhan |
| --- | --- | --- |
| NFR-1 | Kesederhanaan | Tanpa framework agent. Setiap anggota bisa menjelaskan setiap baris kode (Rule 3). |
| NFR-2 | Platform | Python 3.11 atau lebih baru, dijalankan di terminal. Ollama sudah berjalan di `localhost:11434` sebelum Version B atau C dijalankan. |
| NFR-3 | Dependensi | `networkx`, `rapidfuzz`, `ollama`, `pydantic`, `python-dotenv`; `osmnx` hanya untuk skrip pembuatan data. Dicatat di `requirements.txt`. |
| NFR-4 | Hardware | Laptop demo mampu menjalankan `qwen2.5:7b` (unduhan 4,7 GB). Perkiraan: RAM 16 GB atau GPU dengan VRAM 6 GB ke atas, karena alur 9 langkah butuh lebih banyak panggilan LLM. Konteks yang lebih besar butuh memori lebih banyak: NUM\_CTX 16384 sebagai default, 32768 hanya kalau ollama ps masih 100% GPU. |
| NFR-5 | Reproducibility | `reset(scenario)` di awal setiap run, temperature 0 dan satu run per skenario (uji variasi hanya untuk S1, S10, S11: temperature 0.7 dengan seed 1–3), jawaban user dari skrip skenario berdasarkan nomor langkah, data OSM dan cuaca disimpan ke file, model dicatat di README, dan setiap run disimpan ke `outputs/`. |
| NFR-6 | Privasi | Inferensi LLM sepenuhnya lokal. Panggilan internet hanya ke OpenStreetMap (saat membuat data dan `geocode`) dan Open-Meteo (P1). Tidak ada API key. |
| NFR-7 | Kejujuran data | Setiap harga, sisa kamar, sisa kursi, jam buka, dan tag style diberi label "simulated" di data, output, dan laporan. |
| NFR-8 | Atribusi | README menyebut "© OpenStreetMap contributors, ODbL" dan Open-Meteo (CC-BY 4.0), serta mengikuti kebijakan pemakaian Nominatim. |
| NFR-9 | Bahasa | Kode, output, dan laporan memakai bahasa Inggris, sama dengan dokumen tugas. |
| NFR-10 | Transparansi | README dan laporan menyebut alat AI yang dipakai dalam pengerjaan (Rule 5). |

## Eksperimen dan kriteria penerimaan

S1 dijalankan di ketiga versi, dan output-nya dimasukkan ke bagian 8 laporan. Produk dianggap selesai kalau setiap klaim di laporan bisa ditunjukkan langsung dari kode atau output.

**Klaim di laporan dan cara membuktikannya**

| Klaim | Di mana | Cara membuktikan |
| --- | --- | --- |
| Booking mengurangi sisa kamar atau kursi | Q1 | `state_after` di output, sebelum dan sesudah booking |
| Version B tidak mengubah apa pun, meskipun mengklaim booking | Q2 | `claimed_booking: true` dan `state_after` tidak berubah |
| Agent pindah ke H2 setelah H1 gagal | Q3, Q5 | Jejak Version C di S1 |
| Agent menyusun ulang ketika user menolak | Q3 | Jejak Version C di S10 |
| Version A berhenti ketika booking gagal | Tabel, catatan (4) | Output Version A di S1 |
| Agent tidak pernah booking tanpa izin user | Q7 | Uji test\_approval.py dan semua jejak Version C; tidak ada `book_*` yang berhasil sebelum persetujuan langkah 7 |
| Agent memanggil `get_routes` lagi kalau jam mulai berubah | Q3 | Demo S4; kalau tidak dibuat, ubah kalimat Q3 jadi "could" |
| Budget guard menolak booking di atas budget | Q7 | Uji unit S3 |
| Pilihan rute yang lebih buruk tidak tertangkap | Q7 | Dijelaskan saja, tidak didemokan |

**Definition of done**

- [ ] Progress: langkah 4–9 di S1 jalan di ketiga versi, dan output-nya tersimpan.
- [ ] Final: alur 9 langkah di ketiga versi, S1–S12 dijalankan lewat `run_experiment.py`, hasilnya ada di `summary.csv`.
- [ ] Output dua variasi prompt Version B (dari Qwen) dan perbandingannya ada di laporan bagian 5.
- [ ] Uji unit S3 (`test_guard.py`) dan uji persetujuan (`test_approval.py`) lolos.
- [ ] Semua klaim di tabel atas terbukti, atau kalimatnya disesuaikan.
- [ ] README berisi cara menjalankan program, library, setup Ollama, atribusi data, dan deskripsi tiap versi.

## Deliverables dan struktur proyek

Ada tiga hal yang dikumpulkan: source code, video 5–8 menit, dan laporan 3–5 halaman. Struktur folder mengikuti template dosen, dengan beberapa file pendukung tambahan.

```
travel-planner/
├── environment.py              # data + tool bersama (A dan C)
├── data/                       # hotels.json, destinations.json, transport.json,
│                               # geocode_cache.json, weather/, bandung.graphml
├── scripts/build_osm_data.py   # sekali jalan: unduh graf + tempat dari OSM
├── agent/agent.py              # Version A
├── llm/llm_app.py, prompts.py  # Version B
├── agentic_ai/agentic_app.py, approval.py, schema.py   # Version C
├── common/                     # scenarios.py, user.py, budget.py, report.py, result.py, llm_options.py
├── tests/                      # test_guard.py (S3), test_approval.py, test_context.py
├── outputs/                    # hasil run, laporan checklist, summary.csv
├── run_experiment.py
├── requirements.txt, .env.example, .gitignore
└── README.md
```

**Susunan video (5–8 menit, semua anggota tampil)**

| Segmen | Isi | Durasi |
| --- | --- | --- |
| 1 | Masalah, alur 9 langkah, dan skenario S1 | 0:45 |
| 2 | Version A menjalankan S1 dan berhenti di hotel penuh | 1:15 |
| 3 | Version B dengan dua prompt; booking hanya diklaim | 1:15 |
| 4 | Version C menjalankan S1: persetujuan user, H1 gagal lalu H2, laporan checklist | 1:45 |
| 5 | Perbandingan: tabel, waktu jalan, dan kondisi environment setelah tiap versi | 1:00 |
| 6 | Kegagalan (Q7), S10 atau S11, dan kesimpulan | 1:00 |

Total sekitar 7 menit, menyisakan ruang di bawah batas 8 menit.

## Peran dan timeline

Template dosen menyarankan lima peran, sedangkan tim ini tiga orang, jadi lima peran itu digabung jadi tiga paket kerja. Daftar tugas lengkap, penanggung jawab, dan status ada di tracker pada blueprint. Laporan dan presentasi dikerjakan bersama, karena dosen bisa bertanya ke siapa saja tentang bagian mana saja.

| Paket | Gabungan peran dari template | Pekerjaan |
| --- | --- | --- |
| 1 | Agent Developer + sebagian Experimenter | `environment.py`, `common/budget.py`, data OSM (graf, destinasi, hotel, transport), Version A |
| 2 | LLM Developer + Experimenter | Version B, `common/` (skenario, jawaban user, laporan, format output), `run_experiment.py`, bagian 5 dan 8 laporan |
| 3 | Agentic AI Developer | Version C, izin user, budget guard (memakai common/budget.py dari paket 1), uji S3 (test\_guard.py) dan test\_approval.py, P1 cuaca |

**Jadwal** (presentasi progress Jumat, 18 Desember; presentasi final 4 Januari)

1. 14–17 Desember: `environment.py`, `common/user.py`, `common/report.py`, `common/budget.py`, dan langkah 4–9 di ketiga versi.
2. 18 Desember: presentasi progress.
3. 19–23 Desember: data OSM, tiket ke Bandung, dan transport lokal.
4. 21–26 Desember: langkah 1–3 dan data destinasi di ketiga versi.
5. 26–30 Desember: eksperimen S1–S12; P1 (cuaca, kalender, email) kalau waktunya cukup.
6. 28 Desember – 2 Januari: laporan, README, dan pembaruan dokumen tugas.
7. 2–3 Januari: rekam video.
8. 4 Januari: presentasi final.

Tanggal 25 Desember dan 1 Januari adalah hari libur.

## Risiko dan mitigasi

| Risiko | Dampak | Mitigasi |
| --- | --- | --- |
| Alur 9 langkah butuh lebih banyak panggilan LLM, jadi peluang salah langkah lebih besar | Demo Version C tidak bersih | Temperature 0, contoh balasan di system prompt, rekam beberapa run, simpan jejak run yang bersih; riwayat panjang ditangani lewat NUM\_CTX, pencatatan prompt\_eval\_count, dan pemangkasan riwayat (FR-C7) |
| Model 7B salah menghitung sisa budget | Booking di atas budget | Budget guard di controller (FR-C6) |
| LLM mencoba booking sebelum user setuju | Melanggar alur | Controller menolak `book_*` sebelum persetujuan langkah 7 (FR-C5) |
| Argumen tool tidak valid meskipun format JSON sudah dipaksa | Loop tersendat | Validasi Pydantic, error dikirim balik ke LLM (FR-C8) |
| Ollama belum berjalan atau model belum di-pull saat demo | Version B dan C tidak bisa jalan | Cek `ollama list` sebelum demo, siapkan output yang sudah tersimpan |
| Server OSM atau Open-Meteo tidak bisa diakses | Data atau cuaca gagal diambil | Data OSM diunduh sekali ke `data/`; hasil `geocode` dan cuaca disimpan ke cache |
| Inferensi lambat di laptop tanpa GPU | Video terlalu panjang | Rekam run lebih dulu lalu potong bagian menunggu; atau pakai laptop anggota yang punya GPU |
| Lingkup melebar (P1, fitur worksheet) | Final tidak selesai | P1 dikerjakan hanya setelah semua P0 selesai |
| Klaim di laporan tidak ada di kode | Gagal saat dosen meminta demo | Gunakan tabel klaim di bagian Eksperimen sebagai checklist |

## Pertanyaan terbuka

- [ ] Siapa mengerjakan paket 1, 2, dan 3? Isi di tracker blueprint.
- [ ] Budget S1 untuk final (sementara Rp1.000.000) ditetapkan setelah harga simulasi selesai dibuat, supaya skenario hotel penuh tetap terjadi.
- [ ] Cakupan perjalanan sudah cukup (satu traveler, satu hari tur, satu malam, tiket sekali jalan)?
- [ ] Model final `qwen2.5:7b` atau `qwen3:8b`? Uji keduanya di S1, lalu pilih yang paling konsisten.
- [ ] Laptop siapa yang dipakai untuk demo, dan berapa RAM/GPU-nya?
- [ ] Apakah tim tiga orang diterima, mengingat template mensyaratkan 4–5 orang?
- [ ] Apakah S4 (ganti jam mulai) dibuat, atau kalimat di Q3 disesuaikan?
- [ ] Kebijakan pemakaian Overpass API (dipakai osmnx) belum dicek. Cek dulu sebelum menjalankan `build_osm_data.py`.
