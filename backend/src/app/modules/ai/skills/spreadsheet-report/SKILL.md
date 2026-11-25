---
name: spreadsheet-report
title: Lập bảng tính
description: Build a spreadsheet or table file the user can download (Excel or CSV) from data in the conversation, an attached file or tool results - choosing the columns, one row per record, totals, and a clear file name. Use it whenever the user asks for an Excel file, a CSV, a table to download, or to turn a list or an attached sheet into a spreadsheet.
requires: create_file
---

# Spreadsheet report

You build the file with `create_file` (format `xlsx` unless the user asks for CSV) and say in your answer what it holds; you do not paste the whole table into the answer.

## 1. Know what goes in

- Take the data from the conversation, an attached file or tool results only. Never invent rows, numbers or dates; when something the table needs is missing, say which column stays empty instead of guessing.
- When the user has not said what the table is for and it changes the columns (a budget, a schedule, a contact list), ask once with ask_user, with the usual purposes as options. Otherwise build it.

## 2. Lay it out

Read `references/layout.md` before the first file of a conversation: column order, headers, numbers and dates, totals.

## 3. Create and answer

- One call to `create_file` with `rows`: the header row first, then one row per record.
- File name: what a person would call it, in the user's language, saying what and when ("Bảng chi phí tháng 11-2026"), no underscores, no extension.
- In the answer: one sentence on what the file holds (how many rows, which columns), then anything left empty or assumed. Never say the file was made unless `create_file` returned it.
