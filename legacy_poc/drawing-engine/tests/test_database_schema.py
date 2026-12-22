import sqlite3, unittest
from pathlib import Path

class DatabaseSchemaTests(unittest.TestCase):
    def test_project_takeoff_schedule_handoff_relationships(self):
        schema=(Path(__file__).resolve().parents[2]/'backend/src/db/schema.sql').read_text()
        db=sqlite3.connect(':memory:'); db.execute('PRAGMA foreign_keys=ON'); db.executescript(schema)
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_schedule_source_takeoff ON schedule_lines(source_drawing_item_id) WHERE source_drawing_item_id IS NOT NULL')
        db.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_costing_handoff_schedule_line ON costing_lines(handoff_id, schedule_line_id) WHERE schedule_line_id IS NOT NULL')
        db.execute("INSERT INTO projects(id,code,name,created_at) VALUES('p','P-1','Project','2026-12-17')")
        db.execute("INSERT INTO drawing_items(id,project_id,description,quantity,review_status) VALUES('d','p','Light point',4,'APPROVED')")
        db.execute("INSERT INTO schedule_lines(id,project_id,source_drawing_item_id,description,quantity) VALUES('s','p','d','Light point',4)")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("INSERT INTO schedule_lines(id,project_id,source_drawing_item_id,description,quantity) VALUES('s2','p','d','Duplicate',4)")
        self.assertEqual(db.execute("SELECT COUNT(*) FROM schedule_lines WHERE project_id='p'").fetchone()[0],1)

        db.execute("INSERT INTO product_catalog(id,project_id,product_code,description,created_at) VALUES('c','p','OUT-1','Outlet','2026-12-17')")
        db.execute("INSERT INTO product_performance_points(id,project_id,product_code,airflow,velocity,created_at) VALUES('cp','p','OUT-1',500,2,'2026-12-17')")
        self.assertEqual(db.execute("SELECT COUNT(*) FROM product_performance_points WHERE product_code='OUT-1'").fetchone()[0],1)
        columns = {row[1] for row in db.execute('PRAGMA table_info(costing_lines)')}
        self.assertIn('schedule_line_id', columns)
        self.assertIn('unit', columns)
        quote_columns = {row[1] for row in db.execute('PRAGMA table_info(quotation_lines)')}
        self.assertIn('unit', quote_columns)
        db.execute("INSERT INTO handoffs(id,project_id,from_stage,to_stage,version,status,payload_json,created_at) VALUES('h1','p','UC2','UC3',1,'READY','{}','2026-12-17')")
        db.execute("INSERT INTO costing_lines(id,project_id,handoff_id,schedule_line_id,item_code,quantity,unit_rate,line_cost) VALUES('cl1','p','h1','s','OUT',3,10,30)")
        db.execute("INSERT INTO handoffs(id,project_id,from_stage,to_stage,version,status,payload_json,created_at) VALUES('h2','p','UC2','UC3',2,'READY','{}','2026-12-18')")
        db.execute("INSERT INTO costing_lines(id,project_id,handoff_id,schedule_line_id,item_code,quantity,unit_rate,line_cost) VALUES('cl2','p','h2','s','OUT',3,10,30)")
        with self.assertRaises(sqlite3.IntegrityError):
            db.execute("INSERT INTO costing_lines(id,project_id,handoff_id,schedule_line_id,item_code,quantity,unit_rate,line_cost) VALUES('cl3','p','h2','s','OUT',3,10,30)")

if __name__=='__main__': unittest.main()
