# Translating one month: workflow, style and open checks

## Steps

1. **Render** the PDF (`raw/<YYYY-MM>.pdf`, 68 pages) at 200 dpi and read the QR codes (zsh):
   ```bash
   S=<a scratch folder>; m=2025-03; mkdir -p $S/pages/$m
   for p in $(seq 1 68); do q=$(printf %02d $p); pdftoppm -r 200 -singlefile -f $p -l $p -jpeg raw/$m.pdf $S/pages/$m/p-$q
   r=$(zbarimg -q --raw -Sdisable -Sqrcode.enable $S/pages/$m/p-$q.jpg 2>/dev/null); [ -n "$r" ] && echo "p$q: $r"; done
   ```
2. **Read every page image** and write notes, four PDF pages to a batch: `raw/notes-<YYYY-MM>/01.txt` (pages 1-4) to `17.txt` (65-68). PDF page = magazine page + 1. The format is in `scripts/pages_to_batch.py`; the newest months are the models.
3. **Repeated boxes** (footers, naqsh offers, serial intros) are copied from another month with `scripts/fill_notes.py`.
4. **Convert:** `python3 scripts/fill_notes.py raw/notes-M/NN.txt < template`, then `.venv/bin/python scripts/pages_to_batch.py raw/notes-M/NN.txt issues/M/extracted/batch_NN.json`.
5. **Zoom** on Arabic, doses and names: `pdftoppm -r 500 -singlefile -f PAGE -l PAGE -x X -y Y -W W -H H -png raw/M.pdf out` (coordinates are 2.5 times those of the 200 dpi image).
6. **Finish the month:** `issues/M/issue.json` (a month without it is not built), `cover.jpg` (`pdftoppm -r 110 -jpeg -singlefile -f 1 -l 1`), and `diagram_pages/page_NN.jpg` for each page with a `diagram:` line. Never add scans of pages with bank details (PDF 3, the foundation page, PDF 68).
7. **Search for private data** before committing:
   ```bash
   grep -nE '%%|IBAN|MEZN|PK[0-9]{2}[A-Z]{4}|[0-9]{4} ?[0-9]{5} ?[0-9]{5}' raw/notes-M/* issues/M/extracted/*
   grep -noE '0[0-9]{2,3}[- ]?[0-9]{6,8}' raw/notes-M/*
   ```
   Only the magazine's own office numbers may remain.
8. `scripts/build_kb.py`, `pytest -q`, `scripts/build_static.py`; add the month to the README table.

## Style

- Full, faithful, plain English. Doses exactly as printed, with grams in brackets (tola 11.66 g, masha 0.97 g, ratti 0.12 g, chhatank 58 g, pao 233 g).
- Arabic exactly as printed; Quran in its standard form. `fix:` only for a misprint checked against a source, and the printed word must occur exactly once.
- `[Translator's note: ...]` on dangerous advice. Amounts of clear poisons are left out, with a note saying so.
- QR code: write the bare `https://...` address in the text; the site makes it a link.
- Product adverts only as `ad:` lines. Agents' phones, prices and bank details are left to the magazine.
- An article running over the page turn uses `flow: next` / `flow: prev`. Endings on magazine page 59 are separate "... (Conclusion)" entries without `flow:`.
- Illegible name: "Name not clearly legible, City". Printed as hidden: "Name withheld".

## QR codes

Nine Kaaf of Surah Duha `https://www.youtube.com/watch?v=IhaHNUlIc88`; Hizb al-Bahr `https://www.youtube.com/watch?v=FwkqELuis0k`; channel `https://www.youtube.com/UbqariTasbeehKhana`; Yar-e-Ghar taweez `https://www.facebook.com/ubqari/posts/771621738330099/`.

PDF pages: 2025-05 p2 channel. 2025-04 p2 channel, p47 Duha. 2025-03 p2 channel, p49 Hizb, p64 Duha. 2025-02 p2 channel, p31 Duha, p56 Hizb. 2025-01 p34 Hizb, p64 Duha.

## Open checks

All months were translated once and not proofread line by line. Hadith citations were not checked against their books.

**Quran texts not yet compared with a published text**

- **May 2026:** 8:9, 54:10, 21:87, 73:7, 78:8, 43:79, 112:2, 3:2
- **April 2026:** 21:69, 36:58, 56:5-6, 69:14, 2:60, 59:21, 2:18, 38:35, 4:77, 37:79, 2:255 end, 19:1, 42:1-2, 4:84, 30:21, 6:45, 2:20 part, 43:13-14, 21:87, 3:173, endings of 4:81, 4:45, 4:6, 4:79, 4:70, 37:130, 20:114, 12:80
- **March 2026:** 55:76-77, 52:28, 14:42, 36:58, 14:27, 13:28, 25:74, 42:19, 2:137, 68:51-52, 55:19-20, 7:154, 30:21, 36:20-21, 12:54, 6:79, 59:21, 32:7-9, 86:15-16, 37:79, 92:21, 2:255 end, 24:35, 28:24, 4:45, 6:45, 7:10, 36:42, 21:87, 6:103, 109:6, 12:80, 112:2, 18:11, 5:114, 73:1, 65:2-3, 93:5, 21:89
- **January 2026:** 6:45, 3:37, 25:74, 1:5, 50:22, 55:33, 56:19, 73:9, 73:20, 9:129, 7:196, 59:22, 13:28, 35:6, 56:64, 43:79, 21:69, 36:58, 21:87, 19:1, 2:20 part, 2:285-286, 20:55, 42:1-2, 5:114, 7:187 part, 112:2, 6:96 part, 12:64 part, 12:86 part, 8:62
- **September 2025:** 55:76-77, 21:87, 73:8, 42:28 part, 13:28 part, 6:103, 28:24 part, 57:3, 2:20 part, 84:4-5, 36:58, 17:36, 31:7 part, 19:1, 27:18, 2:156 part, 2:117 part, 24:35 part, 4:84 end, 37:79, 48:29, 5:114, 108:3, 112:2
- **August 2025:** 55:46, 55:76-77, 48:6, 1:5, 43:79, 2:233 part, 16:66, 42:19, 65:2 part, 93:7, 2:285-286, 26:130, 2:156 part, 12:40 part, 84:4-5, 6:13, 27:62 part, 2:163, 37:79, 67:14, 93:5, 4:84 end, 21:22 part, 23:115-118, 39:4 end, 36:58, 37:109, 37:120, 37:130, 39:73 part, 97:5, 2:137 end, 112:2
- **July 2025:** 55:76-77, 89:27-28, 65:2 part, 26:130, 29:30, 1:5, 34:50 end, 2:71 part, 2:137 end, 20:77 part, 78:8, 40:44 part, 20:114 part, 50:22 part, 4:1, 21:87 part, 25:74, 14:47 end, 57:3, 4:84 end, 2:156 part, 12:18 end
- **June 2025:** 55:76-77, 86:15-17, 21:87 part, 15:66 part, 6:45, 53:58, 4:45 part, 12:80 part, 10:82, 37:79, 84:4-5, 112:2, 33:43 part, 7:187 part, 10:81, 13:31 part, 9:128-129, 57:3, 37:130, 62:11 end, 20:132 part, 7:56 end, 51:50-51 end, 93:5, 8:63
- **May 2025:** 55:76-77, 9:128-129, 36:83, 31:16, 3:5, 17:111, 16:127, 103:3, 2:70, 33:56, 27:30-31, 42:19, 54:45, 55:27, 36:58, 12:18, 93:7, 28:24, 73:20, 1:5, 4:77 part, 4:84, 8:33 part, 18:18, 20:114, 26:79, 37:120, 79:19, 108:3, 20:131, 17:82, 6:115, 36:9, 39:67 start, 68:51 start, 43:79
- **April 2025:** 55:76-77, 73:7, 3:26 part, 3:1-3, 18:18 part, 2:255 end, 2:105 end, 4:45, 8:62 part, 42:19, 112:2, 5:114, 43:79, 11:41, 9:129, 3:8, 59:22, 40:1-3, 54:10, 27:62, 37:79, 24:35, 2:201, 1:5, 2:156, 91:1-2, 93:5, 2:137
- **March 2025:** 1:1-7, 6:103, 8:63, 14:12, 14:47, 17:111, 19:1, 42:1-2, 55:76-77, 59:22, 5:114, 2:71 part, 9:129, 51:58, 37:109, 3:173 part, 54:10, 54:45, 21:89 part, 12:30 part, 108:3, 112:2, 93:5

**Names, numbers and drawings read with doubt** (PDF pages)

- **May 2026:** Daal letter 21, ajwain dose 32, Jeem naqsh 39, ghee 49, byline 51, Tehdeedi Nama 52
- **April 2026:** charity amount 11, naqsh 39 (sum 66), vowel marks 60, "maghz kasheed" 64
- **March 2026:** wazaif 39 and 46, "Pelham Aston" 59, "Ayesha Sajid, Lahore"
- **January 2026:** names 13, 22, 28, 30, 32, 64; Arabic 11, 29, 45; alum recipe 34
- **September 2025:** letters 39, star table 42, taweez 43, names 50 and 56, duas 64 and 66
- **August 2025:** cover strips, 12 stone recipe, 14, 16, 36, 39 (67:14, count 1,992, angel), 44, 57, 61; names 28 and 57
- **July 2025:** pages 45-56 were written without a second look (47, 48, 49, 51, 54, 55 first); names 1-8, 18, 20, 31, 52-56, 59, 63, 68
- **June 2025:** names 19, 20, 22, 30, 32, 50 ("Malal"), 53-60 ("Misbah Amjad", "Khizra Saeed"), 61-68 ("Lareeb", "Shazma Naeem"); duas 5, 18, 38, 39; vowels of the eclipse letters 53-60; left out on purpose: amounts of the arsenic recipe 24 and the paan recipe 27
- **May 2025:** dua 14, names 16, 23, 32, 50; 22 (crown or palate), 32 ("6.1 ounces", perhaps 1.6), 35 ("hab kalan"), 39 (angel's name), 44 (letter charm), 47; changed on purpose: headline of the suicide letter 14; left out on purpose: dose of chinaberry fruit 33
- **April 2025:** "Khera, Khushab" 6, byline 20, undotted letters 22, 27 (surah name missing in print), "Sunna" 30, dua 34, count of "Ya Allahu Ya Hu" 39, 44 (no day printed for two signs), contents line for magazine page 60, "Emycol" and the borax doses 59 (doses left out), Shawwal narrations 60, Jannati Taweez 64 (its vowels and 16 references), aak amount 65 (left out)
- **March 2025:** names 26, 27, 29, 30, 36, 44 and the bylines "Haider Rasool", "Mahmood Shakir"; treaty word 8; dua 21; naqsh 43 (row 7 has three strokes); "Blakeley Hall" 59; chhatank amount 60; left out on purpose: swallowed-camphor dose 9, opium amount 60
