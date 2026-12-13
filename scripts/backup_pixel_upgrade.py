"""Snapshot live SQLite using its backup API; never copy an open DB as raw bytes."""
import datetime,json,pathlib,shutil,sqlite3
ROOT=pathlib.Path(__file__).resolve().parents[1]
folder=ROOT/'data/backups'/('pixel-upgrade-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'));folder.mkdir(parents=True)
with sqlite3.connect(ROOT/'data/game.sqlite3') as source,sqlite3.connect(folder/'game-before.sqlite3') as dest:
    source.backup(dest)
    assert dest.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    snapshot={'runs':dest.execute('SELECT * FROM runs ORDER BY id').fetchall(),'orders':dest.execute('SELECT * FROM orders ORDER BY run_id,day').fetchall()}
(folder/'snapshot.json').write_text(json.dumps(snapshot,ensure_ascii=False),encoding='utf8')
for filename in ['server.py','public/app.js','public/index.html','public/style.css','scripts/replay_report.py']:
    shutil.copy2(ROOT/filename,folder/filename.replace('/','--'))
print(folder)
