# game_sessions.py
import sys, sqlite3, os
from datetime import date, timedelta
from pathlib import Path
import xml.etree.ElementTree as ET

DB_PATH = os.path.join(os.path.dirname(__file__), 'database.db')
WEEKDAY_NAMES = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

def get_game_name(system, rom_filename):
    gamelist_path = f'/userdata/roms/{system}/gamelist.xml'
    if not os.path.exists(gamelist_path):
        return None
    try:
        tree = ET.parse(gamelist_path)
        root = tree.getroot()
        for game in root.findall('game'):
            path_elem = game.find('path')
            if path_elem is None or not path_elem.text:
                continue

            basename = os.path.basename(path_elem.text)
            if basename == rom_filename:
                name_elem = game.find('name')
                if name_elem is not None and name_elem.text:
                    return name_elem.text
        return None
    except ET.ParseError:
        return None

def duration_seconds(start_time, end_time):
    if not start_time or not end_time:
        return None
    try:
        sh, sm, ss = (int(x) for x in start_time.split(":"))
        eh, em, es = (int(x) for x in end_time.split(":"))
    except ValueError:
        return None
    start, end = sh * 3600 + sm * 60 + ss, eh * 3600 + em * 60 + es
    if end < start:  
        end += 24 * 3600
    return end - start

def top_n(totals, n=8):
    ordered = sorted(totals.items(), key=lambda item: item[1], reverse=True)[:n]
    return {
        "labels": [name for name, _ in ordered],
        "hours": [round(seconds / 3600, 2) for _, seconds in ordered],
    }





def post_database_data():
    rom_filename = os.path.basename(sys.argv[1])
    system = sys.argv[2]
    date_played = sys.argv[3]
    time_start = sys.argv[4]
    time_end = sys.argv[5]

    game = get_game_name(system, rom_filename) or Path(rom_filename).stem

    connection = sqlite3.connect(DB_PATH)
    cursor = connection.cursor()

    cursor.execute("""CREATE TABLE IF NOT EXISTS game_data(
                    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    system TEXT NOT NULL,
                    date DATE NOT NULL,
                    start_time TIME NOT NULL,
                    end_time TIME NOT NULL)""")

    cursor.execute(
        "INSERT INTO game_data (name, system, date, start_time, end_time) VALUES (?, ?, ?, ?, ?)",
        (game, system, date_played, time_start, time_end)
    )

    connection.commit()
    connection.close()




def get_database_data(system_filter: str | None = None, date_from: str | None = None, date_to: str | None = None) -> dict:
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM game_data")
    rows = cursor.fetchall()
    connection.close()

    today = date.today()
    month_start = today.replace(day=1)
    week_start = today - timedelta(days=6)  # rolling 7-day window, not ISO week

    # running totals: seconds played per game (overall / this month / this week),
    # plus per-weekday and per-hour-of-day totals across everything
    overall_totals, sessions_count = {}, {}
    month_totals, week_totals = {}, {}
    day_totals = [0] * 7
    hour_totals = [0] * 24

    for r in rows:
        name = r['name']

        # skip rows that don't match the requested console
        if system_filter and r['system'] != system_filter:
            continue

        row_date = None
        if r['date']:
            try:
                row_date = date.fromisoformat(r['date'])
            except ValueError:
                pass

        # skip rows outside the requested date range
        if date_from and row_date and row_date < date.fromisoformat(date_from):
            continue
        if date_to and row_date and row_date > date.fromisoformat(date_to):
            continue

        # count every row as a session, even ones with unusable timestamps
        sessions_count[name] = sessions_count.get(name, 0) + 1

        dur = duration_seconds(r['start_time'], r['end_time'])
        if dur is None:
            continue  # can't add to duration totals without a valid start/end

        overall_totals[name] = overall_totals.get(name, 0) + dur

        if row_date:
            if row_date >= month_start:
                month_totals[name] = month_totals.get(name, 0) + dur
            if row_date >= week_start:
                week_totals[name] = week_totals.get(name, 0) + dur
            day_totals[row_date.weekday()] += dur  # 0=Monday ... 6=Sunday

        if r['start_time']:
            try:
                hour_totals[int(r['start_time'].split(':')[0])] += dur
            except (ValueError, IndexError):
                pass

    # pick the game with the highest total playtime across all filtered rows
    top_game_name = max(overall_totals, key=overall_totals.get) if overall_totals else None
    top_game_seconds = overall_totals.get(top_game_name, 0)

    return {
        "top_game": {
            "name": top_game_name,
            "total_hours": round(top_game_seconds / 3600, 1),
            "total_sessions": sessions_count.get(top_game_name, 0),
        },
        "month": top_n(month_totals),
        "week": top_n(week_totals),
        "days": {"labels": WEEKDAY_NAMES, "hours": [round(t / 3600, 2) for t in day_totals]},
        "hours": {"labels": [f"{h:02d}h" for h in range(24)], "hours": [round(t / 3600, 2) for t in hour_totals]},
    }


if __name__ == "__main__":
    post_database_data()