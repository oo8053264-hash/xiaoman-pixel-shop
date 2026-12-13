"""Independent Node-adapter verifier: replay saved compound decisions, emit scores only."""
import argparse,json,pathlib,sys
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import server,shelf_chain
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--db',required=True);parser.add_argument('--run',required=True);args=parser.parse_args();server.DB=args.db
    if pathlib.Path(args.db).resolve()!=ROOT/'data/game.sqlite3':raise ValueError('Live adapter only accepts this project official game database')
    with server.connect() as connection:print(json.dumps(shelf_chain.score(server,connection,args.run)))
