#!/usr/bin/env python3
"""Browse the contents of a SQLite database from the terminal."""

import argparse
import sqlite3
import sys
from pathlib import Path


PAGE_SIZE = 20
MAX_CELL_WIDTH = 36


def quote_identifier(identifier):
	return '"' + identifier.replace('"', '""') + '"'


def get_tables(connection):
	names = connection.execute(
		"SELECT name FROM sqlite_master "
		"WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
	).fetchall()
	tables = []
	for (name,) in names:
		count = connection.execute(
			f"SELECT COUNT(*) FROM {quote_identifier(name)}"
		).fetchone()[0]
		tables.append((name, count))
	return tables


def display_cell(value):
	if value is None:
		text = "NULL"
	else:
		text = str(value).replace("\r", " ").replace("\n", " ")
	if len(text) > MAX_CELL_WIDTH:
		return text[:MAX_CELL_WIDTH - 3] + "..."
	return text


def show_table(connection, table_name, row_count):
	offset = 0
	while offset < row_count:
		cursor = connection.execute(
			f"SELECT * FROM {quote_identifier(table_name)} LIMIT ? OFFSET ?",
			(PAGE_SIZE, offset),
		)
		columns = [column[0] for column in cursor.description]
		rows = cursor.fetchall()
		widths = [
			min(MAX_CELL_WIDTH, max(4, len(column), *(len(display_cell(row[i])) for row in rows)))
			for i, column in enumerate(columns)
		]

		print(f"\n{table_name}: rows {offset + 1}-{offset + len(rows)} of {row_count}")
		print(" | ".join(column[:MAX_CELL_WIDTH].ljust(widths[i]) for i, column in enumerate(columns)))
		print("-+-".join("-" * width for width in widths))
		for row in rows:
			print(" | ".join(display_cell(value).ljust(widths[i]) for i, value in enumerate(row)))

		offset += len(rows)
		if offset < row_count:
			try:
				choice = input("Press Enter for the next page, or type b to go back: ").strip().lower()
			except EOFError:
				return
			if choice == "b":
				return


def browse(connection):
	while True:
		tables = get_tables(connection)
		if not tables:
			print("This database has no tables.")
			return
		if all(count == 0 for _, count in tables):
			print("This database has no scraped data yet.")
			print("From the project folder, run: python main.py https://example.com")

		print("\nDatabase tables:")
		for index, (name, count) in enumerate(tables, start=1):
			print(f"  {index}. {name} ({count} rows)")
		try:
			choice = input("\nChoose a table number, or q to quit: ").strip().lower()
		except EOFError:
			print()
			return
		if choice in {"q", "quit", "exit"}:
			return
		if not choice.isdigit() or not 1 <= int(choice) <= len(tables):
			print("Enter one of the listed numbers, or q to quit.")
			continue

		name, count = tables[int(choice) - 1]
		if count == 0:
			print(f"\n{name} has no rows yet.")
		else:
			show_table(connection, name, count)


def main():
	parser = argparse.ArgumentParser(description="View tables and rows in a SQLite database.")
	parser.add_argument(
		"database",
		nargs="?",
		type=Path,
		default=Path(__file__).with_name("scraped_data.db"),
		help="SQLite database file (default: scraped_data.db next to this script)",
	)
	args = parser.parse_args()
	database_path = args.database.expanduser()
	if not database_path.is_file():
		parser.error(f"database file does not exist: {database_path}")

	database_uri = database_path.resolve().as_uri() + "?mode=ro"
	try:
		connection = sqlite3.connect(database_uri, uri=True)
		try:
			print(f"Database: {database_path.resolve()}")
			browse(connection)
		finally:
			connection.close()
	except sqlite3.Error as error:
		print(f"Could not read database: {error}", file=sys.stderr)
		return 1
	return 0


if __name__ == "__main__":
	raise SystemExit(main())
