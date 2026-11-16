# Layout of a spreadsheet

## Columns

- The column that names the record first (name, code, date of the event), then what describes it, then the numbers, then notes.
- Headers in the user's language, short, with the unit when there is one: "Số tiền (VNĐ)", "Thời lượng (giờ)".
- No merged cells, no empty column between data, no title row above the headers: the first row is the header row so the sheet sorts and filters.

## Values

- Numbers as numbers, not text: 1500000, not "1.500.000 đ". Percentages as a fraction or a number with "%" in the header.
- Dates as dd/mm/yyyy text unless the user wants Excel dates; one format in a column.
- Empty is empty: no "N/A", no "-".
- A cell is always data: never write a formula (a value starting with "=" is stored as text).

## Totals

- Add a total row only when the user asks for totals or the table is a budget, a cost list or a timesheet: the label "Tổng" in the first column, the sums under their columns, computed by you from the rows.
- Re-add the numbers before writing the total; say in the answer that the total is computed from the rows shown.
