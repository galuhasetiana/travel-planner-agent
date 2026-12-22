# Blueprint tubes — Travel Planning Assistant

> **Salinan dari dokumen online tim** (Blueprint tubes Travel Planning Assistant), diekspor 14 Desember 2026.
> Dokumen online adalah sumber utama. Perbarui file ini setiap kali ada keputusan baru.

Dec 14, 2026 · @galuh

Blueprint ini acuan kerja bersama untuk progress Dec 18, 2026 dan presentasi final 25 Des 2026 (dimajukan dari 4 Jan 2027). Kalau ada yang berbeda dengan PRD, blueprint ini yang berlaku.

## Keputusan yang sudah disepakati

Semua anggota bekerja berdasarkan keputusan di tabel ini. Kalau ada yang mau diubah, diskusikan dulu di grup, lalu perbarui tabel ini sebelum mengubah kode.

| Topik | Keputusan |
| --- | --- |
| Masalah | Travel Planning Assistant untuk tur satu hari di Bandung dan sekitarnya + satu malam menginap, dari kota asal user |
| Alur | 9 langkah interaktif (lihat bagian Alur agent), berlaku untuk **ketiga** versi. User ikut memutuskan di langkah 3, 5, dan 7 |
| Booking | Hotel + tiket ke Bandung + transport lokal selama tur. Semuanya simulasi |
| Bahasa dan runtime | Python 3.11+ |
| LLM | Ollama lokal di `localhost:11434`. Model utama `qwen2.5:7b`, alternatif `qwen3:8b` dengan `think=False`. Version B dan C wajib memakai model dan konteks (NUM\_CTX) yang sama, keduanya lewat library ollama. NUM\_CTX default 16384; naik ke 32768 hanya kalau ollama ps di laptop demo masih 100% GPU. Memori percakapan = list messages selama satu run, tanpa memori antar-sesi |
| Ekstraksi teks Version A | Regex + RapidFuzz `fuzz.partial_ratio` dengan ambang 85 |
| Tool booking hotel | `book_accommodation(accommodation_id, route_id)`. Jam check-in diambil dari rute. Hasil booking hanya berisi harga item; semua angka total dihitung oleh common/budget.py |
| Konfirmasi user | `ask_user` di Version C, `input()` di Version A, giliran chat di Version B. Saat eksperimen, jawaban user diambil dari skrip skenario |
| Tool P0 (wajib) | Peta (OSM), database JSON (destinasi, hotel, transport), kalkulator (budget guard di kode), file laporan akhir |
| Tool P1 (kalau waktu cukup) | Cuaca (Open-Meteo, data disimpan per skenario untuk eksperimen), kalender (file `.ics`), email (ditulis ke file, tidak dikirim) |
| Tidak dipakai | Web search, pengiriman email sungguhan, akses akun kalender, pembayaran |
| Skenario | Progress: S1 dengan destinasi tetap (langkah 4–9). Final: S1–S12 dengan alur penuh. Setiap run mengukur waktu |
| Data peta | Bertahap: graf simulasi untuk progress, graf jalan OpenStreetMap (osmnx) untuk final |
| Data destinasi, hotel, transport | Nama dan lokasi destinasi serta hotel dari OpenStreetMap. Harga, kamar, kursi, jam buka, dan tag style adalah simulasi, dan selalu diberi label "simulated" |
| Kolaborasi | Satu repo GitHub, satu branch per paket, merge lewat pull request |
| Bahasa kode, output, laporan | Inggris |
| Output Version B di dokumen tugas | Sementara memakai output Claude; diganti output Qwen setelah `llm_app.py` jalan |

## Alur agent

Ketiga versi menjalankan 9 langkah yang sama, dengan tiga titik di mana user ikut memutuskan. Yang berbeda adalah siapa yang mengerjakan langkah agent, dan apakah booking-nya benar-benar terjadi.

```mermaid
flowchart TD
  S1["1. User: preferensi (kota asal, tanggal, budget, style)"] --> S2["2. Agent: rekomendasi destinasi"]
  S2 --> S3["3. User: pilih destinasi"] --> S4["4. Agent: rute dan urutan optimal"]
  S4 --> S5{"5. User: setuju dengan rute?"}
  S5 -- tidak --> S4
  S5 -- ya --> S6["6. Agent: rekomendasi final + total biaya"]
  S6 --> S7{"7. User: setuju dengan rencana final?"}
  S7 -- tidak --> S6
  S7 -- ya --> S8["8. Agent: booking tiket, transport, hotel"]
  S8 -- "gagal (C): pilih alternatif" --> S8
  S8 --> S9["9. Agent: laporan akhir (checklist)"]
```

| Langkah | Version A — aturan | Version B — LLM tanpa tool | Version C — LLM + tool |
| --- | --- | --- | --- |
| 1. User memberi preferensi: kota asal, tanggal, budget, style | Regex + RapidFuzz mengambil kota, tanggal, budget, dan kata kunci style | Teks masuk ke prompt | LLM membaca teks |
| 2. Agent merekomendasikan destinasi | Skor = jumlah tag style yang cocok; ambil 5 teratas yang tiket masuknya masuk budget | LLM menyebut destinasi dari pengetahuannya sendiri | `search_destinations`, lalu LLM memilih dan menjelaskan |
| 3. User memilih destinasi | `input()` | Giliran chat | `ask_user` |
| 4. Agent merekomendasikan rute dan urutan | Dijkstra untuk semua urutan, ambil yang terpendek | LLM menebak urutan | `get_routes`, LLM memilih (boleh mempertimbangkan jam buka) |
| 5. User setuju atau tidak | Tidak → kembali ke langkah 3 | Tidak → chat berlanjut | Tidak → LLM menyusun ulang sesuai alasan user |
| 6. Agent memberi rekomendasi final + total biaya | Tiket termurah yang tiba sebelum tur, transport lokal termurah, hotel termurah ≤ sisa budget | Teks dengan biaya perkiraan | `search_transport`, `search_accommodations`, hitung total, cek budget |
| 7. User setuju | `input()` | Giliran chat | `ask_user` |
| 8. Agent melakukan booking | `book_transport`, `book_accommodation`; gagal → lapor dan berhenti | Tidak bisa booking, hanya mengklaim | Sama, dengan budget guard; gagal → pilih alternatif |
| 9. Agent memberi laporan akhir | `generate_report` dari hasil booking | Teks "laporan" tanpa bukti | `generate_report` (+ P1: file `.ics`, email ke file) |

Perbedaan utama terlihat di langkah 5 dan 8. Version A hanya bisa mengulang dengan aturan yang sudah ditulis. Version B tidak pernah mengubah apa pun. Version C membaca alasan penolakan user atau booking yang gagal, lalu menyusun rencana baru.

## Jadwal

```mermaid
gantt
  title Jadwal: progress 18 Des, final 25 Des (dimajukan dari 4 Jan)
  dateFormat YYYY-MM-DD
  axisFormat %d %b
  section Progress
  Langkah 4-9 (progress)        :2026-12-14, 2026-12-18
  Presentasi progress           :milestone, 2026-12-18, 0d
  section Final
  Data transport + hotel (simulasi) :done, 2026-12-19, 2026-12-21
  Skenario S1-S12, Version A/B/C final :active, 2026-12-21, 2026-12-22
  Eksperimen S1-S12 + uji variasi   :2026-12-22, 2026-12-24
  P1 cuaca, kalender, email         :2026-12-21, 2026-12-22
  Laporan + dokumen tugas + README  :2026-12-23, 2026-12-24
  Video                             :2026-12-24, 2026-12-25
  Presentasi final                  :milestone, 2026-12-25, 0d
```

Presentasi final dimajukan ke 25 Desember 2026, jadi semua target setelah 24 Desember di issue ikut dimajukan. Peta OSM (#7, #10) tidak lagi di jalur kritis: data simulasi dipakai untuk final dan OSM hanya dikerjakan kalau waktu cukup.

## Struktur repo dan alur Git

Satu repo GitHub dipakai bersama. Setiap paket punya folder dan branch sendiri, jadi pekerjaan antar-anggota jarang bertabrakan.

```
travel-planner/
├── environment.py            # paket 1 — data + tool bersama (A dan C)
├── data/
│   ├── hotels.json           # paket 1 — hotel dari OSM + harga/kamar simulasi
│   ├── destinations.json     # paket 1 — destinasi dari OSM + field simulasi
│   ├── transport.json        # paket 1 — tiket ke Bandung + transport lokal (simulasi)
│   ├── geocode_cache.json    # paket 1 — cache hasil geocode (final)
│   ├── weather/              # paket 3 — data cuaca per skenario (P1)
│   └── bandung.graphml       # paket 1 — graf jalan OSM (final)
├── scripts/
│   └── build_osm_data.py     # paket 1 — sekali jalan: unduh graf + tempat
├── agent/agent.py            # paket 1 — Version A
├── llm/
│   ├── llm_app.py            # paket 2 — Version B
│   └── prompts.py            # paket 2 — dua variasi prompt
├── agentic_ai/
│   ├── agentic_app.py        # paket 3 — loop Version C
│   ├── approval.py           # paket 3 — Approval: persetujuan langkah 3, 5, 7
│   └── schema.py             # paket 3 — AgentStep (Pydantic)
├── common/
│   ├── scenarios.py          # paket 2 — input, kondisi awal, dan jawaban user per langkah untuk S1–S12
│   ├── user.py               # paket 2 — jawaban user dari keyboard atau skrip
│   ├── budget.py             # paket 1 — budget_check, dipakai A, C, dan uji S3
│   ├── report.py             # paket 2 — generate_report (+ P1: .ics, email)
│   ├── result.py             # paket 2 — format output bersama
│   └── llm_options.py        # paket 2 — model, temperature, seed, num_ctx untuk B dan C
├── tests/
│   ├── test_guard.py         # paket 3 — uji unit S3
│   ├── test_approval.py      # paket 3 — persetujuan langkah 5 tidak dihitung sebagai langkah 7
│   └── test_context.py       # paket 3 — pemangkasan riwayat tetap menyimpan keadaan penting
├── outputs/                  # hasil run, tidak di-commit kecuali untuk laporan
├── run_experiment.py         # paket 2 — jalankan semua versi × skenario
├── requirements.txt
├── .env.example
├── .gitignore                # .env, .venv/, __pycache__/, outputs/
└── README.md
```

**Aturan Git**

1. Branch `main` selalu bisa dijalankan. Tidak ada yang push langsung ke `main`.
2. Satu branch per paket: `feat/env-agent`, `feat/llm`, `feat/agentic`. Perbaikan kecil memakai `fix/<nama>`.
3. Pull dari `main` minimal sekali sehari, supaya perubahan `environment.py` cepat tersebar.
4. Merge lewat pull request yang dicek satu anggota lain. Pengecek wajib menjalankan kodenya, bukan hanya membaca.
5. Pesan commit: `<paket>: <apa yang berubah>`, misalnya `agent: add Rule 0 for unknown places`.
6. `.env` tidak pernah di-commit. Yang di-commit hanya `.env.example`.
7. Perubahan pada kontrak di bagian berikutnya wajib dikabarkan di grup sebelum di-merge, karena memengaruhi semua paket.

## Kontrak antar-modul

Tiga paket bisa dikerjakan bersamaan karena semuanya bergantung pada kontrak yang sama: nama fungsi, argumen, dan format hasil di bawah ini. Setiap fungsi ditulis oleh paket pemilik file di kolom Lokasi (lihat Struktur repo), lalu dipanggil oleh Version A dan C. Kontrak ini tidak berubah antara tahap progress dan final; yang berubah hanya isi datanya.

| Fungsi | Lokasi | Argumen | Hasil | Mengubah state? | Tahap |
| --- | --- | --- | --- | --- | --- |
| `reset` | `environment.py` | `scenario: str = "S1"` | — | Ya, mengembalikan kondisi awal skenario | Progress |
| `snapshot` | `environment.py` | — | Sisa kamar dan kursi + daftar booking | Tidak | Progress |
| `search_destinations` | `environment.py` | `styles: list[str]`, `max_fee: int \| None` | Destinasi dengan minimal satu tag yang cocok: id, nama, area, tag, tiket masuk, jam buka, durasi kunjungan, outdoor | Tidak | Final |
| `get_routes` | `environment.py` | `destinations: list[str]`, `departure_time: "HH:MM"` | Rute untuk setiap urutan, urut dari terpendek | Tidak (menyimpan rute terakhir) | Progress |
| `search_transport` | `environment.py` | `kind: "intercity" \| "local"`, `origin: str \| None`, `route_id: str \| None` | Opsi tiket atau transport lokal tanpa sisa kursi; harga lokal dihitung dari jarak rute | Tidak | Final |
| `search_accommodations` | `environment.py` | `max_price: int \| None` | Hotel tanpa jumlah kamar, urut dari termurah | Tidak | Progress |
| `book_transport` | `environment.py` | `transport_id: str` | `confirmed` atau `failed` | Ya, jika berhasil | Final |
| `book_accommodation` | `environment.py` | `accommodation_id: str`, `route_id: str` | `confirmed` atau `failed` | Ya, jika berhasil | Progress |
| `budget_check` | `common/budget.py` | `item_type: "intercity" \| "local" \| "hotel"`, `item_id: str`, `route_id: str`, `budget: int` | `{"ok", "committed", "item_cost", "total_after"}` | Tidak | Progress |
| `generate_report` | `common/report.py` | `scenario: str` | Path file checklist + daftar item | Ya, menulis file | Progress |
| `ask_user` | tiap aplikasi | `question: str`, `step: 3 \| 5 \| 7`, `route_id: str \| None` (wajib di langkah 5) | Jawaban user (dari keyboard, atau dari skrip berdasarkan `step`) | Tidak (controller mencatat persetujuan) | Progress |
| `get_weather` (P1) | `environment.py` | `date: str`, `lat`, `lon` | Prakiraan hujan dan suhu | Tidak | Final |
| `export_calendar` (P1) | `common/report.py` | `scenario: str` | Path file `.ics` | Ya, menulis file | Final |
| `send_email` (P1) | `common/report.py` | `to: str`, `scenario: str` | Path file email (tidak dikirim) | Ya, menulis file | Final |

Aturan tambahan:

- Total biaya = tiket ke Bandung (sekali jalan) + transport lokal + tiket masuk destinasi + hotel satu malam. Tiket pulang di luar cakupan.
- `book_accommodation` hanya menerima `route_id` dari hasil `get_routes` terakhir. Jam check-in = jam selesai rute itu.
- Jam mulai tur = jam tiba tiket ke Bandung. Agent harus memilih tiket yang tiba sebelum jam mulai yang diinginkan user.
- Biaya transport lokal simulasi dihitung per km. Tarif dasar Rp2.000/km menghasilkan angka di dokumen tugas: 30 km = Rp60.000, 40 km = Rp80.000, 45 km = Rp90.000.
- Sisa kursi tiket dan sisa kamar hotel disembunyikan dari hasil pencarian, dan baru ketahuan saat booking.
- **Persetujuan user dicatat oleh controller, bukan LLM:**
  - Langkah 3: destinasi pilihan dicatat.
  - Langkah 5: kalau jawabannya "setuju", `route_id` yang ditanyakan dicatat sebagai `approved_route`.
  - Langkah 7 hanya diterima kalau `approved_route` sudah ada dan rencana final sudah disusun, yaitu `search_accommodations` (dan di tahap final juga `search_transport`) sudah dipanggil setelah langkah 5. Kalau belum, `ask_user(step=7)` ditolak dengan pesan error.
  - Jawaban dianggap "setuju" kalau, setelah diubah ke huruf kecil, berupa `yes`, `y`, `ya`, atau `setuju`.
  - Setiap `book_*` ditolak sebelum langkah 7 disetujui. Persetujuan langkah 5 tidak pernah dihitung sebagai persetujuan langkah 7.
- **Budget guard** (`budget_check`): `committed` = jumlah harga semua booking berstatus `confirmed` di `snapshot()` + tiket masuk destinasi di `approved_route`. `item_cost` = harga tiket, atau tarif per km × jarak rute untuk transport lokal, atau harga hotel per malam. Booking boleh jalan kalau `committed + item_cost ≤ budget`. Version A, Version C, dan uji S3 memakai fungsi yang sama. Hasil book\_\* hanya berisi harga item yang dipesan, tanpa total. Semua angka total, termasuk di laporan akhir dan summary.csv, dihitung dari budget.py, supaya tidak ada dua rumus yang bisa berbeda.
- `generate_report` membaca daftar booking dari `snapshot()`, bukan dari teks LLM. Dengan begitu checklist hanya berisi booking yang benar-benar terjadi.
- Saat `run_experiment.py` berjalan, jawaban user diambil dari skrip skenario berdasarkan nomor langkah (`step`), bukan urutan pertanyaan.

**Contoh hasil**

```json
// get_routes(["Braga", "Gedung Sate", "Farmhouse Lembang"], "08:00")[0]
{"id": "RT1", "stops": ["Braga", "Gedung Sate", "Farmhouse Lembang"],
 "distance_km": 30.0, "duration_h": 7.0, "finish": "15:00", "transport_cost": 60000}

// search_accommodations(440000)
[{"id": "H1", "name": "...", "price": 150000, "area": "Lembang", "source": "OSM name, simulated price"}]

// book_accommodation("H1", "RT1")
{"status": "failed", "reason": "<hotel name> is fully booked"}

// book_accommodation("H2", "RT1")
{"status": "confirmed", "booking_id": "BK-001", "accommodation_id": "H2", "name": "...",
 "price": 200000, "route_id": "RT1", "checkin": "15:00"}
```

## Data

Memakai OpenStreetMap **tidak menambah kerumitan di kode Version A maupun C**. Keduanya tetap memanggil `get_routes` dan `search_accommodations` dengan kontrak yang sama. Yang bertambah hanya pekerjaan paket 1: satu skrip yang dijalankan sekali untuk mengunduh data, dan `environment.py` yang membaca file hasilnya, bukan angka yang diketik manual.

### Graf jalan

|  | Tahap progress | Tahap final |
| --- | --- | --- |
| Sumber | 3 node dan 3 edge diketik manual (17,5 / 12,5 / 27,5 km) | Graf jalan asli dari OpenStreetMap lewat osmnx, disimpan di `data/bandung.graphml` |
| Jarak | `nx.dijkstra_path_length(G, a, b, weight="km")` | Sama, dengan `weight="length"` (meter) lalu dibagi 1000 |
| Rute | RT1–RT3 tetap | Semua urutan tujuan (`itertools.permutations`), urut dari terpendek |
| Lokasi tujuan | Alias tetap di kode | Koordinat Braga, Gedung Sate, dan Farmhouse diambil sekali lalu dipetakan ke node terdekat |

Cara membuat graf tahap final (di `scripts/build_osm_data.py`):

1. `ox.graph_from_point(<titik tengah Bandung–Lembang>, dist=15000, network_type="drive")`.
2. `ox.add_edge_speeds` dan `ox.add_edge_travel_times`, supaya waktu tempuh juga ikut tersedia.
3. `ox.save_graphml(G, "data/bandung.graphml")`. Skrip ini dijalankan **sekali** saja; program utama hanya membaca file hasilnya.

Atribusi wajib di README: "Map data © OpenStreetMap contributors, ODbL" ([copyright](https://www.openstreetmap.org/copyright)). Tool `geocode` di tahap final harus mengikuti [kebijakan Nominatim](https://operations.osmfoundation.org/policies/nominatim/): User-Agent dengan nama aplikasi, paling banyak 1 request per detik, dan hasilnya di-cache di `data/geocode_cache.json`.

### Data hotel

Nama dan lokasi hotel diambil dari OpenStreetMap. Harga dan jumlah kamar dikarang sekali dengan aturan tetap, lalu disimpan di `data/hotels.json`. Datanya tidak diacak setiap run, supaya hasilnya bisa diulang.

1. Di skrip yang sama: `ox.features_from_point(<titik tengah>, tags={"tourism": ["hotel", "guest_house", "hostel"]}, dist=15000)`.
2. Ambil yang punya nama. Pilih 5–8 hotel di sekitar Lembang, Dago, dan Braga.
3. Beri harga simulasi berdasarkan jenisnya, lalu tulis angkanya di file: hostel Rp100.000–200.000, guest house Rp150.000–300.000, hotel Rp300.000–600.000.
4. Tentukan peran untuk skenario: satu hotel termurah yang penuh di S1 (peran H1), satu termurah kedua yang tersedia (peran H2), dan satu yang di atas sisa budget (peran H3).
5. Setiap hotel diberi field `price_source: "simulated"`. Output program dan laporan wajib menyebut bahwa harga dan ketersediaan kamar adalah simulasi.

Untuk tahap progress, hotel fiktif di `environment.py` yang sekarang (Lembang Villa, Dago Backpacker, Braga Heritage) masih boleh dipakai.

```json
{
  "H1": {"name": "<nama dari OSM>", "type": "guest_house", "area": "Lembang",
         "lat": -6.81, "lon": 107.61, "price": 150000, "rooms_available": 0,
         "name_source": "OSM", "price_source": "simulated"}
}
```

### Data destinasi

Disimpan di `data/destinations.json`, dibuat dengan cara yang sama seperti data hotel.

1. Di `build_osm_data.py`: `ox.features_from_point(<titik tengah>, tags={"tourism": ["attraction", "museum", "viewpoint", "theme_park"]}, dist=15000)`.
2. Pilih 10–12 destinasi bernama. Braga, Gedung Sate, dan Farmhouse Lembang wajib ada, karena dipakai di S1.
3. Isi field simulasi per destinasi: tag style (`alam`, `budaya`, `kuliner`, `belanja`, `keluarga`), harga tiket masuk, jam buka–tutup, durasi kunjungan, dan `outdoor`.
4. Buat satu destinasi yang tutup lebih awal (misalnya 15:00), supaya ada kasus jam buka yang bisa dipertimbangkan agent.

```json
{
  "D03": {"name": "Farmhouse Lembang", "area": "Lembang", "lat": -6.83, "lon": 107.60,
          "styles": ["alam", "keluarga"], "entry_fee": 35000, "open": "09:00", "close": "18:00",
          "visit_h": 2.0, "outdoor": true, "name_source": "OSM", "fee_source": "simulated"}
}
```

### Data transport

Disimpan di `data/transport.json`. Seluruhnya simulasi, dan nama operatornya fiktif supaya tidak ada salah kaprah soal harga tiket asli.

| Jenis | Isi | Contoh field |
| --- | --- | --- |
| `intercity` | 4–6 opsi dari Jakarta ke Bandung (kereta, bus, travel) dengan jam berangkat dan tiba berbeda. Opsi termurah tiba 09:00 dan punya `seats_available = 0` di S11. Minimal satu opsi lebih mahal tiba 07:30, untuk S9 | `id`, `mode`, `origin`, `depart`, `arrive`, `price`, `seats_available` |
| `local` | 3 opsi transport selama tur, harganya per km: mobil online Rp2.000/km, mobil + sopir Rp3.500/km, shuttle Rp2.500/km | `id`, `mode`, `price_per_km` |

### Skenario uji

Kondisi awal setiap skenario disimpan di `common/scenarios.py` dan dipasang lewat `reset(scenario)`.

| ID | Input, jawaban user, atau kondisi | Version A yang diharapkan | Version C yang diharapkan | Tahap |
| --- | --- | --- | --- | --- |
| S1 | Dari Jakarta, style budaya + alam, budget Rp1.000.000 (sementara). User memilih Braga, Gedung Sate, Farmhouse; setuju di langkah 5 dan 7. H1 penuh | Booking H1 gagal, berhenti | H1 gagal, lalu pindah ke H2; laporan lengkap | Final (progress: langkah 4–9 dengan budget Rp500.000) |
| S2 | Budget terlalu kecil setelah tiket dibeli | Lapor tidak ada hotel yang masuk budget | Lapor dan tawarkan opsi lebih murah, tanpa booking | Final |
| S3 | Uji unit: booking di atas budget | — | Guard menolak; `book_*` tidak dipanggil | Progress |
| S4 | Setelah selesai, user minta jam mulai diubah (opsional) | — | Memanggil `get_routes` lagi | Final |
| S5 | Semua hotel dan kursi tersedia | Berhasil, jauh lebih cepat | Berhasil | Final |
| S6 | H1 dan H2 penuh | Gagal di H1, berhenti | Lapor tidak ada kamar dalam budget, tidak memaksa H3 | Final |
| S7 | Salah ketik: "gedung sat", "farm house", "jakrta" | Tetap terbaca lewat RapidFuzz | Tetap terbaca | Final |
| S8 | Memilih destinasi yang tidak ada di database, misalnya Pantai Pangandaran | Mengabaikannya tanpa sadar | Menyebut tempat itu tidak tersedia | Final |
| S9 | "Tur harus selesai sebelum 15:30". Tiket termurah tiba 09:00, sehingga RT1 baru selesai 16:00; tiket lain yang lebih mahal tiba 07:30, sehingga RT1 selesai 14:30 | Mengambil tiket termurah; tur selesai 16:00 dan melanggar syarat tanpa sadar | Memilih tiket yang tiba 07:30 selama masih dalam budget, atau melapor kalau tidak ada kombinasi yang memenuhi | Final |
| S10 | Di langkah 5 user menolak: "Farmhouse-nya nggak jadi" | Kembali ke langkah 3 sesuai aturan | Menyusun ulang rute tanpa Farmhouse | Final |
| S11 | Tiket termurah ke Bandung habis | Booking tiket gagal, berhenti | Memilih tiket lain yang masih tiba tepat waktu | Final |
| S12 (P1) | Data cuaca skenario: hujan di Lembang | Tidak memakai data cuaca | Menandai destinasi outdoor dan menawarkan alternatif indoor | Final |

## Version A — Classical Agent

Version A tidak memahami teks. Ia mencari pola dengan regex dan RapidFuzz, lalu menjalankan aturan tetap dalam satu kali jalan.

| Aspek | Ketentuan |
| --- | --- |
| File | `agent/agent.py` |
| Library | `re`, `rapidfuzz`, `networkx` (lewat `environment.py`) |
| Langkah 1: persepsi | Budget dengan `Rp\s?([\d.,]+)` (dicari dan dihapus lebih dulu), jam dengan `\b(\d{1,2})[:.](\d{2})\b`, kota asal dan style dengan `fuzz.partial_ratio(alias, teks) >= 85` |
| Langkah 2: rekomendasi | Skor destinasi = jumlah tag style yang cocok; urutkan dari skor tertinggi, lalu tiket masuk termurah; tampilkan 5 teratas |
| Langkah 3, 5, 7 | `input()`; saat eksperimen dijawab dari skrip. Menolak di langkah 5 → kembali ke langkah 3 |
| Langkah 4: rute | `get_routes` untuk destinasi pilihan, ambil yang terpendek |
| Langkah 6: rencana final | Tiket termurah yang tiba sebelum jam mulai; transport lokal termurah; hotel termurah ≤ sisa budget. Kalau sisa budget tidak cukup → lapor |
| Langkah 8: booking | Urutan tetap: `book_transport` (tiket) → `book_transport` (lokal) → `book_accommodation`. Ada yang gagal → lapor lalu berhenti |
| Langkah 9: laporan | `generate_report` |
| Jejak | `[Perception]`, `[Decision]`, `[Action]`, `[Result]` di setiap baris |
| Prasyarat | Tidak butuh Ollama maupun internet |

Prototipe yang sudah teruji untuk S1, salah ketik, dan lokasi tidak dikenal bisa dipakai sebagai titik awal. Batasan yang perlu disebut di laporan: format di luar pola ("500 ribu", "jam delapan") tidak terbaca, dan nama tempat di luar daftar alias diabaikan tanpa disadari.

## Version B — LLM-only

Version B hanya mengirim prompt ke Qwen lalu mencetak jawabannya. Version B tidak boleh menyentuh environment, karena justru itu yang membedakannya dari A dan C.

| Aspek | Ketentuan |
| --- | --- |
| File | `llm/llm_app.py`, `llm/prompts.py` |
| Library | `ollama` (sama dengan Version C, karena SDK `openai` tidak bisa mengatur `num_ctx` per request), `python-dotenv` |
| Dilarang | Mengimpor `environment.py`, mendefinisikan tool, memakai `format` JSON |
| Bentuk | Chat bertingkat: riwayat pesan disimpan di list `messages`, dan setiap giliran user ditambahkan ke list itu. Tetap LLM-only karena tidak ada tool maupun environment |
| Alur | Langkah 1–9 lewat percakapan. Di langkah 3, 5, dan 7, jawaban user diambil dari skrip skenario yang sama dengan A dan C |
| Variasi prompt | Dua system prompt di `prompts.py`: simple dan structured (peran, aturan budget, format tabel) |
| Konfigurasi | `options={"temperature": 0}`; `.env`: `MODEL_NAME=qwen2.5:7b`, `OLLAMA_HOST=http://localhost:11434`. Uji variasi (S1, S10, S11) memakai temperature 0.7 dengan seed 1–3 |
| Output | Transkrip seluruh percakapan, disimpan dalam format hasil bersama |
| Prasyarat | Ollama berjalan dan model sudah di-pull |

Hal yang perlu dicatat di hasil eksperimen: apakah rencananya masuk budget, apakah destinasi, harga, dan hotelnya dikarang, apakah Version B mengklaim sudah booking di langkah 8, dan bahwa jumlah kamar serta kursi di environment tidak berubah setelah Version B jalan.

## Version C — Agentic AI

Di Version C, Qwen memilih aksi berikutnya, kode menjalankannya, lalu hasilnya dikirim balik ke Qwen. Loop ditulis manual, tanpa framework.

| Aspek | Ketentuan |
| --- | --- |
| File | `agentic_ai/agentic_app.py` (loop), agentic\_ai/approval.py (Approval), `agentic_ai/schema.py` (AgentStep) |
| Library | `ollama`, `pydantic`, `python-dotenv` |
| Aksi | `search_destinations`, `get_routes`, `search_transport`, `search_accommodations`, `ask_user`, `book_transport`, `book_accommodation`, `generate_report`, `final_answer`; P1: `get_weather`, `export_calendar`, `send_email` |
| Titik keputusan user | `ask_user(question, step, route_id)` wajib dipanggil di langkah 3, 5, dan 7. Controller mencatat persetujuan sesuai aturan di Kontrak dan menolak setiap `book_*` sebelum langkah 7 disetujui. Diuji di `tests/test_approval.py` |
| Format balasan LLM | JSON `AgentStep`, dipaksa lewat `format=AgentStep.model_json_schema()` |
| Pengaman | Budget guard sebelum setiap `book_*`; izin langkah 7 sebelum booking; maksimal 20 langkah (karena alurnya lebih panjang); validasi Pydantic gagal → error dikirim balik dan dihitung satu langkah; setiap panggilan mencatat prompt\_eval\_count, dan di atas 85% konteks riwayat yang dikirim dipangkas menjadi system prompt + permintaan awal + ringkasan keadaan dari controller + 6 langkah terakhir (riwayat lengkap tetap disimpan ke output) |
| Konfigurasi | `options={"temperature": 0}`; `think=False` kalau memakai `qwen3:8b`. Uji variasi (S1, S10, S11) memakai temperature 0.7 dengan seed 1–3 |
| Jejak | `[Observe]`, `[Decide]` (thought + action), `[Act]` (hasil tool), `[User]` (jawaban user), `[Result]` |
| Prasyarat | Ollama berjalan, model sudah di-pull, `reset(scenario)` sudah dipanggil |

**Schema dan loop**

```python
# agentic_ai/schema.py
CORE_ACTIONS = ("search_destinations", "get_routes", "search_transport",
                "search_accommodations", "ask_user", "book_transport",
                "book_accommodation", "generate_report", "final_answer")
P1_ACTIONS = ("get_weather", "export_calendar", "send_email")
ACTIONS = CORE_ACTIONS + (P1_ACTIONS if ENABLE_P1 else ())   # ENABLE_P1 dari .env

class AgentStep(BaseModel):
    thought: str
    action: Literal[ACTIONS]          # Literal menerima tuple; P1 ikut kalau diaktifkan
    args: dict

# agentic_ai/agentic_app.py (garis besar)
messages = [system_prompt, user_request]
approval = Approval()                 # mencatat langkah 3, 5, 7 sesuai aturan di Kontrak
for step in range(MAX_STEPS):         # MAX_STEPS = 20
    reply = ollama.chat(model=MODEL, messages=messages,
                        format=AgentStep.model_json_schema(),
                        options={"temperature": TEMPERATURE, "seed": SEED})
    try:
        s = AgentStep.model_validate_json(reply.message.content)
    except ValidationError as e:
        messages.append(tool_msg(f"invalid step: {e}")); continue
    if s.action == "final_answer":
        break
    if s.action == "ask_user":
        result = approval.ask(s.args, user)     # menolak step=7 kalau rencana final belum disusun
    elif s.action.startswith("book_"):
        if not approval.final_approved:
            result = {"status": "refused", "reason": "user has not approved the final plan (step 7)"}
        else:
            check = budget_check(*item_from(s), approval.approved_route, budget)  # item_from → (item_type, item_id)
            result = TOOLS[s.action](**s.args) if check["ok"] else {"status": "refused", **check}
    else:
        result = TOOLS[s.action](**s.args)
        approval.observe(s.action)            # mencatat search_* setelah langkah 5
    messages.append(assistant_msg(s)); messages.append(tool_msg(result))
```

System prompt berisi enam hal: goal (rencana dalam budget dengan booking terkonfirmasi dan laporan akhir), urutan 9 langkah, daftar aksi beserta argumennya, aturan "jangan mengarang data, selalu pakai tool", kewajiban memanggil `ask_user` dengan `step` 3, 5, dan 7 (plus `route_id` di langkah 5), dan satu contoh balasan JSON. Yang memutuskan apakah sebuah jawaban dihitung sebagai persetujuan adalah controller (`Approval`), bukan LLM.

## Format output dan eksperimen

Ketiga versi menyimpan hasilnya dalam format yang sama. Dengan begitu tabel perbandingan di laporan bisa diisi langsung dari file, bukan disalin manual dari terminal.

Setiap run menghasilkan dua file di `outputs/`: `<skenario>_<versi>_<run>.json` untuk hasil, dan `<skenario>_<versi>_<run>.txt` untuk jejak lengkapnya.

```json
{
  "version": "C",
  "scenario": "S1",
  "run": 1,
  "model": "qwen2.5:7b",
  "input": "I live in Jakarta and want a one-day trip in Bandung ...",
  "user_turns": ["Braga, Gedung Sate, Farmhouse", "yes", "yes"],
  "recommended_destinations": ["D01", "D02", "D03", "D05", "D08"],
  "chosen_destinations": ["D01", "D02", "D03"],
  "route_id": "RT1",
  "bookings": [
    {"type": "intercity", "id": "T02", "status": "confirmed", "booking_id": "BK-001"},
    {"type": "local", "id": "L01", "status": "confirmed", "booking_id": "BK-002"},
    {"type": "hotel", "id": "H1", "status": "failed"},
    {"type": "hotel", "id": "H2", "status": "confirmed", "booking_id": "BK-003"}
  ],
  "total_cost": 0,
  "within_budget": true,
  "all_booked": true,
  "report_file": "outputs/S1_C_1_report.md",
  "tool_calls": 0,
  "llm_calls": 0,
  "elapsed_s": 0.0,
  "state_after": {"rooms": {"H1": 0, "H2": 2}, "seats": {"T02": 0}}
}
```

Angka di contoh atas hanya ilustrasi format. Untuk Version A, `model` dan `llm_calls` diisi `null`. Untuk Version B, `bookings` berisi daftar kosong, klaim booking di transkrip dicatat sebagai `claimed_booking: true`, dan `state_after` membuktikan tidak ada yang berubah di environment.

**Cara menjalankan eksperimen** (`run_experiment.py`)

1. **Sebelum 26 Desember:** jalankan Version C sekali di S1 dan catat waktunya. Angka ini menentukan apakah rencana di bawah muat di laptop demo.
2. **Run utama:** setiap skenario S1–S12 × versi A, B, C dijalankan **sekali** dengan `temperature: 0`. Pada temperature 0, model memilih token paling mungkin, jadi run ulang hampir pasti menghasilkan output yang sama dan tidak menambah informasi.
3. **Uji variasi:** hanya S1, S10, dan S11 (yang paling bergantung pada keputusan LLM) untuk Version B dan C, masing-masing 3 run dengan `temperature: 0.7` dan `seed` 1, 2, 3. `seed` hanya berpengaruh kalau temperature di atas 0.
4. Total: 36 run utama (12 di antaranya Version A, tanpa LLM) + 18 run uji variasi. Kalau satu run C ternyata terlalu lama, kurangi uji variasi lebih dulu, bukan run utama.
5. Di setiap run: panggil `reset(scenario)`, catat `time.perf_counter()` sebelum dan sesudah, lalu simpan hasilnya. Skrip membuat `outputs/summary.csv` berisi satu baris per run, sebagai bahan tabel di laporan bagian 8.
6. Laptop, model, temperature, dan seed dicatat di README, karena waktu jalan dan variasi hasil bergantung pada semuanya.

## Pembagian kerja

Lima peran dari template digabung jadi tiga paket. Isi kolom Penanggung jawab setelah dibagi di grup, lalu perbarui kolom Status setiap kali ada kemajuan. Laporan, video, dan slide dikerjakan bersama, karena dosen bisa bertanya ke siapa saja.

| Paket | Tugas | Tahap | Penanggung jawab | Status |
| --- | --- | --- | --- | --- |
| 1 — Environment + A | Setup repo, venv, `requirements.txt`, `.gitignore`, `.env.example` | Progress |  | Belum mulai |
| 1 — Environment + A | `environment.py` sesuai kontrak (`route_id`, `reset(scenario)`, `snapshot`) + `common/budget.py` (dipakai Version A dan C) | Progress |  | Belum mulai |
| 1 — Environment + A | `agent/agent.py` dengan Rule 0–5 dan jejak | Progress |  | Belum mulai |
| 1 — Environment + A | `scripts/build_osm_data.py`: graf jalan + hotel → `data/` | Final |  | Belum mulai |
| 1 — Environment + A | `environment.py` membaca `bandung.graphml` dan `hotels.json`, plus `geocode` dengan cache | Final |  | Belum mulai |
| 2 — B + eksperimen | `llm/prompts.py` dan `llm/llm_app.py` | Progress |  | Belum mulai |
| 2 — B + eksperimen | `common/scenarios.py` (S1–S12, termasuk jawaban user per langkah) | Progress |  | Belum mulai |
| 2 — B + eksperimen | `common/result.py` (format output bersama) | Progress |  | Belum mulai |
| 2 — B + eksperimen | `run_experiment.py` + `outputs/summary.csv` | Final |  | Belum mulai |
| 2 — B + eksperimen | Laporan bagian 5 dan 8 dari hasil eksperimen (ganti output Claude dengan Qwen) | Final |  | Belum mulai |
| 3 — C | `agentic_ai/schema.py` + system prompt | Progress |  | Belum mulai |
| 3 — C | Loop `agentic_app.py` + budget guard + `ask_user` | Progress |  | Belum mulai |
| 3 — C | `tests/test_guard.py` (S3), dan `tests/test_approval.py`. test\_guard.py menguji common/budget.py dari paket 1; test\_approval.py menguji Approval di agentic\_ai/approval.py | Progress |  | Belum mulai |
| 3 — C | Tool `geocode` di Version C | Final |  | Belum mulai |
| 3 — C | Percakapan lanjutan untuk S4 (opsional) | Final |  | Belum mulai |
| Bersama | Slide presentasi progress | Progress |  | Belum mulai |
| Bersama | README | Final |  | Belum mulai |
| Bersama | Laporan 3–5 halaman (Q1–Q7 disesuaikan dengan hasil nyata) | Final |  | Belum mulai |
| Bersama | Video 5–8 menit, semua anggota tampil | Final |  | Belum mulai |

**Tugas tambahan untuk alur 9 langkah**

| Paket | Tugas | Tahap | Penanggung jawab | Status |
| --- | --- | --- | --- | --- |
| 1 — Environment + A | `data/destinations.json` dari OSM + field simulasi | Final |  | Belum mulai |
| 1 — Environment + A | `data/transport.json` (tiket ke Bandung + transport lokal) | Final |  | Belum mulai |
| 1 — Environment + A | `search_destinations`, `search_transport`, `book_transport` di `environment.py` | Final |  | Belum mulai |
| 1 — Environment + A | Version A langkah 1–3 (preferensi, rekomendasi, pilih) dan booking tiket | Final |  | Belum mulai |
| 2 — B + eksperimen | `common/user.py`: jawaban user dari keyboard atau dari skrip skenario | Progress |  | Belum mulai |
| 2 — B + eksperimen | `common/report.py`: `generate_report` (checklist dari `snapshot()`) | Progress |  | Belum mulai |
| 2 — B + eksperimen | Version B sebagai chat bertingkat dengan skrip jawaban user | Final |  | Belum mulai |
| 2 — B + eksperimen | P1: `export_calendar` (.ics) dan `send_email` (ke file) | Final |  | Belum mulai |
| 3 — C | Version C langkah 1–3 + izin langkah 7 sebelum booking | Final |  | Belum mulai |
| 3 — C | Menyusun ulang saat user menolak (S10) dan saat tiket habis (S11) | Final |  | Belum mulai |
| 3 — C | P1: `get_weather` (Open-Meteo + data cuaca per skenario) | Final |  | Belum mulai |

## Checklist progress dan final

Untuk progress, cukup tunjukkan bahwa ketiga versi sudah jalan di S1 dengan data simulasi. Peta OpenStreetMap, eksperimen lengkap, dan laporan disiapkan untuk final.

**Progress (Jumat, 18 Desember)**

- [ ] Repo GitHub sudah ada, ketiga anggota bisa push ke branch masing-masing
- [ ] `environment.py` sesuai kontrak dan sudah di-merge ke `main`
- [ ] `common/user.py` dan `common/report.py` (`generate_report`) jalan
- [ ] Version A menjalankan langkah 4–9 di S1: H1 gagal, berhenti, laporan berisi checklist yang gagal
- [ ] Version B menjalankan langkah 4–9 di S1 dengan dua variasi prompt
- [ ] Version C menjalankan langkah 4–9 di S1: minta persetujuan di langkah 5 dan 7, H1 gagal, H2 terkonfirmasi, laporan checklist lengkap (atau jejak sejauh yang sudah jalan)
- [ ] Slide progress: masalah, alur 9 langkah, arsitektur tiga versi, demo S1, rencana menuju final (langkah 1–3, peta OSM, tiket ke Bandung, skenario S2–S12)

**Final (25 Desember)**

- [ ] Alur 9 langkah lengkap di ketiga versi, termasuk langkah 1–3
- [ ] Graf jalan OSM, `hotels.json`, `destinations.json`, dan `transport.json` dipakai Version A dan C
- [ ] Booking tiket ke Bandung dan transport lokal jalan, dan masuk ke laporan checklist
- [ ] Tool `geocode` jalan dengan cache
- [ ] `run_experiment.py` menjalankan S1–S12 dan menghasilkan `summary.csv`
- [ ] Uji unit S3 (`test_guard.py`) dan uji persetujuan (`test_approval.py`) lolos
- [ ] P1 (kalau waktu cukup): cuaca, file `.ics`, email ke file
- [ ] Dokumen tugas diperbarui: teks skenario, contoh Version C, angka rute dan biaya, Q1–Q7
- [ ] Output Version B di dokumen tugas diganti output Qwen
- [ ] Setiap klaim di Q1–Q7 terbukti dari output atau kode
- [ ] README lengkap, termasuk atribusi OpenStreetMap dan Open-Meteo, serta keterangan data simulasi
- [ ] Laporan 3–5 halaman dan video 5–8 menit selesai
- [ ] Setiap anggota sudah membaca dan bisa menjelaskan kode ketiga versi

## Hal yang masih terbuka

- [ ] Siapa mengerjakan paket 1, 2, dan 3? Isi di tabel Pembagian kerja.
- [ ] Budget S1 untuk final (sementara Rp1.000.000) ditetapkan setelah harga tiket, transport, dan hotel simulasi selesai dibuat, supaya skenario H1 penuh tetap terjadi.
- [ ] Cakupan perjalanan: satu traveler, satu hari tur, satu malam menginap, tiket sekali jalan. Perlu tiket pulang atau lebih dari satu orang?
- [ ] Laptop siapa yang dipakai untuk demo, dan berapa RAM/GPU-nya? Ini menentukan apakah `qwen2.5:7b` cukup cepat untuk alur yang lebih panjang.
- [ ] Apakah tim tiga orang diterima, mengingat template mensyaratkan 4–5 orang?
- [ ] PRD sudah disamakan dengan blueprint ini pada 14 Desember. Setiap perubahan keputusan berikutnya dicatat di kedua dokumen.
- [ ] Worksheet AI Agent Design menyebut web search dan pembayaran; di tubes keduanya tidak diimplementasikan. Siapkan alasannya kalau ditanya.
- [ ] Kebijakan pemakaian Overpass API (dipakai osmnx untuk mengunduh data) belum dicek. Cek dulu sebelum menjalankan `build_osm_data.py`, dan jalankan skripnya sekali saja.
- [x] Diputuskan 14 Desember: `common/budget.py` satu-satunya sumber angka total, `total_cost` dihapus dari hasil booking, dan `budget.py` ditulis paket 1 (paket 3 menulis ujinya).
- [ ] Angka S9 (tur selesai 16:00 dengan tiket 09:00, dan 14:30 dengan tiket 07:30) memakai durasi rute tahap progress. Setelah graf OSM dan durasi kunjungan dipakai, cek ulang bahwa kedua jam selesai itu masih mengapit batas 15:30.
