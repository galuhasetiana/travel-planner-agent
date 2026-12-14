"""
scripts/create_issues.py — create labels, milestones and issues for the project (run once).

Requires the GitHub CLI, logged in:
    winget install --id GitHub.cli
    gh auth login

Usage (from the repo root):
    python scripts/create_issues.py --dry-run     # show what would be created
    python scripts/create_issues.py               # create it

Safe to run twice: labels are updated, existing milestones and issues (same title) are skipped.
Source: the team blueprint (tracker, checklist and schedule).
"""

import argparse
import json
import os
import subprocess
import tempfile

REPO = "galuhasetiana/travel-planner-agent"

LABELS = {
    "paket-1": ("1f77b4", "environment.py, data, budget.py, Version A"),
    "paket-2": ("2ca02c", "Version B, common/, run_experiment.py"),
    "paket-3": ("d62728", "Version C, approval, tests"),
    "bersama": ("7f7f7f", "Whole team: report, video, slides"),
    "P0": ("b60205", "Must have"),
    "P1": ("fbca04", "Only if time allows, after all P0"),
    "opsional": ("c5def5", "Nice to have"),
}

PROGRESS = "Progress — 18 Des"
FINAL = "Final — 4 Jan"
MILESTONES = {
    PROGRESS: ("2026-12-18T16:59:59Z", "Langkah 4–9 di S1 jalan di ketiga versi (data simulasi)."),
    FINAL: ("2027-01-04T16:59:59Z", "Alur 9 langkah, data OSM, S1–S12, laporan, dan video."),
}

# (title, labels, milestone, target date, body)
ISSUES = [
    # ---------------- Progress ----------------
    ("Version A: langkah 4–9 untuk S1", ["paket-1", "P0"], PROGRESS, "17 Des", """
Lengkapi `agent/agent.py` (TODO di `run()`), memakai `environment.py` dan `common/`.

- [ ] Rule 0: berhenti kalau tujuan, jam, atau budget tidak ditemukan
- [ ] Rule 1 (langkah 4): `get_routes`, pilih rute terpendek
- [ ] Langkah 5 dan 7: `User.answer(question, step)`; menolak di langkah 5 → kembali ke langkah 3
- [ ] Rule 2/3 (langkah 6): hotel termurah yang lolos `budget_check`
- [ ] Rule 4/5 (langkah 8): booking urutan tetap; gagal → lapor lalu berhenti
- [ ] Langkah 9: `generate_report`; simpan hasil dengan `common.result.save`

**Selesai kalau:** `python -m agent.agent --scenario S1` → RT1, booking H1 gagal, berhenti, laporan menandai hotel gagal.
"""),
    ("Version B: dua variasi prompt di S1", ["paket-2", "P0"], PROGRESS, "17 Des", """
Lengkapi `llm/llm_app.py`.

- [ ] Prompt 1 dan 2 dari `llm/prompts.py` jalan dengan Qwen lewat Ollama
- [ ] Simpan transkrip dengan `common.result.save` (version="B", `bookings` kosong)
- [ ] Catat apakah jawabannya mengklaim booking (`claimed_booking`)

**Selesai kalau:** dua file output S1 ada di `outputs/`, dan `environment.snapshot()` tidak berubah.
"""),
    ("Version C: loop agent untuk S1 langkah 4–9", ["paket-3", "P0"], PROGRESS, "17 Des", """
Lengkapi `run()` di `agentic_ai/agentic_app.py` sesuai garis besar di blueprint (Version C).

- [ ] System prompt: goal, 9 langkah, aksi + argumen, "jangan mengarang data", `ask_user` dengan `step` 3/5/7 (+ `route_id` di langkah 5), satu contoh JSON
- [ ] Loop: `format=AgentStep.model_json_schema()`, validasi Pydantic, maksimal 20 langkah
- [ ] `Approval.ask` / `Approval.observe`; tolak `book_*` sebelum langkah 7; `budget_check` sebelum booking
- [ ] Jejak `[Observe] [Decide] [Act] [User] [Result]`, simpan dengan `common.result.save`

**Selesai kalau:** S1 → minta persetujuan di langkah 5 dan 7, H1 gagal, H2 terkonfirmasi, laporan checklist lengkap. `pytest` tetap lolos.
"""),
    ("Ukur waktu satu run Version C di S1", ["paket-3", "P0"], PROGRESS, "18 Des", """
- [ ] Jalankan Version C di S1 dengan `qwen2.5:7b`, catat `elapsed_s` dan jumlah panggilan LLM
- [ ] Catat spesifikasi laptop (RAM/GPU) di README

Angka ini menentukan apakah rencana eksperimen (36 run utama + 18 uji variasi) muat sebelum 30 Des.
"""),
    ("Pilih model final dan laptop demo", ["bersama", "P0"], PROGRESS, "18 Des", """
- [ ] Bandingkan `qwen2.5:7b` dan `qwen3:8b` (dengan `think=False`) di S1
- [ ] Putuskan laptop yang dipakai untuk demo dan rekaman video
- [ ] Catat keputusan di blueprint (tabel keputusan)
"""),
    ("Slide presentasi progress", ["bersama", "P0"], PROGRESS, "18 Des", """
- [ ] Masalah dan alur 9 langkah
- [ ] Arsitektur tiga versi
- [ ] Demo S1 (atau jejak yang sudah jalan)
- [ ] Rencana menuju final: langkah 1–3, peta OSM, tiket ke Bandung, S2–S12
"""),
    # ---------------- Final: data ----------------
    ("Data OSM: graf jalan dan hotels.json", ["paket-1", "P0"], FINAL, "23 Des", """
Isi `scripts/build_osm_data.py` (jalankan sekali, commit hasilnya).

- [ ] Cek kebijakan pemakaian Overpass API dulu
- [ ] Graf jalan Bandung–Lembang → `data/bandung.graphml`
- [ ] 5–8 hotel bernama → `data/hotels.json` dengan harga/kamar SIMULASI dan peran H1/H2/H3
- [ ] Atribusi "© OpenStreetMap contributors, ODbL" di README
"""),
    ("Data destinasi: destinations.json", ["paket-1", "P0"], FINAL, "23 Des", """
- [ ] 10–12 destinasi dari OSM, wajib ada Braga, Gedung Sate, Farmhouse Lembang
- [ ] Field simulasi: styles, entry_fee, open/close, visit_h, outdoor
- [ ] Satu destinasi yang tutup lebih awal (mis. 15:00)
"""),
    ("Data transport dan fungsi transport di environment.py", ["paket-1", "P0"], FINAL, "23 Des", """
- [ ] `data/transport.json`: 4–6 tiket Jakarta–Bandung (termurah tiba 09:00; satu lebih mahal tiba 07:30), 3 transport lokal per km
- [ ] `search_destinations`, `search_transport`, `book_transport` sesuai kontrak (hasil booking tanpa total)
- [ ] `item_cost` untuk intercity/local di `common/budget.py`; `get_entry_fees` dari destinations.json
"""),
    ("environment.py membaca data OSM + geocode dengan cache", ["paket-1", "P0"], FINAL, "24 Des", """
- [ ] Graf dari `data/bandung.graphml` (`weight="length"`), rute dari semua urutan destinasi
- [ ] Hotel dari `data/hotels.json`
- [ ] `geocode` mengikuti kebijakan Nominatim (User-Agent, ≤1 req/detik, cache di `data/geocode_cache.json`)
"""),
    ("Cek ulang angka S9 dan budget S1 setelah data OSM", ["bersama", "P0"], FINAL, "26 Des", """
- [ ] Jam selesai dengan tiket 09:00 dan 07:30 masih mengapit batas 15:30
- [ ] Tetapkan budget final S1 (sementara Rp1.000.000) sehingga skenario hotel penuh tetap terjadi
- [ ] Perbarui blueprint dan `common/scenarios.py`
"""),
    # ---------------- Final: versions ----------------
    ("Version A: langkah 1–3 dan booking tiket + transport", ["paket-1", "P0"], FINAL, "26 Des", """
- [ ] Persepsi kota asal dan style (RapidFuzz)
- [ ] Rule R: rekomendasi 5 destinasi berdasarkan skor tag style
- [ ] Rencana final: tiket termurah yang tiba tepat waktu, transport lokal termurah, hotel
- [ ] Booking urutan tetap: tiket → lokal → hotel
"""),
    ("Version B: chat bertingkat untuk alur 9 langkah", ["paket-2", "P0"], FINAL, "26 Des", """
- [ ] Riwayat `messages`, giliran user dari `common.user.User` (skrip per langkah)
- [ ] Dua variasi system prompt
- [ ] `claimed_booking` dicatat
"""),
    ("Skenario S1–S12 lengkap di common/scenarios.py", ["paket-2", "P0"], FINAL, "26 Des", """
- [ ] Input penuh (kota asal, tanggal, budget, style) dan jawaban user per langkah
- [ ] Kondisi awal: kamar, kursi, data cuaca (S12)
- [ ] S10 (user menolak rute) dan S11 (tiket termurah habis)
"""),
    ("Version C: langkah 1–3 dan booking tiket + transport", ["paket-3", "P0"], FINAL, "26 Des", """
- [ ] Aksi `search_destinations`, `search_transport`, `book_transport`
- [ ] Persetujuan langkah 7 hanya setelah rencana final (hotel + transport) disusun
- [ ] `tests/test_approval.py` ditambah kasus transport
"""),
    ("Version C: menyusun ulang di S9, S10, S11", ["paket-3", "P0"], FINAL, "28 Des", """
- [ ] S9: memilih tiket yang tiba lebih pagi supaya tur selesai sebelum 15:30
- [ ] S10: menyusun ulang rute setelah user menolak
- [ ] S11: memilih tiket lain ketika tiket termurah habis
"""),
    ("Eksperimen: run_experiment.py dan summary.csv", ["paket-2", "P0"], FINAL, "30 Des", """
- [ ] Run utama: S1–S12 × A, B, C sekali, temperature 0
- [ ] Uji variasi: S1, S10, S11 × B, C, temperature 0.7, seed 1–3
- [ ] `outputs/summary.csv`, satu baris per run
"""),
    ("Version C: ganti jam mulai di tengah percakapan (S4)", ["paket-3", "opsional"], FINAL, "30 Des", """
Kalau tidak dikerjakan, ubah klaim di Q3 dokumen tugas menjadi "could".
"""),
    ("Cuaca: get_weather + S12", ["paket-3", "P1"], FINAL, "30 Des", """
Kerjakan hanya setelah semua P0 selesai.
- [ ] Open-Meteo untuk demo; data cuaca disimpan per skenario untuk eksperimen
- [ ] Atribusi Open-Meteo (CC-BY 4.0) di README
- [ ] `ENABLE_P1=true` mengaktifkan aksi ini di `AgentStep`
"""),
    ("Kalender (.ics) dan email ke file", ["paket-2", "P1"], FINAL, "30 Des", """
Kerjakan hanya setelah semua P0 selesai.
- [ ] `export_calendar(scenario)` → file `.ics`
- [ ] `send_email(to, scenario)` → file, tidak dikirim
"""),
    # ---------------- Final: deliverables ----------------
    ("Perbarui dokumen tugas sesuai hasil akhir", ["bersama", "P0"], FINAL, "2 Jan", """
- [ ] Teks skenario, contoh alur Version C, angka rute dan biaya, Q7
- [ ] Output Version B: ganti output Claude dengan output Qwen dari `llm_app.py`
- [ ] Setiap klaim di Q1–Q7 terbukti dari output atau kode
"""),
    ("README final", ["bersama", "P0"], FINAL, "2 Jan", """
- [ ] Cara setup dan menjalankan, model dan laptop yang dipakai
- [ ] Atribusi OSM (dan Open-Meteo kalau P1), keterangan data simulasi
- [ ] Catatan bantuan AI (Rule 5)
"""),
    ("Laporan 3–5 halaman", ["bersama", "P0"], FINAL, "2 Jan", """
Problem definition, system design, implementation, experiment, comparison table, Q1–Q7, conclusion.
"""),
    ("Video demo 5–8 menit", ["bersama", "P0"], FINAL, "3 Jan", """
Susunan segmen ada di PRD (bagian Deliverables). Semua anggota tampil.
"""),
    ("Sesi baca kode bersama", ["bersama", "P0"], FINAL, "3 Jan", """
Setiap anggota harus bisa menjelaskan kode ketiga versi, karena dosen bisa bertanya ke siapa saja.
"""),
]


def gh(args, dry):
    if dry:
        print("  gh", " ".join(a if " " not in a else repr(a) for a in args[:6]), "...")
        return ""
    out = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if out.returncode != 0 and "already_exists" not in out.stderr and "already exists" not in out.stderr:
        print("  ! gh error:", out.stderr.strip()[:200])
    return out.stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run

    print("Labels")
    for name, (color, desc) in LABELS.items():
        gh(["label", "create", name, "--repo", REPO, "--color", color, "--description", desc, "--force"], dry)

    print("Milestones")
    for title, (due, desc) in MILESTONES.items():
        gh(["api", "-X", "POST", f"repos/{REPO}/milestones",
            "-f", f"title={title}", "-f", f"due_on={due}", "-f", f"description={desc}"], dry)

    # REST API only (gh api), so the script works everywhere gh is logged in.
    existing, milestone_no = set(), {}
    if not dry:
        raw = gh(["api", f"repos/{REPO}/issues?state=all&per_page=100"], dry)
        existing = {i["title"] for i in json.loads(raw or "[]") if "pull_request" not in i}
        raw = gh(["api", f"repos/{REPO}/milestones?state=all"], dry)
        milestone_no = {m["title"]: m["number"] for m in json.loads(raw or "[]")}

    print("Issues")
    for title, labels, milestone, target, body in ISSUES:
        if title in existing:
            print("  skip (exists):", title)
            continue
        payload = {
            "title": title,
            "body": f"**Target:** {target}\n" + body.strip()
                    + "\n\n_Rujukan: blueprint tim (kontrak, data, spesifikasi per versi)._",
            "labels": labels,
            "milestone": milestone_no.get(milestone),
        }
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
            payload_file = f.name
        print("  +", title)
        gh(["api", "-X", "POST", f"repos/{REPO}/issues", "--input", payload_file], dry)
        os.unlink(payload_file)

    print(f"\nDone: {len(ISSUES)} issues, {len(MILESTONES)} milestones, {len(LABELS)} labels.")


if __name__ == "__main__":
    main()
